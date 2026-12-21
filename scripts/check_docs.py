"""Docs gate: keep package READMEs, plans and ADRs complete and indexed.

Checks:
    * every package under ``src/`` or ``packages/*/src/`` has a README.md
    * every numbered plan and ADR is listed in its folder's README.md index
    * every plan and ADR contains its required fields

Usage:
    python -m scripts.check_docs [repo root]
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path

NUMBERED = re.compile(r"^\d{4}-[a-z0-9-]+\.md$")

PLAN_FIELDS = ("Status:", "## Goal", "## Tasks", "## Acceptance criteria")
ADR_FIELDS = ("Status:", "## Context", "## Decision", "## Consequences")
PROTOTYPE_FIELDS = ("Status:", "## What it tests", "## Feedback", "## Decision")


def numbered_docs(folder: Path) -> list[Path]:
    """Return the NNNN-slug.md files in ``folder``, sorted."""
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if NUMBERED.match(p.name))


def source_roots(root: Path) -> list[Path]:
    """Return ``src/`` plus each workspace package's ``packages/*/src``."""
    return [p for p in [root / "src", *sorted(root.glob("packages/*/src"))] if p.is_dir()]


def missing_package_readmes(src: Path) -> list[str]:
    """Return an error for each package directory without a README.md."""
    return [
        f"{init.parent.as_posix()}: package has no README.md"
        for init in sorted(src.rglob("__init__.py"))
        if not (init.parent / "README.md").exists()
    ]


def unindexed(folder: Path) -> list[str]:
    """Return an error for each numbered doc not mentioned in the folder's README.md."""
    docs = numbered_docs(folder)
    if not docs:
        return []
    index = folder / "README.md"
    text = index.read_text() if index.exists() else ""
    return [f"{d.as_posix()}: not listed in {index.as_posix()}" for d in docs if d.name not in text]


def missing_fields(folder: Path, fields: Sequence[str]) -> list[str]:
    """Return an error for each numbered doc missing a required field."""
    errors: list[str] = []
    for doc in numbered_docs(folder):
        text = doc.read_text()
        errors += [f"{doc.as_posix()}: missing '{f}'" for f in fields if f not in text]
    return errors


def run_checks(root: Path) -> list[str]:
    """Run every docs check under ``root`` and return all errors."""
    docs = root / "docs"
    errors = [e for src in source_roots(root) for e in missing_package_readmes(src)]
    for folder, fields in (
        (docs / "plans", PLAN_FIELDS),
        (docs / "decisions", ADR_FIELDS),
        (docs / "prototypes", PROTOTYPE_FIELDS),
    ):
        errors += unindexed(folder) + missing_fields(folder, fields)
    return errors


def main(argv: Sequence[str] | None = None) -> int:
    """Print docs errors and return 1 if there are any."""
    args = list(sys.argv[1:] if argv is None else argv)
    errors = run_checks(Path(args[0]) if args else Path("."))
    for error in errors:
        print(error)
    if errors:
        print(f"docs check failed: {len(errors)} problem(s)")
        return 1
    print("docs check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
