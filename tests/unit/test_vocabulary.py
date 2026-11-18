"""Filter values: English only, any case, common spellings, and a helpful error for typos."""

import pytest

from jobmarket.api.errors import ApiError
from jobmarket.api.vocabulary import (
    city_vocabulary,
    company_vocabulary,
    role_vocabulary,
    technology_vocabulary,
)
from jobmarket.processing.locations import load_cities
from jobmarket.processing.roles import load_roles
from jobmarket.processing.technologies import load_technologies


@pytest.fixture(scope="module")
def cities():
    return city_vocabulary(load_cities())


@pytest.fixture(scope="module")
def technologies():
    return technology_vocabulary(load_technologies())


@pytest.mark.parametrize(
    ("written", "stored"),
    [
        ("Haifa", "Haifa"),
        ("haifa", "Haifa"),
        ("TEL AVIV", "Tel Aviv-Yafo"),
        (" tlv ", "Tel Aviv-Yafo"),
    ],
)
def test_city_any_case_and_english_spellings(cities, written, stored):
    assert cities.resolve(written) == stored


@pytest.mark.parametrize(
    ("written", "stored"),
    [("python", "Python"), ("k8s", "Kubernetes"), ("golang", "Go"), ("postgres", "PostgreSQL")],
)
def test_technology_any_case_and_aliases(technologies, written, stored):
    assert technologies.resolve(written) == stored


def test_hebrew_is_not_accepted(cities):
    """One rule for every parameter: English only. Hebrew aliases are for reading job ads."""
    with pytest.raises(ApiError) as err:
        cities.resolve("חיפה")
    assert err.value.status == 422


def test_typo_gets_a_suggestion(cities):
    with pytest.raises(ApiError) as err:
        cities.resolve("Hiafa")
    assert err.value.status == 422
    assert err.value.message == "unknown city: 'Hiafa'. Did you mean 'Haifa'?"
    assert err.value.details["parameter"] == "city"
    assert "Haifa" in err.value.details["valid_values"]


def test_nonsense_lists_the_valid_values(technologies):
    with pytest.raises(ApiError) as err:
        technologies.resolve("banana")
    assert "Check the spelling" in err.value.message
    assert "Python" in err.value.details["valid_values"]


def test_roles_and_companies():
    roles = role_vocabulary(load_roles())
    assert roles.resolve("backend") == "Backend"
    assert roles.resolve("other") == "Other"  # the default category is valid too
    assert company_vocabulary(["Wiz", "Cloudinary"]).resolve("wiz") == "Wiz"
