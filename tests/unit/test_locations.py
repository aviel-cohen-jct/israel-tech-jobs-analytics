"""Location matching, with real location strings seen in the collected data."""

import pytest

from jobmarket.processing.locations import LocationMatcher, load_cities


@pytest.fixture(scope="module")
def matcher():
    return LocationMatcher(load_cities())  # the real config/locations.yaml


@pytest.mark.parametrize(
    ("location", "city"),
    [
        ("Tel Aviv", "Tel Aviv-Yafo"),
        ("Tel Aviv, Israel", "Tel Aviv-Yafo"),
        ("Tel Aviv District, Israel", "Tel Aviv-Yafo"),
        ("Tel Aviv-Yafo, Gush Dan, Israel", "Tel Aviv-Yafo"),
        ("Israel - Tel Aviv", "Tel Aviv-Yafo"),
        ("tel-aviv", "Tel Aviv-Yafo"),
        ("תל אביב", "Tel Aviv-Yafo"),
        ("Herzliya, Tel Aviv District, Israel", "Herzliya"),  # first city written wins
        ("Tel Aviv/ Netanya, Israel", "Tel Aviv-Yafo"),
        ("Ramat Gan (Hybrid)", "Ramat Gan"),
        ("Raanana", "Ra'anana"),
        ("Ra’anana, Israel", "Ra'anana"),  # typographic apostrophe
    ],
)
def test_israeli_cities(matcher, location, city):
    match = matcher.match(location)
    assert match is not None and match.city == city
    assert matcher.is_israel(location)


@pytest.mark.parametrize(
    "location",
    ["New York, NY (Hybrid)", "London", "Remote - USA", "Gurugram, India", "Holonville", None],
)
def test_not_israel(matcher, location):
    assert matcher.match(location) is None
    assert not matcher.is_israel(location)


def test_israel_without_known_city(matcher):
    """Counted as Israeli (kept in clean), but with no city."""
    assert matcher.is_israel("Remote, Israel")
    assert matcher.match("Remote, Israel") is None
