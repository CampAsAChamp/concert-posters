"""concert-posters: make Plex posters for concerts that have no metadata.

For each concert under the given folder (a sub-folder with a video, or a loose
video file) it writes a poster and background art next to the video, where
Plex's "Use local assets" picks them up. Existing posters you made yourself are
never touched unless you pass --overwrite.
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from . import __version__
from .artwork import artist_photo
from .media import MediaError, best_frame, find_video, is_video
from .names import ConcertName, parse_name
from .poster import is_generated, render_fanart, render_poster, save_jpeg

SKIP_DIRS = {"@eaDir", "#recycle", ".Trash", "lost+found"}


@dataclass
class Item:
    label: str
    video: Path
    name: ConcertName
    poster: Path
    fanart: Path


def discover(root: Path) -> list[Item]:
    items = []
    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if entry.name.startswith(".") or entry.name in SKIP_DIRS:
            continue
        if entry.is_dir():
            video = find_video(entry)
            if video:
                items.append(Item(entry.name, video, parse_name(entry.name),
                                  entry / "poster.jpg", entry / "fanart.jpg"))
        elif is_video(entry):
            # Loose file: Plex looks for "<name>.jpg" and "<name>-fanart.jpg".
            items.append(Item(entry.name, entry, parse_name(entry.stem),
                              entry.with_suffix(".jpg"), entry.with_name(f"{entry.stem}-fanart.jpg")))
    return items


def should_write(path: Path, force: bool, overwrite: bool) -> bool:
    if not path.exists():
        return True
    if overwrite:
        return True
    return force and is_generated(path)


def process(item: Item, args: argparse.Namespace) -> tuple[list[str], str | None]:
    """Returns (things written, skip reason or None)."""
    want_poster = should_write(item.poster, args.force, args.overwrite)
    want_fanart = not args.no_fanart and should_write(item.fanart, args.force, args.overwrite)
    if not (want_poster or want_fanart):
        return [], "already has artwork"

    photo: Image.Image | None = None
    if want_poster and not args.offline:
        photo = artist_photo(item.name.artist)

    frame = None
    if want_fanart or (want_poster and photo is None):
        frame = best_frame(item.video, samples=args.samples).image

    source = "deezer" if photo is not None else "frame"
    plan = []
    if want_poster:
        plan.append(f"poster ({'artist photo' if photo is not None else 'video frame'})")
    if want_fanart:
        plan.append("fanart (video frame)")
    if args.dry_run:
        return [f"would write {p}" for p in plan], None

    if want_poster:
        save_jpeg(render_poster(photo if photo is not None else frame, item.name), item.poster, source)
    if want_fanart and frame is not None:
        save_jpeg(render_fanart(frame), item.fanart, "frame")
    return plan, None


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="concert-posters", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", nargs="?", default=os.environ.get("CONCERTS_DIR", "/concerts"),
                   help="folder of untagged concerts (default: $CONCERTS_DIR or /concerts)")
    p.add_argument("--dry-run", action="store_true", help="show what would be written, write nothing")
    p.add_argument("--force", action="store_true",
                   help="regenerate artwork this tool made before (your own posters are kept)")
    p.add_argument("--overwrite", action="store_true",
                   help="replace ALL existing posters and fanart, including ones you made")
    p.add_argument("--offline", action="store_true", help="skip the artist photo lookup; use video frames only")
    p.add_argument("--no-fanart", action="store_true", help="only make posters")
    p.add_argument("--only", metavar="TEXT", help="only process items whose name contains TEXT")
    p.add_argument("--samples", type=int, default=16, help="frames to compare when picking the best one")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # Windows consoles/pipes may not be UTF-8; never crash printing "Sigur Rós".
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    root = Path(args.folder)
    if not root.is_dir():
        print(f"error: {root} is not a folder", file=sys.stderr)
        return 2

    items = discover(root)
    if args.only:
        items = [i for i in items if args.only.lower() in i.label.lower()]
    if not items:
        print(f"No concerts with video files found in {root}")
        return 0

    made = skipped = failed = 0
    for item in items:
        n = item.name
        title = " / ".join(x for x in (n.artist, n.event, n.year) if x)
        try:
            wrote, reason = process(item, args)
        except (MediaError, OSError) as exc:
            failed += 1
            print(f"  FAIL  {item.label}: {exc}")
            continue
        if reason:
            skipped += 1
            print(f"  skip  {item.label} ({reason})")
        else:
            made += 1
            print(f"  done  {item.label}  [{title}]  {', '.join(wrote)}")

    verb = "would update" if args.dry_run else "updated"
    print(f"\n{verb} {made}, skipped {skipped}, failed {failed}")
    if made and not args.dry_run:
        print("In Plex: Concerts library > ... > Refresh All Metadata (or refresh each item) to load the new posters.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
