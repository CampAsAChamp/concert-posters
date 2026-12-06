"""Look up an artist photo on Deezer's public API (no key needed)."""

from __future__ import annotations

import difflib
import io
import json
import re
import unicodedata
import urllib.parse
import urllib.request

from PIL import Image

USER_AGENT = "concert-posters/0.1"
SEARCH_URL = "https://api.deezer.com/search/artist?q={query}&limit=5"
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MIN_IMAGE_SIDE = 500
MATCH_THRESHOLD = 0.88


def normalize(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    text = text.lower().replace("&", " and ")
    text = re.sub(r"^the\s+", "", text)
    return re.sub(r"[^a-z0-9]", "", text)


def is_match(wanted: str, found: str) -> bool:
    a, b = normalize(wanted), normalize(found)
    if not a or not b:
        return False
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= MATCH_THRESHOLD


def _get(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("response too large")
    return data


def pick_picture(results: list[dict], artist: str) -> str | None:
    """First result whose name matches and that has a real (non-placeholder) photo."""
    for item in results:
        url = item.get("picture_xl") or item.get("picture_big")
        if not url or "/artist//" in url:  # Deezer's blank silhouette has an empty hash
            continue
        if is_match(artist, item.get("name", "")):
            return url
    return None


def alternate_pictures(artist: str, timeout: float = 5.0) -> list[str]:
    query = urllib.parse.urlencode({"s": artist})
    try:
        raw = _get("https://www.theaudiodb.com/api/v1/json/123/search.php?" + query, timeout)
        for entry in json.loads(raw).get("artists") or []:
            if normalize(artist) != normalize(entry.get("strArtist", "")):
                continue
            fields = ("strArtistThumb", "strArtistFanart", "strArtistFanart2", "strArtistFanart3", "strArtistFanart4")
            return list(dict.fromkeys(entry[field] for field in fields if entry.get(field)))
    except (OSError, ValueError):
        pass
    return []


def load_picture(url: str, timeout: float = 10.0) -> Image.Image | None:
    try:
        img = Image.open(io.BytesIO(_get(url, timeout))).convert("RGB")
    except (OSError, ValueError):
        return None
    return img if min(img.size) >= MIN_IMAGE_SIDE else None


def artist_photo(artist: str, timeout: float = 10.0) -> Image.Image | None:
    """Return the artist's photo, or None if there's no confident match."""
    try:
        raw = _get(SEARCH_URL.format(query=urllib.parse.quote(artist)), timeout)
        url = pick_picture(json.loads(raw).get("data", []), artist)
        if not url:
            return None
        return load_picture(url, timeout)
    except (OSError, ValueError):
        return None
