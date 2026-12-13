import pandas as pd

from complaints_monitor.build import load_sources
from complaints_monitor.replay import check_revisions, previous_label, problems, revisions
from complaints_monitor.settings import load_settings


def test_previous_label():
    assert previous_label("2026 H1") == "2025 H2"
    assert previous_label("2025 H2") == "2025 H1"


def test_sources_until_drops_later_releases():
    settings = load_settings()
    every = load_sources(settings)
    held = load_sources(settings, until="2025 H2")
    assert "2026 H1" in set(every.period_label)
    assert "2026 H1" not in set(held.period_label)
    assert len(every) - len(held) == (every.period_label == "2026 H1").sum()


def test_revisions_lists_changed_figures_only():
    measures = {
        m: [1.0, 2.0]
        for m in [
            "opened",
            "closed",
            "upheld",
            "closed_within_3d",
            "closed_3d_8w",
            "closed_over_8w",
            "redress_upheld",
            "redress_not_upheld",
        ]
    }
    before = pd.DataFrame({"period_label": ["2025 H1", "2025 H2"], "product_group": ["A", "A"], **measures})
    after = before.copy()
    after.loc[1, "opened"] = 3.0
    after.loc[0, "redress_upheld"] = None
    new_half = before.iloc[[1]].assign(period_label="2026 H1")
    changed = revisions(before, pd.concat([after, new_half], ignore_index=True))
    assert changed[["period_label", "measure"]].values.tolist() == [
        ["2025 H1", "redress_upheld"],
        ["2025 H2", "opened"],
    ]


def _revised(analysis_after):
    return pd.DataFrame(
        {
            "measure": ["opened", "closed", "closed_3d_8w"],
            "after": [10.0, 20.0, 30.0],
            "view_after": [10.0, 20.0, 30.0],
            "analysis_after": analysis_after,
        }
    )


def test_measure_outside_analysis_table_is_reported_not_passed():
    checked = check_revisions(_revised([10.0, 20.0, None]), ["period_label", "opened", "closed"])
    assert checked.in_view.tolist() == [True, True, True]
    assert checked.in_analysis_scope.tolist() == [True, True, False]
    assert checked.in_analysis.tolist() == [True, True, False]


def test_missing_or_wrong_value_in_analysis_table_fails():
    checked = check_revisions(_revised([10.0, None, None]), ["opened", "closed"])
    assert checked.in_analysis.tolist() == [True, False, False]
    checked = check_revisions(_revised([10.0, 19.0, None]), ["opened", "closed"])
    assert checked.in_analysis.tolist() == [True, False, False]


def _summary(**changes):
    summary = {
        "sql_tests_failing": {"after": [], "reloaded": []},
        "dq_failing_after": [],
        "market_figures_revised": 51,
        "revised_figures_in_view": 51,
        "revised_figures_in_analysis_scope": 44,
        "revised_figures_in_analysis": 44,
        "tables": 12,
        "tables_identical_on_reload": 12,
        "tables_matching_processed_files": 12,
    }
    return {**summary, **changes}


def test_problems_pass_and_fail():
    assert problems(_summary()) == []
    assert problems(_summary(revised_figures_in_analysis=43)) == [
        "a revised figure the analysis table carries did not reach it"
    ]
    assert problems(_summary(revised_figures_in_view=50)) == [
        "a revised figure did not reach the reporting view"
    ]
