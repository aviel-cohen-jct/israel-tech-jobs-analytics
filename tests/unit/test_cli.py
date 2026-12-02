"""The command line: the exit code is what GitHub Actions reads.

A failed run must end with exit code 1, so the workflow turns red and GitHub emails. The
collector and the database are replaced by stand-ins: no network, no database.
"""

from types import SimpleNamespace

import pytest

from jobmarket import cli
from jobmarket.companies import load_companies


class FakeEngine:
    def dispose(self):
        pass


@pytest.fixture
def no_database(monkeypatch):
    monkeypatch.setattr(cli, "get_engine", lambda: FakeEngine())
    monkeypatch.setattr(cli, "get_session_factory", lambda engine: None)


def collector_that_returns(status: str):
    class FakeCollector:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, companies):
            return SimpleNamespace(status=status)

    return FakeCollector


@pytest.mark.parametrize(
    ("status", "exit_code"),
    [
        ("success", 0),
        ("partial", 0),  # some companies failed: visible in the log and the DB, not an alarm
        ("failed", 1),  # nothing collected: the workflow fails and GitHub emails
    ],
)
def test_collect_exit_code(monkeypatch, no_database, status, exit_code):
    monkeypatch.setattr(cli, "Collector", collector_that_returns(status))
    some_company = load_companies()[0].key
    assert cli.main(["collect", "--only", some_company]) == exit_code


def test_collect_unknown_company_is_an_error(no_database):
    assert cli.main(["collect", "--only", "no-such-company"]) == 2


def test_transform_runs(monkeypatch, no_database):
    calls = []

    class FakeTransformer:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, rebuild):
            calls.append(rebuild)

    monkeypatch.setattr(cli, "Transformer", FakeTransformer)
    assert cli.main(["transform", "--rebuild"]) == 0
    assert calls == [True]
