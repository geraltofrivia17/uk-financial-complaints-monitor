import pandas as pd

from complaints_monitor.build import load_sources
from complaints_monitor.replay import previous_label, revisions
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
