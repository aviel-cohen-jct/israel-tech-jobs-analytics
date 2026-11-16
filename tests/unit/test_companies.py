import pytest
from pydantic import ValidationError

from jobmarket.companies import load_companies


def write(tmp_path, content: str):
    path = tmp_path / "companies.yaml"
    path.write_text(content, encoding="utf-8")
    return path


def test_loads_enabled_companies_only(tmp_path):
    path = write(
        tmp_path,
        """
companies:
  - { name: A, ats: greenhouse, board_token: a, enabled: true }
  - { name: B, ats: greenhouse, board_token: b, enabled: false }
""",
    )
    companies = load_companies(path)
    assert [c.key for c in companies] == ["a"]
    assert len(load_companies(path, only_enabled=False)) == 2


def test_greenhouse_company_requires_board_token(tmp_path):
    path = write(tmp_path, "companies:\n  - { name: A, ats: greenhouse }\n")
    with pytest.raises(ValidationError, match="board_token"):
        load_companies(path)


def test_ashby_company_uses_board(tmp_path):
    path = write(tmp_path, "companies:\n  - { name: L, ats: ashby, board: lemonade }\n")
    assert load_companies(path)[0].key == "lemonade"


def test_ashby_company_requires_board(tmp_path):
    path = write(tmp_path, "companies:\n  - { name: L, ats: ashby, board_token: lemonade }\n")
    with pytest.raises(ValidationError, match="need a board"):
        load_companies(path)


@pytest.mark.parametrize("ats", ["workday", "comeet"])  # comeet removed (SRS D-18)
def test_unknown_ats_is_rejected(tmp_path, ats):
    path = write(tmp_path, f"companies:\n  - {{ name: A, ats: {ats}, board_token: a }}\n")
    with pytest.raises(ValidationError):
        load_companies(path)


def test_duplicate_company_is_rejected(tmp_path):
    path = write(
        tmp_path,
        """
companies:
  - { name: A, ats: greenhouse, board_token: a }
  - { name: A again, ats: greenhouse, board_token: a }
""",
    )
    with pytest.raises(ValidationError, match="duplicate"):
        load_companies(path)


def test_real_companies_file_is_valid():
    companies = load_companies()
    assert len(companies) > 0
    assert {c.ats for c in companies} <= {"greenhouse", "ashby", "lever"}
