# Audit Log
Current stage: 1
Current category / sweep: function #1

Verification for every batch: `python -m compileall -q ticket_analysis scripts`, `pytest ticket_analysis/tests`,
`python -m ticket_analysis check`. No linter is installed in `.venv`; running ruff through `uvx` was refused by
the session's permission classifier, so lint is limited to compileall plus the tests (see Blocked).

## Stage checklist
- [ ] Stage 1 Design and usability
- [ ] Stage 2 Code, bug and security audit
- [ ] Stage 3 Polish sweeps
- [ ] Stage 4 Midpoint review
- [ ] Stage 5 Re-audit
- [ ] Stage 6 Close the Gaps
- [ ] Stage 7 Final mural

## Sweep history
| Stage | Category | Sweep # | Issues found | Fixed | Blocked | Clean? |
|---|---|---|---|---|---|---|
| 1 | design | 1 | 4 | 4 | 0 | no |
| 1 | quality of life | 1 | 5 | 5 | 0 | no |

## Findings by sweep
### S1 design #1
- Overview and Theme detail stacked the theme chart above the trend; the spec wireframe puts them side by side. Now two columns.
- Stat tiles were split 3 + 2 with an empty slot; now one row of five, as in the wireframe.
- Streamlit's default top padding pushed charts below the fold; reduced to 2.5rem.
- Hard-coded colours in Release impact and Repeat devices, and Plotly Express figures without the shared font; all use `charts.BAR`/`charts.MARK` and `charts.layout` now.

### S1 quality of life #1
- Sidebar gave no sign of how many tickets the filters left; it now says "N of M loaded tickets match".
- No way to clear every filter at once; added **Reset filters** (restores the default 180-day window too).
- Explorer CSV was always `tickets.csv`; now `tickets_<rules>_<timestamp>.csv`, with `_UNSCRUBBED` in the name when scrubbing is off.
- Release impact custom date had no bounds and could default before the data; bounded to the loaded dates.
- Found while testing the filters: Overview and Release impact crashed ("Cannot compare NaT with datetime.date") when the filters left no Mac tickets (for example Platform = mobile). Both now show a message. Regression tests: `test_screen_renders_with_mobile_only_filter` (all 8 screens) and `test_reset_filters_clears_selection`.

## Plan and milestones

## Close the Gaps

## Held for approval

## Blocked (with reason)
- Linter: `uvx ruff` was denied by the auto-mode permission classifier. Lint stays at compileall plus tests.
