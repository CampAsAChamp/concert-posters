"""Render the cinematic poster (1000x1500) and background art (1920x1080)."""

from __future__ import annotations

import colorsys
import itertools
import os
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .fonts import FontRef, text_font, title_font
from .names import ConcertName

POSTER_SIZE = (1000, 1500)
FANART_SIZE = (1920, 1080)
MAX_TEXT_WIDTH = 860
FALLBACK_ACCENT = (232, 196, 128)
MARKER = b"concert-posters"


# ---------- image helpers ----------

def cover(img: Image.Image, size: tuple[int, int], focus_x: float = 0.5, focus_y: float = 0.4) -> Image.Image:
    """Scale to fill ``size`` and crop around a focus point, sharpening upscales a little."""
    tw, th = size
    w, h = img.size
    scale = max(tw / w, th / h)
    nw, nh = max(tw, round(w * scale)), max(th, round(h * scale))
    out = img.resize((nw, nh), Image.LANCZOS)
    left = min(max(round(nw * focus_x - tw / 2), 0), nw - tw)
    top = min(max(round(nh * focus_y - th / 2), 0), nh - th)
    out = out.crop((left, top, left + tw, top + th))
    if scale > 1.15:
        out = out.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))
    return out


def accent_color(img: Image.Image) -> tuple[int, int, int]:
    """A vivid color from the image, lifted so it reads on a dark gradient."""
    small = img.convert("RGB").resize((96, 144))
    pal = small.quantize(colors=10, method=Image.Quantize.MEDIANCUT)
    palette = pal.getpalette() or []
    best: tuple[float, tuple[float, float, float]] | None = None
    for count, idx in pal.getcolors() or []:
        r, g, b = palette[idx * 3: idx * 3 + 3]
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if s < 0.25 or v < 0.3:
            continue
        score = s * v * count ** 0.35
        if best is None or score > best[0]:
            best = (score, (h, s, v))
    if best is None:
        return FALLBACK_ACCENT
    h, s, v = best[1]
    r, g, b = colorsys.hsv_to_rgb(h, min(max(s, 0.45), 0.75), max(v, 0.92))
    return round(r * 255), round(g * 255), round(b * 255)


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = min(max((x - edge0) / (edge1 - edge0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def _shade(base: Image.Image, text_top: int) -> Image.Image:
    """Dark gradient under the text plus a light vignette at the top."""
    w, h = base.size
    start = max(0, min(int(h * 0.42), text_top - 320))
    column = []
    for y in range(h):
        bottom = 245 * _smoothstep(start, text_top + 120, y)
        top = 110 * (1 - _smoothstep(0, h * 0.18, y))
        column.append(round(max(bottom, top)))
    mask = Image.new("L", (1, h))
    mask.putdata(column)
    mask = mask.resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), (8, 8, 10)), base, mask)


def _grain(img: Image.Image, strength: float = 0.3) -> Image.Image:
    noise = Image.effect_noise(img.size, 22).convert("RGB")
    return Image.blend(img, ImageChops.overlay(img, noise), strength)


# ---------- text layout ----------

def _cap_height(font) -> int:
    _, top, _, bottom = font.getbbox("H")
    return bottom - top


def _width(font, text: str, tracking: float = 0) -> float:
    return font.getlength(text) + tracking * max(len(text) - 1, 0)


def _splits(words: list[str], lines: int):
    if lines == 1:
        yield [" ".join(words)]
        return
    for cuts in itertools.combinations(range(1, len(words)), lines - 1):
        bounds = (0, *cuts, len(words))
        yield [" ".join(words[a:b]) for a, b in itertools.pairwise(bounds)]


def fit_lines(text: str, ref: FontRef, max_size: int, min_size: int, max_lines: int,
              tracking_em: float = 0.0) -> tuple[int, list[str]]:
    """Largest size (weighted against extra lines) where ``text`` fits MAX_TEXT_WIDTH."""
    words = text.split() or [text]
    best: tuple[float, int, list[str]] | None = None
    for lines in range(1, min(max_lines, len(words)) + 1):
        cap = round(max_size * (1 - 0.15 * (lines - 1)))
        for size in range(cap, min_size - 1, -4):
            font = ref.at(size)
            tracking = size * tracking_em
            options = [
                (max(_width(font, line, tracking) for line in split), split)
                for split in _splits(words, lines)
            ]
            widest, split = min(options, key=lambda o: o[0])
            if widest <= MAX_TEXT_WIDTH:
                weight = size * (1 - 0.18 * (lines - 1))
                if best is None or weight > best[0]:
                    best = (weight, size, split)
                break
    if best is None:  # Nothing fits even at min size: shrink until the widest line fits.
        size = min_size
        font = ref.at(size)
        while size > 24 and _width(font, text, size * tracking_em) > MAX_TEXT_WIDTH:
            size -= 2
            font = ref.at(size)
        return size, [text]
    return best[1], best[2]


def _draw_tracked(draw: ImageDraw.ImageDraw, cx: float, baseline: float, text: str,
                  font, fill, tracking: float) -> None:
    x = cx - _width(font, text, tracking) / 2
    for ch in text:
        draw.text((x, baseline), ch, font=font, fill=fill, anchor="ls")
        x += font.getlength(ch) + tracking


# ---------- public API ----------

def render_poster(image: Image.Image, name: ConcertName, *, accent: tuple[int, int, int] | None = None,
                  title_size: int = 200, grain: bool = True) -> Image.Image:
    w, h = POSTER_SIZE
    base = cover(image.convert("RGB"), POSTER_SIZE)
    accent = accent or accent_color(base)

    title_ref, text_ref = title_font(), text_font()
    artist_size, artist_lines = fit_lines(name.artist.upper(), title_ref, title_size, 72, 3, tracking_em=0.02)
    artist_font = title_ref.at(artist_size)
    artist_cap = _cap_height(artist_font)
    artist_gap = round(artist_cap * 0.3)

    event_lines: list[str] = []
    if name.event:
        event_size, event_lines = fit_lines(name.event, text_ref, 54, 32, 2)
        event_font = text_ref.at(event_size)
        event_cap = _cap_height(event_font)
        event_gap = round(event_cap * 0.7)
    year_font = text_ref.at(36)
    year_cap = _cap_height(year_font)

    # Stack from the bottom up, tracking baselines.
    y = h - 92
    year_baseline = y if name.year else None
    if name.year:
        y -= year_cap + 26
    event_baselines = []
    for line in reversed(event_lines):
        event_baselines.insert(0, y)
        y -= event_cap + event_gap
    if event_lines:
        y += event_gap - 30  # space between bar and event block
    bar_y = y - 5
    y = bar_y - 38
    artist_baselines = []
    for _ in artist_lines:
        artist_baselines.insert(0, y)
        y -= artist_cap + artist_gap
    text_top = artist_baselines[0] - artist_cap

    base = _shade(base, text_top)

    layer = Image.new("RGBA", POSTER_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx = w / 2
    for line, baseline in zip(artist_lines, artist_baselines):
        _draw_tracked(draw, cx, baseline, line, artist_font, (250, 248, 244, 255), artist_size * 0.02)
    draw.rectangle((cx - 42, bar_y, cx + 42, bar_y + 5), fill=(*accent, 255))
    for line, baseline in zip(event_lines, event_baselines):
        _draw_tracked(draw, cx, baseline, line, event_font, (236, 234, 230, 255), 0)
    if name.year and year_baseline is not None:
        _draw_tracked(draw, cx, year_baseline, name.year, year_font, (*accent, 255), 36 * 0.32)

    # Soft drop shadow for legibility on busy photos.
    shadow_alpha = layer.getchannel("A").filter(ImageFilter.GaussianBlur(10)).point(lambda a: round(a * 0.7))
    shadow = Image.new("RGBA", POSTER_SIZE, (0, 0, 0, 0))
    shadow.putalpha(ImageChops.offset(shadow_alpha, 0, 6))

    out = base.convert("RGBA")
    out.alpha_composite(shadow)
    out.alpha_composite(layer)
    result = out.convert("RGB")
    return _grain(result) if grain else result


def render_fanart(frame: Image.Image) -> Image.Image:
    return cover(frame.convert("RGB"), FANART_SIZE, focus_y=0.5)


def encode_jpeg(img, target, source: str) -> None:
    img.save(target, "JPEG", quality=92, optimize=True, progressive=True,
             comment=MARKER + b" source=" + source.encode())


def save_jpeg(img: Image.Image, path: Path, source: str) -> None:
    """Write atomically and tag the file so later runs know we made it."""
    tmp = path.with_name(f".{path.name}.tmp")
    encode_jpeg(img, tmp, source)
    os.replace(tmp, path)


def is_generated(path: Path) -> bool:
    try:
        with Image.open(path) as img:
            return bytes(img.info.get("comment", b"")).startswith(MARKER)
    except OSError:
        return False
