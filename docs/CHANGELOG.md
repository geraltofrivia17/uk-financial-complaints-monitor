# Changelog

## Unreleased

- Power BI: straight lines instead of smoothed curves on the trend charts (a smoothed curve draws values between half-years that do not exist); darker and larger secondary text (subtitles, axis labels, legends, data labels, card labels, source lines) so the README screenshots are readable at GitHub's width; smaller legend and axis text on the two scatter charts so every label fits. The three README screenshots are re-rendered from a PDF export. Report re-published to the Power BI Service on 13 December 2026.
- Refresh guide: how to update the screenshots, and that the Power BI Service copy has to be published again after a refresh.
- Replay check corrected: a restated figure for a measure the analysis table does not carry (closed between 3 days and 8 weeks) was counted as reaching that table. It is now reported as outside the table's scope, and the check compares only the figures the table carries. The 12 December result said all 51 restated figures reached the analysis table; 44 did, and the other 7 are for that measure.
- Release replay (`python -m complaints_monitor replay`): builds and loads a separate database without the latest half-year, then with it, then loads again; reports the restated market figures and checks that they reach the reporting view and the analysis tables and that a reload adds no rows. Results in `outputs/replay/`.
- Refresh and handover guide (`docs/refresh_guide.md`).
- The release-completeness check and the trend charts' source line take the half-years from `config/sources.csv` instead of a fixed 2016 H2 to 2026 H1; the SQL test name no longer names the last half-year.
- Firm names: when a firm's latest name was published in capitals, the most recent mixed-case spelling of the same name is shown instead (for example "National Westminster Bank Plc"). Renames are not undone.
- Consumer credit: spreadsheet error values (`#DIV/0!` in the upheld column, five cells across 2017 H1, 2017 H2 and 2019 H1) are now logged in `issues.csv`; they were already treated as missing.
- Power BI: the funnel scatter uses a logarithmic x-axis and grey for firms within limits; smaller bubbles on the Ombudsman scatter; firm table font reduced so every column fits.
- README: CI badge, tools line, two more Power BI screenshots, clearer counts of name variants and renamed firms.
- CI: the ODBC driver step no longer stops when the runner already has Microsoft's signing key.

## 0.1.0 (22 November 2026)

- FCA firm-level (2016 H2 to 2026 H1), FCA aggregate and Financial Ombudsman data parsed into tidy tables, with data-quality checks and a log of values set aside.
- SQL Server warehouse, reporting views and SQL data tests.
- Analysis: market trends, overdispersion-adjusted funnel plots, firm against Ombudsman outcomes.
- Power BI project (TMDL semantic model).
