"""Variable-font handling, exercised with any variable font this machine has.

On Windows the title font is Bahnschrift's "Bold Condensed" instance; macOS's
San Francisco (SFNS) is a variable font too, so it stands in here.
"""

from pathlib import Path

import pytest

from concert_posters.fonts import FontRef, _resolve

VARIABLE_FONTS = [
    "C:/Windows/Fonts/bahnschrift.ttf",
    "/System/Library/Fonts/SFNS.ttf",
]
VARIABLE = next((p for p in VARIABLE_FONTS if Path(p).is_file()), None)
needs_variable = pytest.mark.skipif(VARIABLE is None, reason="no variable font on this machine")


def instance_names(path):
    from PIL import ImageFont

    return [n.decode() for n in ImageFont.truetype(path, 20).get_variation_names()]


@needs_variable
def test_var_candidate_resolves_to_named_instance(monkeypatch):
    monkeypatch.delenv("FONT_TITLE", raising=False)
    ref = _resolve("FONT_TITLE", [("var", VARIABLE, "bold")])  # case-insensitive
    assert ref.path == VARIABLE and ref.variation is not None
    assert ref.variation.decode().lower() == "bold"


@needs_variable
def test_named_instance_changes_the_rendering():
    names = instance_names(VARIABLE)
    light = next(n for n in names if n.lower() in ("light", "regular"))
    regular = FontRef(VARIABLE, variation=light.encode()).at(80)
    bold = FontRef(VARIABLE, variation=b"Bold").at(80)
    assert bold.getlength("CONCERT") > regular.getlength("CONCERT")


@needs_variable
def test_missing_instance_falls_through_to_next_candidate(tmp_path, monkeypatch):
    monkeypatch.delenv("FONT_TITLE", raising=False)
    ref = _resolve("FONT_TITLE", [
        ("var", VARIABLE, "No Such Instance"),
        ("var", str(tmp_path / "missing.ttf"), "Bold"),
        ("var", VARIABLE, "Bold"),
    ])
    assert ref.variation == b"Bold"


def test_nothing_found_uses_builtin_font(tmp_path, monkeypatch):
    monkeypatch.delenv("FONT_TITLE", raising=False)
    ref = _resolve("FONT_TITLE", [("var", str(tmp_path / "nope.ttf"), "Bold"), ("path", str(tmp_path / "x.ttf"), None)])
    assert ref == FontRef(None)
    assert ref.at(40).getlength("A") > 0


def test_env_override_wins(tmp_path, monkeypatch):
    font = Path(VARIABLE) if VARIABLE else None
    if font is None:
        pytest.skip("no font file to point at")
    monkeypatch.setenv("FONT_TITLE", str(font))
    assert _resolve("FONT_TITLE", [("path", str(tmp_path / "x.ttf"), None)]) == FontRef(str(font))
