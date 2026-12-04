from PIL import Image, ImageDraw

from concert_posters.fonts import title_font
from concert_posters.media import crop_black_bars, score_frame
from concert_posters.names import ConcertName
from concert_posters.poster import (
    MAX_TEXT_WIDTH,
    POSTER_SIZE,
    accent_color,
    cover,
    fit_lines,
    is_generated,
    render_fanart,
    render_poster,
    save_jpeg,
)


def stage_photo(size=(1280, 720)) -> Image.Image:
    img = Image.new("RGB", size, (20, 10, 40))
    d = ImageDraw.Draw(img)
    for i in range(0, size[0], 40):
        d.line((i, 0, size[0] - i, size[1]), fill=(255, 40 + i % 200, 120), width=6)
    d.ellipse((500, 200, 780, 520), fill=(255, 220, 60))
    return img


def test_cover_fills_exact_size():
    assert cover(stage_photo(), POSTER_SIZE).size == POSTER_SIZE
    assert cover(Image.new("RGB", (300, 300)), POSTER_SIZE).size == POSTER_SIZE


def test_render_poster_size_and_mode():
    out = render_poster(stage_photo(), ConcertName("Daft Punk", "Alive", "2007"))
    assert out.size == POSTER_SIZE and out.mode == "RGB"


def test_render_poster_handles_missing_parts_and_long_names():
    render_poster(stage_photo(), ConcertName("Bonobo"))
    render_poster(
        stage_photo((1000, 1000)),
        ConcertName("King Gizzard & The Lizard Wizard And Friends", "Live at Red Rocks Amphitheatre Night Two", "2022"),
    )


def test_fit_lines_respects_max_width():
    size, lines = fit_lines("KING GIZZARD & THE LIZARD WIZARD", title_font(), 200, 72, 3)
    font = title_font().at(size)
    assert all(font.getlength(line) <= MAX_TEXT_WIDTH for line in lines)


def test_accent_color_is_bright_enough_for_dark_background():
    r, g, b = accent_color(stage_photo())
    assert max(r, g, b) >= 220
    assert accent_color(Image.new("RGB", (100, 100), (128, 128, 128))) == (232, 196, 128)


def test_fanart_size():
    assert render_fanart(stage_photo((720, 480))).size == (1920, 1080)


def test_marker_round_trip(tmp_path):
    ours = tmp_path / "poster.jpg"
    save_jpeg(Image.new("RGB", (10, 10)), ours, "frame")
    assert is_generated(ours)
    mine = tmp_path / "mine.jpg"
    Image.new("RGB", (10, 10)).save(mine)
    assert not is_generated(mine)
    assert not list(tmp_path.glob(".*.tmp"))


def test_crop_black_bars_removes_letterbox():
    img = Image.new("RGB", (1920, 1080), (0, 0, 0))
    img.paste(stage_photo((1920, 800)), (0, 140))
    assert crop_black_bars(img).size == (1920, 800)


def test_score_prefers_detail_over_black_or_flat():
    busy = stage_photo()
    assert score_frame(busy) > score_frame(Image.new("RGB", busy.size, (5, 5, 5)))
    assert score_frame(busy) > score_frame(Image.new("RGB", busy.size, (120, 90, 200)))
