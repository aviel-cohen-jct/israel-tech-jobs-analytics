"""The cloud database address must never reach git.

Power BI stores the Neon server address in the dashboard project, in the NeonHost parameter
(expressions.tmdl). That file is in .gitignore, with an example copy next to it
(dashboard/expressions.example.tmdl). These tests are the safety net. They look at what git
would publish (tracked files and new files that are not ignored), and print only file names,
never the address.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PARAMETER_FILE = (
    ROOT / "dashboard" / "israel-tech-jobs.SemanticModel" / "definition" / "expressions.tmdl"
)


def files_git_would_publish() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.splitlines()


def test_dashboard_files_with_data_or_address_are_not_published():
    """The .pbix (holds everything), the data copy and the parameter file stay local."""
    published = [
        name
        for name in files_git_would_publish()
        if name.startswith("dashboard/")
        and (name.endswith((".pbix", "cache.abf")) or name.endswith("/expressions.tmdl"))
    ]
    assert published == []


def test_the_real_address_is_in_no_published_file():
    """Only on a machine with the dashboard (not in CI): look for the actual address."""
    if not PARAMETER_FILE.is_file():
        pytest.skip("no local Power BI parameter file")
    match = re.search(rb'NeonHost\s*=\s*"([^"]+)"', PARAMETER_FILE.read_bytes())
    assert match, "NeonHost parameter not found"
    address = match.group(1)

    leaking = [
        name
        for name in files_git_would_publish()
        if (ROOT / name).is_file() and address in (ROOT / name).read_bytes()
    ]
    assert leaking == [], f"These files contain the real address: {leaking}"
