"""Find good-looking fonts on Linux (Docker) or macOS, with safe fallbacks.

Override with FONT_TITLE / FONT_TEXT (path to a .ttf/.otf/.ttc).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from PIL import ImageFont

# (source, value, ttc style): source "fc" asks fontconfig for a family, "path" is a file.
TITLE_CANDIDATES = [
    ("fc", "Roboto Condensed:style=Bold", None),
    ("path", "/usr/share/fonts/truetype/roboto/unhinted/RobotoCondensed-Bold.ttf", None),
    ("path", "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf", None),
    ("path", "/System/Library/Fonts/Avenir Next Condensed.ttc", "Bold"),
    ("path", "/System/Library/Fonts/Supplemental/Impact.ttf", None),
    ("fc", "DejaVu Sans:style=Bold", None),
    ("path", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", None),
]
TEXT_CANDIDATES = [
    ("fc", "Roboto:style=Medium", None),
    ("path", "/usr/share/fonts/truetype/roboto/unhinted/RobotoTTF/Roboto-Medium.ttf", None),
    ("path", "/usr/share/fonts/truetype/roboto/unhinted/Roboto-Medium.ttf", None),
    ("path", "/System/Library/Fonts/Avenir Next.ttc", "Medium"),
    ("path", "/System/Library/Fonts/HelveticaNeue.ttc", "Medium"),
    ("fc", "DejaVu Sans:style=Book", None),
    ("path", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", None),
]


@dataclass(frozen=True)
class FontRef:
    path: str | None  # None means Pillow's built-in font
    index: int = 0

    def at(self, size: int) -> ImageFont.FreeTypeFont:
        if self.path is None:
            return ImageFont.load_default(size)
        return ImageFont.truetype(self.path, size, index=self.index)


def _fc_match(pattern: str) -> FontRef | None:
    if not shutil.which("fc-match"):
        return None
    try:
        out = subprocess.run(
            ["fc-match", "-f", "%{family}|%{file}|%{index}", pattern],
            capture_output=True, text=True, timeout=10, check=True,
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    family, _, rest = out.partition("|")
    path, _, index = rest.partition("|")
    wanted = pattern.split(":")[0].lower()
    # fc-match always answers; only accept it if it found the family we asked for.
    if wanted not in family.lower() or not Path(path).is_file():
        return None
    return FontRef(path, int(index or 0))


def _ttc_index(path: str, style: str) -> int | None:
    for i in range(32):
        try:
            _, found = ImageFont.truetype(path, 20, index=i).getname()
        except OSError:
            return None
        if found.lower() == style.lower():
            return i
    return None


def _resolve(env_var: str, candidates: list) -> FontRef:
    override = os.environ.get(env_var)
    if override and Path(override).is_file():
        return FontRef(override)
    for source, value, style in candidates:
        if source == "fc":
            ref = _fc_match(value)
            if ref:
                return ref
        elif Path(value).is_file():
            if style is None:
                return FontRef(value)
            index = _ttc_index(value, style)
            if index is not None:
                return FontRef(value, index)
    return FontRef(None)


@cache
def title_font() -> FontRef:
    return _resolve("FONT_TITLE", TITLE_CANDIDATES)


@cache
def text_font() -> FontRef:
    return _resolve("FONT_TEXT", TEXT_CANDIDATES)
