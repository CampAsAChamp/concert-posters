"""Turn a folder or file name into artist / event / year."""

from __future__ import annotations

import re
from dataclasses import dataclass

VIDEO_EXTS = {".mkv", ".mp4", ".m4v", ".avi", ".mov", ".webm", ".ts", ".m2ts", ".wmv", ".mpg", ".mpeg"}

# Release-name junk: everything from the first quality/codec token onward is dropped.
_JUNK = re.compile(
    r"\b(2160p|1080[pi]|720p|576p|480p|4k|uhd|x26[45]|h\.?26[45]|hevc|avc|xvid|divx|"
    r"web[- .]?(dl|rip)|blu[- .]?ray|bdrip|brrip|bdremux|remux|hdtv|dvdrip|dvd9|dvd5|"
    r"aac\d?|ac3|e-?ac3|dts(-?hd)?|truehd|flac|atmos|10bit|hdr10?|dv|proper|repack)\b.*$",
    re.IGNORECASE,
)
_YEAR_PAREN = re.compile(r"[\(\[]\s*((?:19|20)\d{2})\s*[\)\]]")
_YEAR_TRAILING = re.compile(r"(?:^|\s)((?:19|20)\d{2})\s*$")
_SEPARATOR = re.compile(r"\s+[-–—|]\s+")


@dataclass(frozen=True)
class ConcertName:
    artist: str
    event: str | None = None
    year: str | None = None


def _tidy(text: str) -> str:
    # Keep dots: some artists end in them ("Fred again..").
    return re.sub(r"\s{2,}", " ", text).strip(" -–—|,_")


def parse_name(raw: str) -> ConcertName:
    """Parse ``Artist - Event (Year)``, tolerating dotted release names.

    >>> parse_name("Daft Punk - Alive (2007)")
    ConcertName(artist='Daft Punk', event='Alive', year='2007')
    """
    text = raw.strip()

    # Dotted/underscored release names ("Artist.Live.2019.1080p") have no spaces.
    if " " not in text:
        text = re.sub(r"[._]+", " ", text)

    year = None
    paren = _YEAR_PAREN.search(text)
    if paren:
        year = paren.group(1)
        text = text[: paren.start()] + text[paren.end():]

    text = re.sub(r"\[[^\]]*\]", " ", text)  # [group] tags
    text = _JUNK.sub("", text)
    text = _tidy(text)

    if year is None:
        trailing = _YEAR_TRAILING.search(text)
        if trailing and trailing.start(1) > 0:
            year = trailing.group(1)
            text = _tidy(text[: trailing.start(1)])

    parts = _SEPARATOR.split(text, maxsplit=1)
    artist = _tidy(parts[0])
    event = _tidy(parts[1]) if len(parts) > 1 else None
    if not artist:
        artist, event = (event or raw.strip()), None
    return ConcertName(artist=artist, event=event or None, year=year)
