# Audit Log
Current stage: 1
Current category / sweep: quality of life #1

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

## Findings by sweep
### S1 design #1
- Overview and Theme detail stacked the theme chart above the trend; the spec wireframe puts them side by side. Now two columns.
- Stat tiles were split 3 + 2 with an empty slot; now one row of five, as in the wireframe.
- Streamlit's default top padding pushed charts below the fold; reduced to 2.5rem.
- Hard-coded colours in Release impact and Repeat devices, and Plotly Express figures without the shared font; all use `charts.BAR`/`charts.MARK` and `charts.layout` now.

## Plan and milestones

## Close the Gaps

## Held for approval

## Blocked (with reason)
- Linter: `uvx ruff` was denied by the auto-mode permission classifier. Lint stays at compileall plus tests.
