"""Finding named technologies in a job's title and description (SRS 4.3 step 4).

The dictionary lives in config/technologies.yaml; see the comments there for the rules.

Two things make this harder than matching cities or roles:
- Names with symbols: "C#", "C++", ".NET", "Node.js". A normal "whole word" regex (\\b) breaks on
  them, so word edges are defined by hand: a name must not touch a letter, digit or one of . # +
- Names that are also English words: "Go", "Excel", "Spark". These are matched case-sensitively
  (match_case), and phrases like "Go-To-Market" or "R&D" are removed before searching.
"""

import re
from pathlib import Path

import yaml
from pydantic import BaseModel

DEFAULT_TECHNOLOGIES_FILE = Path("config/technologies.yaml")

# A name must not be glued to a letter/digit or to . # + - on its left
# ("ASP.NET" is not ".NET", "Objective-C" is not "C"), and not to a letter/digit or # + on its
# right, nor to ".something" ("Node.js" is not "Node", "C#" is not "C").
_LEFT = r"(?<![\w.#+\-])"
_RIGHT = r"(?![\w#+]|\.\w)"


class Technology(BaseModel):
    name: str
    category: str
    aliases: list[str]
    match_case: bool = False


class TechnologiesConfig(BaseModel):
    ignore_phrases: list[str] = []
    technologies: list[Technology]


def load_technologies(path: Path = DEFAULT_TECHNOLOGIES_FILE) -> TechnologiesConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return TechnologiesConfig.model_validate(data)


def _alias_pattern(alias: str, match_case: bool) -> re.Pattern[str]:
    # Inside a name, a space also matches "-" or several spaces ("Spring-Boot", "Power  BI").
    body = r"[\s\-]+".join(re.escape(part) for part in alias.split())
    return re.compile(_LEFT + body + _RIGHT, 0 if match_case else re.IGNORECASE)


class TechnologyExtractor:
    def __init__(self, config: TechnologiesConfig):
        self._ignore = [
            re.compile(re.escape(p).replace(r"\ ", r"[\s\-]+"), re.IGNORECASE)
            for p in config.ignore_phrases
        ]
        # Every alias of every technology, longest first, so "Spring Boot" is tried before
        # "Spring" and "Claude Code" before "Claude".
        aliases = [(alias, tech) for tech in config.technologies for alias in tech.aliases]
        aliases.sort(key=lambda item: len(item[0]), reverse=True)
        self._patterns = [(_alias_pattern(a, t.match_case), t.name) for a, t in aliases]

    def extract(self, text: str | None) -> set[str]:
        """Names of the technologies mentioned in the text (each counted once)."""
        if not text:
            return set()
        for pattern in self._ignore:
            text = pattern.sub(" ", text)
        found: set[str] = set()
        for pattern, name in self._patterns:
            # Replace each match with spaces of the same length: the text is "used up" there,
            # so a shorter alias ("Claude") cannot match inside a longer one ("Claude Code").
            text, n = pattern.subn(lambda m: " " * len(m.group()), text)
            if n:
                found.add(name)
        return found
