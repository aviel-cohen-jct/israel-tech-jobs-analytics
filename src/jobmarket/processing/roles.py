"""Classifying a job by its title: role category, is_tech, seniority, employment type.

The rules live in config/roles.yaml. Each list is checked top to bottom and the first rule with
a matching keyword wins, so the order in the file decides between competing words
("Product Manager - AI Security" is Product, not Security).
"""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel

from jobmarket.processing.text import normalize_for_matching, phrase_pattern

DEFAULT_ROLES_FILE = Path("config/roles.yaml")


class CategoryDefault(BaseModel):
    name: str
    is_tech: bool


class CategoryRule(CategoryDefault):
    keywords: list[str]


class CategoryRules(BaseModel):
    default: CategoryDefault
    rules: list[CategoryRule]


class LevelRule(BaseModel):
    name: str
    keywords: list[str]


class LevelRules(BaseModel):
    default: str
    rules: list[LevelRule]


class RolesConfig(BaseModel):
    role_categories: CategoryRules
    seniority: LevelRules
    employment_types: LevelRules


def load_roles(path: Path = DEFAULT_ROLES_FILE) -> RolesConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return RolesConfig.model_validate(data)


@dataclass(frozen=True)
class RoleInfo:
    role_category: str
    is_tech: bool
    seniority: str
    employment_type: str
    classified: bool  # False = no category rule matched (role_category is the default)


def _compile(keywords: list[str]) -> list[re.Pattern[str]]:
    return [phrase_pattern(k) for k in keywords]


class RoleClassifier:
    def __init__(self, config: RolesConfig):
        cats = config.role_categories
        self._default_category = cats.default
        self._categories = [(rule, _compile(rule.keywords)) for rule in cats.rules]
        self._seniority = [(r.name, _compile(r.keywords)) for r in config.seniority.rules]
        self._seniority_default = config.seniority.default
        self._employment = [(r.name, _compile(r.keywords)) for r in config.employment_types.rules]
        self._employment_default = config.employment_types.default

    @staticmethod
    def _first(text: str, rules: list) -> object | None:
        for value, patterns in rules:
            if any(p.search(text) for p in patterns):
                return value
        return None

    def classify(self, title: str) -> RoleInfo:
        text = normalize_for_matching(title)
        category = self._first(text, self._categories)
        chosen = category or self._default_category
        return RoleInfo(
            role_category=chosen.name,
            is_tech=chosen.is_tech,
            seniority=self._first(text, self._seniority) or self._seniority_default,
            employment_type=self._first(text, self._employment) or self._employment_default,
            classified=category is not None,
        )
