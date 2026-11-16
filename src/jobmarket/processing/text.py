"""Small text-cleaning helpers used by the parsers."""

import html
import re
from html.parser import HTMLParser

# Tags that start a new line in the visible text.
_BLOCK_TAGS = {
    "p", "div", "br", "li", "ul", "ol", "tr", "table", "section",
    "h1", "h2", "h3", "h4", "h5", "h6",
}  # fmt: skip


def clean_whitespace(value: str | None) -> str | None:
    """Collapse runs of whitespace to one space and trim. Empty -> None."""
    if value is None:
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def html_to_text(value: str | None) -> str | None:
    """Turn an HTML description into plain text: one line per paragraph / list item.

    Greenhouse sends the HTML itself escaped ("&lt;p&gt;..."), so it is unescaped first.
    """
    if not value:
        return None
    parser = _TextExtractor()
    parser.feed(html.unescape(value))
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    text = "\n".join(line for line in lines if line)
    return text or None


def clean_multiline(value: str | None) -> str | None:
    """Plain text with paragraphs: tidy every line, drop empty lines. Empty -> None."""
    if not value:
        return None
    lines = (" ".join(line.split()) for line in value.splitlines())
    text = "\n".join(line for line in lines if line)
    return text or None


def normalize_for_matching(text: str) -> str:
    """Lowercase; "-" "–" "/" "," "(" ")" etc. become spaces; one apostrophe style; single spaces.

    Used for keyword matching (cities, roles), never for stored values.
    "Front-End Team lead" -> "front end team lead",  "Ra’anana" -> "ra'anana".
    """
    text = text.casefold().replace("’", "'")
    text = re.sub(r"[-–—/,()|;:\[\]]", " ", text)
    return " ".join(text.split())


def phrase_pattern(phrase: str) -> re.Pattern[str]:
    """Regex that finds a whole phrase in normalized text: "sales" does not match "salesforce"."""
    return re.compile(rf"(?<!\w){re.escape(normalize_for_matching(phrase))}(?!\w)")
