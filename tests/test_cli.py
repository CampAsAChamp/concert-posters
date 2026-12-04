import shutil
import subprocess

import pytest
from PIL import Image

from concert_posters import cli
from concert_posters.poster import is_generated

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def make_video(path, seconds=3):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=10:duration={seconds}",
         "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )


@pytest.fixture
def library(tmp_path):
    show = tmp_path / "Test Artist - Live Somewhere (2020)"
    show.mkdir()
    make_video(show / "show.mkv")
    make_video(show / "show-sample.mkv", seconds=1)
    make_video(tmp_path / "Loose Band - Club Night (2018).mp4")
    (tmp_path / "Empty Folder").mkdir()
    return tmp_path


def test_creates_poster_and_fanart_then_skips(library, capsys):
    assert cli.main([str(library), "--offline", "--samples", "3"]) == 0
    folder = library / "Test Artist - Live Somewhere (2020)"
    assert Image.open(folder / "poster.jpg").size == (1000, 1500)
    assert Image.open(folder / "fanart.jpg").size == (1920, 1080)
    assert (library / "Loose Band - Club Night (2018).jpg").exists()
    assert (library / "Loose Band - Club Night (2018)-fanart.jpg").exists()

    capsys.readouterr()
    assert cli.main([str(library), "--offline"]) == 0
    assert "updated 0, skipped 2" in capsys.readouterr().out


def test_force_regenerates_ours_but_keeps_yours(library):
    folder = library / "Test Artist - Live Somewhere (2020)"
    Image.new("RGB", (10, 10), (255, 0, 0)).save(folder / "poster.jpg")  # hand-made poster
    assert cli.main([str(library), "--offline", "--samples", "3"]) == 0
    assert cli.main([str(library), "--offline", "--force", "--samples", "3"]) == 0
    assert not is_generated(folder / "poster.jpg")
    assert Image.open(folder / "poster.jpg").size == (10, 10)
    assert is_generated(folder / "fanart.jpg")


def test_dry_run_writes_nothing(library):
    assert cli.main([str(library), "--offline", "--dry-run", "--samples", "3"]) == 0
    assert not list(library.rglob("*.jpg"))


def test_only_filter_and_missing_folder(library, tmp_path):
    assert cli.main([str(library), "--offline", "--only", "loose", "--samples", "3"]) == 0
    assert not (library / "Test Artist - Live Somewhere (2020)" / "poster.jpg").exists()
    assert cli.main([str(tmp_path / "nope")]) == 2
