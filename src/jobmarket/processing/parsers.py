"""Turning a raw job payload into a source-independent JobRecord (SRS 4.3, step 1).

One parse function per source. Everything after parsing works only with JobRecord,
so adding a new ATS means adding one function here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from jobmarket.processing.text import clean_multiline, clean_whitespace, html_to_text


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


def _ashby_place(location: Any, address: Any) -> str | None:
    """One Ashby location as text, with the structured city/country added when missing.

    "TLV" + {addressLocality: "Tel Aviv", addressCountry: "Israel"} -> "TLV (Tel Aviv, Israel)"
    """
    postal = (address or {}).get("postalAddress") or {}
    detail = ", ".join(
        part for part in (postal.get("addressLocality"), postal.get("addressCountry")) if part
    )
    name = clean_whitespace(location if isinstance(location, str) else None)
    if name and detail and detail.casefold() not in name.casefold():
        return f"{name} ({detail})"
    return name or clean_whitespace(detail)


def parse_ashby(payload: dict[str, Any]) -> JobRecord | None:
    """None if the job is unusable (no title).

    location_raw holds the primary location first, then the secondary ones (other cities where
    the same job can be done). If any of them is in Israel, the job counts as Israeli, and the
    Israeli city is the one recognized.
    """
    title = clean_whitespace(payload.get("title"))
    if not title:
        return None
    places = [_ashby_place(payload.get("location"), payload.get("address"))]
    places += [
        _ashby_place(s.get("location"), s.get("address"))
        for s in payload.get("secondaryLocations") or []
    ]
    description = clean_multiline(payload.get("descriptionPlain")) or html_to_text(
        payload.get("descriptionHtml")
    )
    return JobRecord(
        title=title,
        location_raw="; ".join(p for p in places if p) or None,
        department=clean_whitespace(payload.get("department")),
        description_text=description,
        url=clean_whitespace(payload.get("jobUrl")),
        # publishedAt is when the job was LAST published (Greenhouse gives the first time).
        published_at=parse_datetime(payload.get("publishedAt")),
    )


PARSERS: dict[str, Callable[[dict[str, Any]], JobRecord | None]] = {
    "greenhouse": parse_greenhouse,
    "ashby": parse_ashby,
}
