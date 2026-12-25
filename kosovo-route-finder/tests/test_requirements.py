"""``requirements.txt`` (for pip users) must match ``uv.lock``; it is exported, never edited."""

import re
import tomllib
from pathlib import Path
from typing import Any

PROJECT = Path(__file__).resolve().parents[1]
EXPORT = "uv export --locked --no-hashes --no-default-groups -o requirements.txt"


def _toml(name: str) -> dict[str, Any]:
    return tomllib.loads((PROJECT / name).read_text(encoding="utf-8"))


def _requirements() -> list[str]:
    """The requirement lines, without comments and environment markers."""
    lines = (PROJECT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    return [line.split(";")[0].strip() for line in lines if line.strip() and "#" not in line]


def _names(dependencies: list[str]) -> set[str]:
    return {re.split(r"[^\w.-]", dependency)[0] for dependency in dependencies}


def test_versions_match_the_lock() -> None:
    package, *pinned = _requirements()
    assert package == "-e .", "an editable install, or the app can't find data/"
    locked = {f"{p['name']}=={p.get('version')}" for p in _toml("uv.lock")["package"]}
    assert set(pinned) <= locked, f"outdated, run: {EXPORT}"


def test_holds_exactly_the_runtime_packages() -> None:
    project = _toml("pyproject.toml")
    names = _names(_requirements()[1:])
    groups = [d for group in project["dependency-groups"].values() for d in group]
    assert _names(project["project"]["dependencies"]) <= names
    assert not _names(groups) & names, "test and report packages don't belong here"
