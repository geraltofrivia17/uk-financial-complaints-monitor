"""Checks on the Power BI semantic model (TMDL text), which cannot be run in CI."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEASURES = ROOT / "powerbi" / "ComplaintsMonitor.SemanticModel" / "definition" / "tables"


def measures() -> dict[str, str]:
    """Measure name -> DAX expression, from the measures table."""
    text = (MEASURES / "Key measures.tmdl").read_text(encoding="utf-8")
    found = {}
    for m in re.finditer(
        r"^\tmeasure '((?:[^']|'')+)' =(.*?)(?=^\t\t[a-zA-Z]+:)", text, re.MULTILINE | re.DOTALL
    ):
        found[m.group(1).replace("''", "'")] = " ".join(m.group(2).split())
    return found


def test_measure_count_matches_the_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    stated = int(re.search(r"The DAX measures \((\d+),", readme).group(1))
    assert len(measures()) == stated


def test_firm_rates_leave_out_rows_without_a_published_rate():
    """Some firm rows publish closed complaints but no uphold rate or 3-day share. Those rows'
    closed counts must not enter the denominator, or combined rows read too low."""
    m = measures()
    for name, column in (
        ("Firm uphold rate", "upheld_derived"),
        ("Firm closed within 3 days", "closed_3d_derived"),
    ):
        expression = m[name]
        assert f"NOT ISBLANK ( 'Firm half-year'[{column}] )" in expression, name
        assert "[Firm complaints closed]" not in expression, name
