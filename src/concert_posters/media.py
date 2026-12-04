"""Find the video in a concert folder and pick its best-looking frame."""

from __future__ import annotations

import io
import subprocess
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat

from .names import VIDEO_EXTS


class MediaError(RuntimeError):
    pass


def is_video(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in VIDEO_EXTS and "sample" not in path.stem.lower()


def find_video(folder: Path) -> Path | None:
    """Largest video in the folder (or one level down), ignoring samples."""
    candidates = [p for p in folder.iterdir() if is_video(p)]
    if not candidates:
        for sub in folder.iterdir():
            if sub.is_dir() and not sub.name.startswith("."):
                candidates.extend(p for p in sub.iterdir() if is_video(p))
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_size)


def probe_duration(video: Path) -> float | None:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
            capture_output=True, text=True, timeout=60, check=True,
        ).stdout.strip()
        return float(out) if out and out != "N/A" else None
    except (subprocess.SubprocessError, ValueError, OSError):
        return None


def extract_frame(video: Path, seconds: float, width: int | None = None) -> Image.Image:
    # Square the pixels first (anamorphic DVDs), then optionally shrink for scoring.
    vf = "scale=trunc(iw*sar/2)*2:ih,setsar=1"
    if width:
        vf += f",scale={width}:-2"
    cmd = [
        "ffmpeg", "-v", "error", "-ss", f"{seconds:.2f}", "-i", str(video),
        "-frames:v", "1", "-vf", vf, "-f", "image2pipe", "-vcodec", "png", "-",
    ]
    try:
        data = subprocess.run(cmd, capture_output=True, timeout=120, check=True).stdout
    except (subprocess.SubprocessError, OSError) as exc:
        raise MediaError(f"ffmpeg could not read a frame at {seconds:.0f}s") from exc
    if not data:
        raise MediaError(f"no frame at {seconds:.0f}s")
    return Image.open(io.BytesIO(data)).convert("RGB")


def crop_black_bars(img: Image.Image, threshold: int = 22) -> Image.Image:
    """Trim letterbox/pillarbox bars so they don't skew scoring or the crop."""
    mask = img.convert("L").point(lambda p: 255 if p > threshold else 0)
    box = mask.getbbox()
    if not box:
        return img
    w, h = img.size
    left, top, right, bottom = box
    # Only trust the crop if it keeps most of the picture.
    if (right - left) < w * 0.5 or (bottom - top) < h * 0.5:
        return img
    return img.crop(box)


def score_frame(img: Image.Image) -> float:
    """Higher is better: sharp, colorful, reasonably exposed, not a fade."""
    gray = img.convert("L")
    stats = ImageStat.Stat(gray)
    brightness, contrast = stats.mean[0], stats.stddev[0]
    sharpness = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).stddev[0]
    saturation = ImageStat.Stat(img.convert("HSV")).mean[1] / 255
    score = sharpness * (0.6 + saturation)
    if brightness < 35 or brightness > 225:
        score *= 0.3
    if contrast < 20:
        score *= 0.3
    return score


@dataclass
class Frame:
    image: Image.Image
    seconds: float


def best_frame(video: Path, samples: int = 16) -> Frame:
    duration = probe_duration(video)
    if duration and duration > 20:
        start, end = duration * 0.08, duration * 0.92
        step = (end - start) / max(samples - 1, 1)
        times = [start + i * step for i in range(samples)]
    else:
        times = [t for t in (5.0, 2.0, 0.5) if not duration or t < duration]

    best: tuple[float, float] | None = None
    for t in times:
        try:
            thumb = crop_black_bars(extract_frame(video, t, width=480))
        except MediaError:
            continue
        s = score_frame(thumb)
        if best is None or s > best[0]:
            best = (s, t)
    if best is None:
        raise MediaError(f"could not read any frames from {video.name}")
    return Frame(crop_black_bars(extract_frame(video, best[1])), best[1])
