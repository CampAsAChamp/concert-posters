"""Local-network poster editor for a mounted concert library."""

import io
import os
import secrets
import tempfile
from collections import OrderedDict
from pathlib import Path
from threading import Lock

from flask import Flask, Response, abort, jsonify, request, send_file
from PIL import ImageColor
from waitress import serve
from werkzeug.exceptions import HTTPException

from .artwork import artist_photo
from .cli import discover
from .media import MediaError, best_frame, extract_frame, probe_duration
from .poster import encode_jpeg, is_generated, render_poster


def status(path):
    if not path.exists():
        return "Missing"
    return "Generated" if is_generated(path) else "Custom"


def revision(path):
    try:
        st = path.stat()
        return st.st_ino, st.st_size, st.st_mtime_ns
    except FileNotFoundError:
        return None


def create_app(root):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 4096
    root = Path(root).resolve()
    drafts = OrderedDict()
    lock = Lock()

    def library():
        if not root.is_dir():
            abort(503, "Concerts directory unavailable. Check the dataset mount.")
        return [item for item in discover(root)
                if all(p.resolve().is_relative_to(root) for p in (item.video, item.poster))
                and not item.poster.is_symlink()]

    def selected(label):
        for item in library():
            if item.label == label:
                return item
        abort(404, "Concert no longer available. Refresh the library.")

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return jsonify(error=exc.description), exc.code

    @app.errorhandler(OSError)
    @app.errorhandler(MediaError)
    def media_error(exc):
        app.logger.warning("Library operation failed: %s", exc)
        return jsonify(error="Could not read or write this media. Check the file and dataset permissions."), 422

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/library")
    def listing():
        return jsonify([{"label": item.label, "artist": item.name.artist, "status": status(item.poster)}
                        for item in library()])

    @app.get("/api/current/<label>")
    def current(label):
        path = selected(label).poster
        if not path.is_file():
            abort(404, "Poster missing.")
        return send_file(path, mimetype="image/jpeg", max_age=0)

    @app.post("/api/preview/<label>")
    def preview(label):
        opts = request.get_json()
        if not isinstance(opts, dict):
            abort(400, "Expected template settings.")
        item = selected(label)
        previous = revision(item.poster)
        source = opts.get("source", "auto")
        size = opts.get("size", 200)
        grain = opts.get("grain", True)
        if source not in ("auto", "frame") or type(size) is not int or size not in (120, 160, 200) or type(grain) is not bool:
            abort(400, "Invalid template settings.")
        try:
            accent = ImageColor.getrgb(opts["accent"]) if opts.get("accent") else None
            if accent and len(accent) != 3:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            abort(400, "Invalid accent color.")
        image = artist_photo(item.name.artist) if source == "auto" else None
        if image is not None:
            source = "deezer"
        elif source == "auto":
            image = best_frame(item.video).image
            source = "frame"
        else:
            position = opts.get("position", 50)
            if type(position) is not int or not 1 <= position <= 99:
                abort(400, "Choose a position between 1 and 99 percent.")
            duration = probe_duration(item.video)
            if not duration:
                abort(422, "Could not determine video length.")
            image = extract_frame(item.video, duration * position / 100)
        buffer = io.BytesIO()
        encode_jpeg(render_poster(image, item.name, accent=accent, title_size=size, grain=grain), buffer, source)
        token = secrets.token_urlsafe(24)
        with lock:
            drafts[token] = (label, previous, buffer.getvalue())
            if len(drafts) > 16:
                drafts.popitem(last=False)
        return jsonify(token=token, source=source)

    @app.get("/api/draft/<token>")
    def draft(token):
        with lock:
            if token not in drafts:
                abort(410, "Preview expired. Generate it again.")
            return Response(drafts[token][2], mimetype="image/jpeg")

    @app.post("/api/save/<token>")
    def save(token):
        request.get_json()  # Require same-origin JSON requests from the editor.
        with lock:
            if token not in drafts:
                abort(410, "Preview expired. Generate it again.")
            label, previous, data = drafts[token]
            path = selected(label).poster
            if revision(path) != previous or status(path) == "Custom":
                abort(409, "Poster changed or is custom artwork. Refresh the library.")
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".concert-", suffix=".tmp")
            try:
                with os.fdopen(fd, "wb") as output:
                    output.write(data)
                os.chmod(tmp, 0o644)
                if previous is None:
                    try:
                        os.link(tmp, path)
                    except FileExistsError:
                        abort(409, "Poster was added. Refresh the library.")
                else:
                    os.replace(tmp, path)
            finally:
                Path(tmp).unlink(missing_ok=True)
            del drafts[token]
        return jsonify(status="Generated")

    return app


def main():
    serve(create_app(os.getenv("CONCERTS_DIR", "/concerts")), host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
