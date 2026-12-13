# Refresh and handover guide

How to add a new half-year when the FCA and the Financial Ombudsman Service publish their next complaints data, and how to check the refresh worked. Written for someone taking over the project.

## Before you start

- Windows, Python 3.13, the project's virtual environment (`.venv`) and SQL Server (Express is enough), as in the README's "Run it" section.
- The FCA publishes firm-level and aggregate data twice a year. The Ombudsman publishes business data on its own half-years (April to September and October to March since 2026).
- Allow about an hour, most of it reviewing new firm name pairs and reading the data-quality results.

## Steps

1. **List the new files.** Add one row per new release to `config/sources.csv`: source (`FCA` or `FOS`), period label as published (for example `2026 H2`), kind (`firm`, `aggregate` or `business`), file name and download address. Copy the address from the publisher's page; the file names change from release to release.
2. **New Ombudsman period?** If the Ombudsman has published a period that is not in `config/fos_periods.csv`, add its label, start date and end date there.
3. **Download.** `python -m complaints_monitor download`. Each file is saved under `data/raw/` and recorded in `data/raw/download_manifest.csv`.
4. **Build.** `python -m complaints_monitor build`. It prints every data-quality check. New layouts in the published workbooks show up here as errors or as new entries in `data/processed/issues.csv`; fix the parser before going on.
5. **Review new name pairs.** If the check "Every close name pair has a review decision" fails, open `data/reference/firm_map_review.csv`. For each row with an empty `decision`, look the two names up (FCA register, the Ombudsman's business name) and write `accept` or `reject` with a short `review_note`. Then build again until the check passes. Do not accept a pair on name similarity alone: most close pairs are different firms.
6. **Load and test.** `python -m complaints_monitor load` rebuilds the warehouse from `data/processed` and runs the SQL data tests. Every test should pass.
7. **Findings and README.** `python -m complaints_monitor analyse`, then `python -m complaints_monitor report`. Read the new README text before publishing it: the wording is generated, but the reader should still check the figures make sense.
8. **Check the refresh.** `python -m complaints_monitor replay` (below).
9. **Power BI.** Open `powerbi/ComplaintsMonitor.pbip` in Power BI Desktop, select Refresh, and check that the slicers default to the new half-year on each page. Save, then update the screenshots in `docs/images/` if the README shows them: File > Export > Export to PDF, then render pages 1 to 3 to PNG at 1600 px wide (screen captures can shift colours; the PDF export keeps the report's exact colours). If the report is shared from the Power BI Service, publish again (File > Publish > My workspace, replace): the Service copy is a snapshot with no scheduled refresh, so it does not update on its own.
10. **Tests and commit.** `pytest` (set `COMPLAINTS_SQL_TESTS=1` to include the SQL Server tests), `ruff check src tests`, then commit with a message naming the half-year.

## Checking the refresh: `replay`

`python -m complaints_monitor replay` repeats the latest refresh on a separate database (`ComplaintsMonitor_Replay`), so the main warehouse is not touched. It holds back the latest half-year in `config/sources.csv`, builds and loads without it, then adds it and loads twice. It writes:

- `outputs/replay/replay_summary.json`: the overall result;
- `outputs/replay/replay_tables.csv`: rows and a checksum for every warehouse table before the release, after it, and after loading the same data again;
- `outputs/replay/replay_revisions.csv`: every market figure the new release changed, with its value before and after, in the warehouse view used by Power BI (`rpt.v_market_half_year`), and in the analysis table (`outputs/tables/market_trend.csv`). The analysis table does not carry every measure; a figure for a measure it does not hold is marked as outside its scope (`in_analysis_scope` false) rather than counted as reaching it.

The command fails if, after the release, any SQL test or data-quality check fails, a revised figure has not reached the view, a revised figure for a measure the analysis table carries is missing from it or has the old value, a second load changes any table, or a table's rows differ from its processed file.

Before the release, two checks are expected to fail and are reported rather than treated as errors: the build notices that a half-year listed in `config/sources.csv` is missing, and name pairs that only become exact matches once the new release adds a firm are offered for review.

## Result of the replay (12 December 2026, rerun 13 December)

Holding back 2026 H1 (FCA firm-level and aggregate releases and the Ombudsman release) and then adding it:

- The new half-year reached every table: for example 7,747 to 8,133 firm, product and period rows, 95 to 100 market rows and 4,414 to 4,666 Ombudsman business rows.
- The 2026 H1 aggregate release restated **51 market figures across five earlier half-years** (2023 H2 to 2025 H2, mostly 2025 H1 and 2025 H2). All 51 new values reached the warehouse view, replacing the old ones. The analysis table carries 44 of them, and all 44 reached it; the other 7 are for complaints closed between 3 days and 8 weeks, a measure the analysis table does not hold. (Corrected on 13 December 2026: the first version of this check counted those 7 as reaching the analysis table, and this guide said all 51 did. The replay was rerun with the corrected check and gave the counts above.)
- Loading the same data again left all 12 tables with the same rows and checksums, and every table's rows matched its processed file: no duplicates.
- After the release, all SQL data tests and data-quality checks passed. Before it, the two expected checks failed: 2026 H1 was missing, and two close name pairs (Salad Finance Limited with Salary Finance Limited, Arch Insurance (UK) Limited with AXA Insurance UK Plc) were waiting for review.
- The refreshed replay warehouse matched the main warehouse table for table (rows and checksums).

Step 9 (Power BI) is not covered by the replay.
