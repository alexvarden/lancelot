from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import check_docs, crap

SIMPLE = "def f(x):\n    if x:\n        return 1\n    return 2\n"


def test_crap_score_matches_hand_calculation() -> None:
    # complexity 4, half covered: 16 * 0.125 + 4 = 6
    assert crap.crap_score(4, 0.5) == 6.0
    with pytest.raises(ValueError, match="coverage"):
        crap.crap_score(1, 1.5)


def test_function_coverage_counts_lines_in_range() -> None:
    assert crap.function_coverage(1, 4, {1, 2, 9}, {3, 4}) == 0.5
    assert crap.function_coverage(1, 4, set(), set()) == 0.0


def test_iter_functions_names_methods_once() -> None:
    source = "class A:\n    def m(self):\n        return 1\n\n" + SIMPLE
    names = [name for name, *_ in crap.iter_functions(source)]
    assert sorted(names) == ["A.m", "f"]


def test_main_fails_untested_complex_code_and_passes_covered(tmp_path: Path) -> None:
    module = tmp_path / "mod.py"
    module.write_text(SIMPLE)
    report = tmp_path / "coverage.json"
    covered = {"executed_lines": [1, 2, 3, 4], "missing_lines": []}
    report.write_text(json.dumps({"files": {module.as_posix(): covered}}))
    assert crap.main([str(tmp_path), "--coverage", str(report)]) == 0
    assert crap.main([str(tmp_path), "--coverage", str(report), "--fail", "1"]) == 1
    text = crap.format_report(crap.score_paths([str(tmp_path)], {}), 5, 15, 30)
    assert "1 functions" in text


def _docs_repo(root: Path) -> None:
    (root / "src" / "pkg").mkdir(parents=True)
    (root / "src" / "pkg" / "__init__.py").write_text("")
    plans = root / "docs" / "plans"
    plans.mkdir(parents=True)
    (plans / "0001-x.md").write_text("Status: draft\n## Goal\n## Tasks\n## Acceptance criteria\n")


def test_docs_check_reports_missing_readme_and_index(tmp_path: Path) -> None:
    _docs_repo(tmp_path)
    errors = check_docs.run_checks(tmp_path)
    assert any("package has no README.md" in e for e in errors)
    assert any("not listed in" in e for e in errors)
    assert check_docs.main([str(tmp_path)]) == 1


def test_docs_check_passes_complete_repo(tmp_path: Path) -> None:
    _docs_repo(tmp_path)
    (tmp_path / "src" / "pkg" / "README.md").write_text("pkg")
    (tmp_path / "docs" / "plans" / "README.md").write_text("0001-x.md")
    (tmp_path / "docs" / "decisions").mkdir()
    (tmp_path / "docs" / "decisions" / "0001-y.md").write_text("Status: x\n## Context\n")
    errors = check_docs.run_checks(tmp_path)
    assert errors == [
        f"{tmp_path.as_posix()}/docs/decisions/0001-y.md: not listed in "
        f"{tmp_path.as_posix()}/docs/decisions/README.md",
        f"{tmp_path.as_posix()}/docs/decisions/0001-y.md: missing '## Decision'",
        f"{tmp_path.as_posix()}/docs/decisions/0001-y.md: missing '## Consequences'",
    ]
    (tmp_path / "docs" / "decisions" / "0001-y.md").unlink()
    assert check_docs.main([str(tmp_path)]) == 0
