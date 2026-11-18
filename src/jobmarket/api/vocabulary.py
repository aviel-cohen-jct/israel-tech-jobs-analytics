"""Turning what a client wrote ("haifa", "k8s") into the names stored in the data ("Haifa",
"Kubernetes"), or into a helpful error.

The rule is the same for every parameter: English only, any letter case, plus the common
English spellings already listed in the config files (aliases). Hebrew aliases exist in the
config for reading job ads, but the API does not accept them: translating to Hebrew is the job
of whatever screen shows the data to a person.

An unknown value is an error, not an empty list: "no jobs in Hiafa" would hide a typo.
"""

import difflib
from collections.abc import Iterable

from jobmarket.api.errors import ApiError
from jobmarket.processing.locations import City
from jobmarket.processing.roles import RolesConfig
from jobmarket.processing.technologies import TechnologiesConfig


class Vocabulary:
    def __init__(self, parameter: str, spellings: Iterable[tuple[str, str]]):
        """spellings: (how it may be written, the stored name) pairs."""
        self.parameter = parameter
        self._names: dict[str, str] = {}
        for spelling, name in spellings:
            if spelling.isascii():  # English only
                self._names[spelling.casefold()] = name
        self.valid_values = sorted(set(self._names.values()))

    def resolve(self, value: str) -> str:
        name = self._names.get(value.strip().casefold())
        if name is not None:
            return name
        # 0.7: "Hiafa" -> "Haifa" (0.8), but not "Jaffa" (0.6).
        close = difflib.get_close_matches(value.strip().casefold(), self._names, n=3, cutoff=0.7)
        suggestions = list(dict.fromkeys(self._names[c] for c in close))  # unique, in order
        message = f"unknown {self.parameter}: '{value}'."
        if suggestions:
            message += " Did you mean " + " or ".join(f"'{s}'" for s in suggestions) + "?"
        else:
            message += " Check the spelling; the valid values are listed in details."
        raise ApiError(
            422,
            message,
            {"parameter": self.parameter, "valid_values": self.valid_values},
        )


def city_vocabulary(cities: list[City]) -> Vocabulary:
    return Vocabulary("city", ((s, c.city) for c in cities for s in [c.city, *c.aliases]))


def technology_vocabulary(config: TechnologiesConfig) -> Vocabulary:
    return Vocabulary(
        "technology",
        ((s, t.name) for t in config.technologies for s in [t.name, *t.aliases]),
    )


def role_vocabulary(roles: RolesConfig) -> Vocabulary:
    categories = roles.role_categories
    names = [categories.default.name, *(r.name for r in categories.rules)]
    return Vocabulary("role", ((n, n) for n in names))


def company_vocabulary(names: Iterable[str]) -> Vocabulary:
    return Vocabulary("company", ((n, n) for n in names))
