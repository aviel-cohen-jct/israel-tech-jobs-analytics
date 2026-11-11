from jobmarket.processing.text import clean_whitespace, html_to_text


def test_clean_whitespace():
    assert clean_whitespace("  Senior  Backend\tEngineer \n") == "Senior Backend Engineer"
    assert clean_whitespace("   ") is None
    assert clean_whitespace(None) is None


def test_html_to_text_unescapes_and_strips_tags():
    """Greenhouse sends escaped HTML: the tags themselves arrive as &lt;p&gt;."""
    raw = (
        "&lt;p&gt;&lt;strong&gt;About us:&lt;/strong&gt; we build &amp;amp; ship.&lt;/p&gt;"
        "&lt;ul&gt;&lt;li&gt;Python&lt;/li&gt;&lt;li&gt;C#  and  .NET&lt;/li&gt;&lt;/ul&gt;"
    )
    assert html_to_text(raw) == "About us: we build & ship.\nPython\nC# and .NET"


def test_html_to_text_empty():
    assert html_to_text(None) is None
    assert html_to_text("") is None
    assert html_to_text("&lt;p&gt; &lt;/p&gt;") is None
