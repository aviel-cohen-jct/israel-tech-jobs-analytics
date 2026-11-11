"""Recognizing Israeli cities in free-text locations (SRS 4.3, D-08, D-15).

The dictionary lives in config/locations.yaml. Examples of what sources send:
    "Tel Aviv", "Tel Aviv District, Israel", "Herzliya, Tel Aviv District, Israel",
    "Tel Aviv/ Netanya, Israel", "Ramat Gan (Hybrid)"
"""

import re
from pathlib import Path

import yaml
from pydantic import BaseModel

DEFAULT_LOCATIONS_FILE = Path("config/locations.yaml")

_ISRAEL = re.compile(r"(?<!\w)(israel|ישראל)(?!\w)")


class City(BaseModel):
    city: str
    region: str
    aliases: list[str] = []


class LocationsFile(BaseModel):
    cities: list[City]


def load_cities(path: Path = DEFAULT_LOCATIONS_FILE) -> list[City]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return LocationsFile.model_validate(data).cities


def _normalize(text: str) -> str:
    """Lowercase, treat "-" "/" "," "(" ")" as spaces, unify apostrophes, collapse spaces."""
    text = text.casefold().replace("’", "'")
    text = re.sub(r"[-/,()|;]", " ", text)
    return " ".join(text.split())


class LocationMatcher:
    def __init__(self, cities: list[City]):
        # (pattern, city) for every name of every city. Longer names first, so that
        # "tel aviv district" is tried before "tel aviv" (both give the same city anyway).
        names = [(name, c) for c in cities for name in [c.city, *c.aliases]]
        names.sort(key=lambda item: len(item[0]), reverse=True)
        self._patterns = [
            (re.compile(rf"(?<!\w){re.escape(_normalize(name))}(?!\w)"), city)
            for name, city in names
        ]

    def match(self, location: str | None) -> City | None:
        """The city written first in the text, or None."""
        if not location:
            return None
        text = _normalize(location)
        best: tuple[int, City] | None = None
        for pattern, city in self._patterns:
            m = pattern.search(text)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), city)
        return best[1] if best else None

    def is_israel(self, location: str | None) -> bool:
        """A known Israeli city, or the word Israel itself."""
        if not location:
            return False
        return self.match(location) is not None or bool(_ISRAEL.search(_normalize(location)))
