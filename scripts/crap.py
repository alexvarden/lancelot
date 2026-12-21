"""CRAP gate: score every function by complexity and test coverage.

CRAP(m) = comp(m)^2 * (1 - cov(m))^3 + comp(m)

Complexity comes from radon; coverage comes from a coverage.py JSON report
(``coverage json``). Per-function coverage is the share of the function's
executable lines that ran. A file missing from the report counts as 0% covered.

Usage:
    python -m scripts.crap --coverage coverage.json src scripts
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from radon.complexity import cc_visit
from radon.visitors import Class

DEFAULT_FAIL = 30.0
DEFAULT_WARN = 15.0

LineSets = tuple[set[int], set[int]]


@dataclass(frozen=True)
class FunctionScore:
    """CRAP inputs and score for one function or method."""

    path: str
    name: str
    lineno: int
    complexity: int
    coverage: float

    @property
    def crap(self) -> float:
        """The function's CRAP score."""
        return crap_score(self.complexity, self.coverage)


def crap_score(complexity: int, coverage: float) -> float:
    """Return the CRAP score for a complexity and a coverage fraction in [0, 1]."""
    if not 0.0 <= coverage <= 1.0:
        raise ValueError(f"coverage must be in [0, 1], got {coverage}")
    return complexity**2 * (1.0 - coverage) ** 3 + complexity


def function_coverage(start: int, end: int, executed: set[int], missing: set[int]) -> float:
    """Return the fraction of executable lines in [start, end] that ran.

    No executable lines in range means the file was never measured, which is
    treated as uncovered.
    """
    ran = sum(1 for line in executed if start <= line <= end)
    not_ran = sum(1 for line in missing if start <= line <= end)
    total = ran + not_ran
    return ran / total if total else 0.0


def iter_functions(source: str) -> Iterator[tuple[str, int, int, int]]:
    """Yield (qualified name, first line, last line, complexity) for each function.

    radon lists methods as top-level blocks carrying their ``classname``, and also
    nested inside their class block; class blocks are skipped to avoid double counting.
    """
    for block in cc_visit(source):
        if isinstance(block, Class):
            continue
        name = f"{block.classname}.{block.name}" if block.classname else block.name
        yield name, block.lineno, block.endline, block.complexity


def load_coverage(report: dict[str, Any]) -> dict[str, LineSets]:
    """Map each measured file path to its (executed, missing) line sets."""
    return {
        Path(name).as_posix(): (set(data["executed_lines"]), set(data["missing_lines"]))
        for name, data in report.get("files", {}).items()
    }


def score_paths(paths: Sequence[str], coverage: dict[str, LineSets]) -> list[FunctionScore]:
    """Score every function in the Python files under ``paths``."""
    scores: list[FunctionScore] = []
    for root in paths:
        for py in sorted(Path(root).rglob("*.py")):
            rel = py.as_posix()
            executed, missing = coverage.get(rel, (set(), set()))
            for name, start, end, complexity in iter_functions(py.read_text()):
                cov = function_coverage(start, end, executed, missing)
                scores.append(FunctionScore(rel, name, start, complexity, cov))
    return scores


def format_report(scores: list[FunctionScore], top: int, warn: float, fail: float) -> str:
    """Render the worst ``top`` functions plus warning and failure counts."""
    worst = sorted(scores, key=lambda s: s.crap, reverse=True)[:top]
    lines = [f"{'CRAP':>7}  {'comp':>4}  {'cov':>5}  function"]
    lines += [
        f"{s.crap:7.1f}  {s.complexity:4d}  {s.coverage:5.0%}  {s.path}:{s.lineno} {s.name}"
        for s in worst
    ]
    warned = sum(1 for s in scores if warn < s.crap <= fail)
    failed = sum(1 for s in scores if s.crap > fail)
    lines.append(
        f"{len(scores)} functions · {warned} over warn ({warn:g}) · {failed} over fail ({fail:g})"
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CRAP gate. Returns 1 if any function scores above the fail threshold."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("paths", nargs="*", default=["src", "scripts"])
    parser.add_argument("--coverage", default="coverage.json")
    parser.add_argument("--fail", type=float, default=DEFAULT_FAIL)
    parser.add_argument("--warn", type=float, default=DEFAULT_WARN)
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args(argv)

    coverage = load_coverage(json.loads(Path(args.coverage).read_text()))
    scores = score_paths(args.paths, coverage)
    print(format_report(scores, args.top, args.warn, args.fail))
    return 1 if any(s.crap > args.fail for s in scores) else 0


if __name__ == "__main__":
    sys.exit(main())
