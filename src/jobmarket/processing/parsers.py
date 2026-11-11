"""Turning a raw job payload into a source-independent JobRecord (SRS 4.3, step 1).

One parse function per source. Everything after parsing works only with JobRecord,
so adding Comeet later means adding one function here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from jobmarket.processing.text import clean_whitespace, html_to_text


@dataclass(frozen=True)
class JobRecord:
    title: str
    location_raw: str | None
    department: str | None
    description_text: str | None
    url: str | None
    published_at: datetime | None  # UTC


def parse_datetime(value: Any) -> datetime | None:
    """ISO 8601 with offset ("2026-11-01T07:52:59-05:00") -> UTC datetime. Bad value -> None."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None  # unknown time zone: better no date than a wrong one
    return parsed.astimezone(UTC)


def parse_greenhouse(payload: dict[str, Any]) -> JobRecord | None:
    """None if the job is unusable (no title)."""
    title = clean_whitespace(payload.get("title"))
    if not title:
        return None
    location = payload.get("location") or {}
    departments = [clean_whitespace(d.get("name")) for d in payload.get("departments") or []]
    return JobRecord(
        title=title,
        location_raw=clean_whitespace(location.get("name")),
        department="; ".join(d for d in departments if d) or None,
        description_text=html_to_text(payload.get("content")),
        url=clean_whitespace(payload.get("absolute_url")),
        published_at=parse_datetime(payload.get("first_published")),
    )


PARSERS: dict[str, Callable[[dict[str, Any]], JobRecord | None]] = {
    "greenhouse": parse_greenhouse,
}
