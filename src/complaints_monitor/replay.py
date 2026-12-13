"""Release replay: build and load the warehouse without the latest releases, then add them.

This is the refresh a reporting team does when the FCA and the Ombudsman publish a new
half-year. It checks three things on a separate database, so the main warehouse is untouched:

1. The new half-year arrives in the warehouse and the reporting views.
2. Earlier figures that the new release restates (the FCA revises about ten half-years of market
   totals in each release) reach the warehouse, the reporting view and the analysis tables, and
   replace the old values rather than sitting beside them.
3. Loading the same data a second time leaves every table with the same rows: no duplicates.

Outputs go to data/replay/ (working files) and outputs/replay/ (the evidence).
"""

from __future__ import annotations

import json
import shutil
from dataclasses import replace

import pandas as pd

from . import warehouse
from .periods import label_sort_key
from .settings import Settings, load_settings

MEASURES = [
    "opened",
    "closed",
    "upheld",
    "closed_within_3d",
    "closed_3d_8w",
    "closed_over_8w",
    "redress_upheld",
    "redress_not_upheld",
]
KEY = ["period_label", "product_group"]


def latest_label(settings: Settings) -> str:
    sources = pd.read_csv(settings.config / "sources.csv")
    return max(sources.period_label, key=label_sort_key)


def previous_label(label: str) -> str:
    year, half = label.split(" H")
    return f"{year} H1" if half == "2" else f"{int(year) - 1} H2"


def stage(settings: Settings, name: str) -> Settings:
    """Settings for one replay stage: its own processed, reference and output folders and a
    separate database. The reference folder is a copy, because the build rewrites the firm
    review file from the candidates it finds."""
    base = settings.root / "data" / "replay" / name
    reference = base / "reference"
    if reference.exists():
        shutil.rmtree(reference)
    shutil.copytree(settings.reference, reference)
    return replace(
        settings,
        processed=base / "processed",
        reference=reference,
        outputs=base / "outputs",
        sql_database=f"{settings.sql_database}_Replay",
    )


def _table(name: str, schema: str) -> str:
    return f"{schema}.{warehouse._TARGET.get(name, name)}"


def snapshot(settings: Settings) -> pd.DataFrame:
    """Rows and a content checksum for every warehouse table."""
    rows = []
    with warehouse.connect(settings) as conn:
        cursor = conn.cursor()
        for name, schema in warehouse.TABLES:
            table = _table(name, schema)
            count, checksum = cursor.execute(
                f"SELECT COUNT(*), CHECKSUM_AGG(BINARY_CHECKSUM(*)) FROM {table}"
            ).fetchone()
            rows.append({"table": table, "rows": count, "checksum": checksum})
    return pd.DataFrame(rows)


def market_view(settings: Settings) -> pd.DataFrame:
    with warehouse.connect(settings) as conn:
        return pd.read_sql(
            f"SELECT {', '.join(KEY + MEASURES)}, latest_vintage FROM rpt.v_market_half_year",
            conn,
        )


def revisions(before: pd.DataFrame, after: pd.DataFrame) -> pd.DataFrame:
    """Market figures present before the new release whose value it changed."""
    old = before.melt(id_vars=KEY, value_vars=MEASURES, var_name="measure", value_name="before")
    new = after.melt(id_vars=KEY, value_vars=MEASURES, var_name="measure", value_name="after")
    both = old.merge(new, on=[*KEY, "measure"])
    changed = both[both.before.fillna(-1) != both.after.fillna(-1)]
    return changed.sort_values([*KEY, "measure"]).reset_index(drop=True)


def _view_values(view: pd.DataFrame, keys: pd.DataFrame) -> pd.Series:
    long = view.melt(id_vars=KEY, value_vars=MEASURES, var_name="measure", value_name="value")
    return keys.merge(long, on=[*KEY, "measure"], how="left")["value"]


def _trend_values(trend: pd.DataFrame, keys: pd.DataFrame) -> pd.Series:
    measures = [m for m in MEASURES if m in trend.columns]
    long = trend.melt(id_vars=KEY, value_vars=measures, var_name="measure", value_name="value")
    return keys.merge(long, on=[*KEY, "measure"], how="left")["value"]


def check_revisions(revised: pd.DataFrame, analysis_columns) -> pd.DataFrame:
    """Mark whether each revised figure reached the reporting view and the analysis table.

    The analysis table carries only some measures. A revised figure for a measure it does not
    carry is outside its scope: reported as such, not counted as reaching it. A figure in scope
    reached it only if the table holds the new value.
    """
    revised = revised.copy()
    revised["in_view"] = revised.view_after == revised.after
    revised["in_analysis_scope"] = revised.measure.isin(list(analysis_columns))
    revised["in_analysis"] = revised.in_analysis_scope & (revised.analysis_after == revised.after)
    return revised


def problems(summary: dict) -> list[str]:
    """Reasons the replay failed after the release; empty when it passed."""
    found = []
    if summary["sql_tests_failing"]["after"] or summary["sql_tests_failing"]["reloaded"]:
        found.append("SQL data tests failed")
    if summary["dq_failing_after"]:
        found.append("data-quality checks failed")
    if summary["revised_figures_in_view"] != summary["market_figures_revised"]:
        found.append("a revised figure did not reach the reporting view")
    if summary["revised_figures_in_analysis"] != summary["revised_figures_in_analysis_scope"]:
        found.append("a revised figure the analysis table carries did not reach it")
    if summary["tables_identical_on_reload"] != summary["tables"]:
        found.append("a second load changed a table")
    if summary["tables_matching_processed_files"] != summary["tables"]:
        found.append("a table's rows differ from its processed file")
    return found


def _failing_checks(settings: Settings) -> list[str]:
    checks = pd.read_csv(settings.processed / "dq_checks.csv")
    return checks.loc[checks.status == "fail", "check"].tolist()


def run(settings: Settings | None = None, verbose: bool = True) -> dict:
    from .analysis import analyse
    from .build import build

    settings = settings or load_settings()
    held = latest_label(settings)
    until = previous_label(held)
    out = settings.outputs / "replay"
    out.mkdir(parents=True, exist_ok=True)

    def say(text: str) -> None:
        if verbose:
            print(text)

    # 1. Everything up to the previous half-year, as the warehouse stood before the release.
    before = stage(settings, "before")
    say(f"Stage 1: releases up to {until} (holding back {held})")
    build(before, verbose=False, until=until)
    tests_before = warehouse.load(before, verbose=False)
    snap_before = snapshot(before)
    view_before = market_view(before)
    analyse(before)

    # 2. The held-back releases arrive: rebuild with every release and reload.
    after = stage(settings, "after")
    say(f"Stage 2: all releases, including {held}")
    build(after, verbose=False)
    tests_after = warehouse.load(after, verbose=False)
    snap_after = snapshot(after)
    view_after = market_view(after)
    analyse(after)

    # 3. The same load again.
    say("Stage 3: the same load a second time")
    tests_again = warehouse.load(after, verbose=False)
    snap_again = snapshot(after)

    processed_rows = {
        _table(name, schema): len(pd.read_csv(after.processed / f"{name}.csv"))
        for name, schema in warehouse.TABLES
    }
    tables = snap_before.rename(columns={"rows": "rows_before", "checksum": "checksum_before"})
    tables = tables.merge(snap_after, on="table").merge(
        snap_again.rename(columns={"rows": "rows_reloaded", "checksum": "checksum_reloaded"}),
        on="table",
    )
    tables["rows_in_processed_files"] = tables["table"].map(processed_rows)
    tables["reload_identical"] = (tables.rows == tables.rows_reloaded) & (
        tables.checksum == tables.checksum_reloaded
    )
    tables["rows_match_files"] = tables.rows == tables.rows_in_processed_files
    tables.to_csv(out / "replay_tables.csv", index=False, lineterminator="\n")

    revised = revisions(
        pd.read_csv(before.processed / "fact_fca_market.csv"),
        pd.read_csv(after.processed / "fact_fca_market.csv"),
    )
    keys = revised[[*KEY, "measure"]]
    revised["view_before"] = _view_values(view_before, keys).to_numpy()
    revised["view_after"] = _view_values(view_after, keys).to_numpy()
    trend_after = pd.read_csv(after.outputs / "tables" / "market_trend.csv")
    revised["analysis_after"] = _trend_values(trend_after, keys).to_numpy()
    revised = check_revisions(revised, trend_after.columns)
    revised.to_csv(out / "replay_revisions.csv", index=False, lineterminator="\n")

    new_periods = sorted(set(view_after.period_label) - set(view_before.period_label), key=label_sort_key)
    summary = {
        "held_back": held,
        "replayed_from": until,
        "sql_tests_failing": {
            "before": [name for name, rows in tests_before if rows],
            "after": [name for name, rows in tests_after if rows],
            "reloaded": [name for name, rows in tests_again if rows],
        },
        # Expected before the release: the build checks that every half-year up to the latest
        # listed in config/sources.csv is present, and new close name pairs await review.
        "dq_failing_before": _failing_checks(before),
        "dq_failing_after": _failing_checks(after),
        "new_market_periods": new_periods,
        "market_figures_revised": len(revised),
        "half_years_revised": int(revised.period_label.nunique()),
        "revised_figures_in_view": int(revised.in_view.sum()),
        "revised_figures_in_analysis_scope": int(revised.in_analysis_scope.sum()),
        "revised_figures_in_analysis": int(revised.in_analysis.sum()),
        "revised_figures_outside_analysis": int((~revised.in_analysis_scope).sum()),
        "measures_outside_analysis": sorted(revised.loc[~revised.in_analysis_scope, "measure"].unique()),
        "tables": len(tables),
        "tables_identical_on_reload": int(tables.reload_identical.sum()),
        "tables_matching_processed_files": int(tables.rows_match_files.sum()),
    }
    (out / "replay_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    say(json.dumps(summary, indent=2))
    return summary
