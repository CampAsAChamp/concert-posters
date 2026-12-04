"""Serve the real poster editor with a disposable library for README captures."""

import sys
from math import sin
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw
from waitress import serve

from concert_posters.names import parse_name
from concert_posters.poster import render_poster, save_jpeg
from concert_posters.web import create_app


def festival_art():
    """Draw an original screen-print landscape for the sample festival poster."""
    width, height = 700, 1050
    art = Image.new("RGB", (width, height), "#3b3055")
    draw = ImageDraw.Draw(art)
    draw.ellipse((140, 110, 560, 530), fill="#ffb279")
    for y in range(330, 540, 13):
        draw.rectangle((138, y, 562, y + (y - 320) // 33), fill="#3b3055")
    for baseline, phase, color in [(485, 2, "#ae6678"), (555, 0, "#744664"), (650, 4, "#442e50")]:
        ridge = [(x, baseline + 58 * sin(x / 145 + phase) + 14 * sin(x / 48)) for x in range(width)]
        draw.polygon([*ridge, (width, height), (0, height)], fill=color)
    return art


if __name__ == "__main__":
    with TemporaryDirectory(prefix="concert-posters-demo-") as temp:
        root = Path(temp)
        for label in ("Afterglow - Desert Sessions (2024)", "Juniper - The Observatory (2022)",
                      "Northline - Live at Union Hall (2023)"):
            folder = root / label
            folder.mkdir()
            (folder / "concert.mp4").touch()
        show = root / "Afterglow - Desert Sessions (2024)"
        poster = render_poster(festival_art(), parse_name(show.name), grain=False)
        save_jpeg(poster, show / "poster.jpg", "demo")
        serve(create_app(root), host="127.0.0.1", port=int(sys.argv[1]))
