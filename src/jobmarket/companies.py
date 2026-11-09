"""Loading and validating config/companies.yaml."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

DEFAULT_COMPANIES_FILE = Path("config/companies.yaml")


class Company(BaseModel):
    # Allow informational extra fields (e.g. israel_jobs_at_verification).
    model_config = ConfigDict(extra="allow")

    name: str
    ats: Literal["greenhouse", "comeet", "lever"]
    enabled: bool = True
    board_token: str | None = None  # greenhouse

    @model_validator(mode="after")
    def _check_identifiers(self) -> "Company":
        if self.ats == "greenhouse" and not self.board_token:
            raise ValueError(f"{self.name}: greenhouse companies need a board_token")
        return self

    @property
    def key(self) -> str:
        """Identifier of the company inside its ATS. Stored as company_key in the raw layer."""
        if self.ats == "greenhouse":
            assert self.board_token is not None
            return self.board_token
        raise NotImplementedError(f"ATS '{self.ats}' is not supported yet")


class CompaniesFile(BaseModel):
    model_config = ConfigDict(extra="allow")

    companies: list[Company]

    @model_validator(mode="after")
    def _check_unique(self) -> "CompaniesFile":
        seen: set[tuple[str, str]] = set()
        for c in self.companies:
            ident = (c.ats, c.key)
            if ident in seen:
                raise ValueError(f"duplicate company entry: {ident}")
            seen.add(ident)
        return self


def load_companies(
    path: Path = DEFAULT_COMPANIES_FILE, *, only_enabled: bool = True
) -> list[Company]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    companies = CompaniesFile.model_validate(data).companies
    return [c for c in companies if c.enabled] if only_enabled else companies
