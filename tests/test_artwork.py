from concert_posters.artwork import is_match, normalize, pick_picture


def test_normalize_handles_accents_the_and_ampersand():
    assert normalize("Sigur Rós") == "sigurros"
    assert normalize("The Black Keys") == "blackkeys"
    assert normalize("Simon & Garfunkel") == normalize("Simon and Garfunkel")


def test_is_match_rejects_different_artists():
    assert is_match("Daft Punk", "Daft Punk")
    assert is_match("Beyonce", "Beyoncé")
    assert not is_match("Muse", "Mumford & Sons")
    assert not is_match("Massive Attack Live", "Massive Attack")


def test_pick_picture_skips_placeholders_and_mismatches():
    results = [
        {"name": "Muse Tribute", "picture_xl": "https://x/images/artist/abc/1000x1000.jpg"},
        {"name": "Muse", "picture_xl": "https://x/images/artist//1000x1000.jpg"},
        {"name": "Muse", "picture_xl": "https://x/images/artist/real/1000x1000.jpg"},
    ]
    assert pick_picture(results, "Muse") == "https://x/images/artist/real/1000x1000.jpg"
    assert pick_picture(results[:2], "Muse") is None
