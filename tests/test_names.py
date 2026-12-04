import pytest

from concert_posters.names import ConcertName, parse_name


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Daft Punk - Alive (2007)", ConcertName("Daft Punk", "Alive", "2007")),
        ("Radiohead - Live at Glastonbury (1997)", ConcertName("Radiohead", "Live at Glastonbury", "1997")),
        ("Fred again.. - Boiler Room London (2022)", ConcertName("Fred again..", "Boiler Room London", "2022")),
        ("Sigur Rós – Heima [2007]", ConcertName("Sigur Rós", "Heima", "2007")),
        ("Rammstein - Paris", ConcertName("Rammstein", "Paris", None)),
        ("Bonobo", ConcertName("Bonobo", None, None)),
        ("Bonobo (2014)", ConcertName("Bonobo", None, "2014")),
        ("Massive.Attack.Live.2019.1080p.WEB-DL.x264-GRP", ConcertName("Massive Attack Live", None, "2019")),
        ("Tame Impala - Live Versions 1080p BluRay", ConcertName("Tame Impala", "Live Versions", None)),
        ("[Concert] Muse - Simulation Theory (2020)", ConcertName("Muse", "Simulation Theory", "2020")),
    ],
)
def test_parse_name(raw, expected):
    assert parse_name(raw) == expected


def test_band_name_with_number_is_not_a_year():
    # "blink-182" has no separator spaces, and 182 isn't a 4-digit year.
    assert parse_name("blink-182 - Live (2004)") == ConcertName("blink-182", "Live", "2004")


def test_year_only_name_keeps_the_text():
    assert parse_name("1999").artist == "1999"
