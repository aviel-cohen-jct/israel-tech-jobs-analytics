"""Small text-cleaning helpers used by the parsers."""

import html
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
