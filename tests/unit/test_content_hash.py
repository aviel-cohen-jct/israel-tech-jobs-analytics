from jobmarket.ingestion import content_hash


def test_same_content_different_key_order_gives_same_hash():
    a = {"id": 1, "title": "Backend Engineer", "location": {"name": "Tel Aviv"}}
    b = {"location": {"name": "Tel Aviv"}, "title": "Backend Engineer", "id": 1}
    assert content_hash(a) == content_hash(b)


def test_any_change_gives_different_hash():
    a = {"id": 1, "title": "Backend Engineer"}
    b = {"id": 1, "title": "Senior Backend Engineer"}
    assert content_hash(a) != content_hash(b)


def test_hebrew_text_is_supported():
    assert len(content_hash({"title": "מפתח/ת בקאנד"})) == 64
