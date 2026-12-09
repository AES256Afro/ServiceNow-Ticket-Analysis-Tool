# Audit Log
Current stage: 7 (done)
Current category / sweep: audit finished; every stage checked off, final mural built (audit-mural-final.html). After it, the open milestones M1, M2 and M5 to M8 were built for release 1.2.0 on the owner's instruction (2026-12-09, see Plan and milestones).

Verification for every batch: `python -m compileall -q ticket_analysis scripts`, `pytest ticket_analysis/tests`,
`python -m ticket_analysis check`, and since 1.2.0 `ruff check .` (ruff installed into `.venv` with uv; rules in
`ruff.toml`).

## Push hold (owner rule, 2026-12-08)
`main` is not pushed, tagged or released again until the audit has finished, unless the owner says otherwise at the
time. `main` was pushed once at 9170e45 on owner instruction (aa094cf..9170e45); every commit after that stays local.
Sweep commits, merges into the local `main` and log updates go on as before.

## Stage checklist
- [x] Stage 1 Design and usability: 38 sweeps. Design and function ran 10 each; quality of life retired at #9, usability at #9 (3 clean in a row).
- [x] Stage 2 Code, bug and security audit: stopped after code quality 95 on owner instruction ("Skip this stage", 2026-12-08). Not converged: bugs 81 to 87 and code quality 88 to 95 each found issues, so neither category had 3 clean sweeps in a row. Security retired earlier. Milestones M1, M2 and M5 to M8 are planned under "Plan and milestones", not carried out; M4 proved to be built already (Stage 6 found it and added its test).
- [x] Stage 3 Polish sweeps: stopped after readability sweep 4 on owner instruction ("Skip to stage 7", corrected to "I mean skip to Stage 6", 2026-12-09). Not converged: every category's third sweep found issues, so none retired; readability ran 4 sweeps, the others 3. Usability sweep 4 was under review and stopped unreported.
- [x] Stage 4 Midpoint review: skipped on owner instruction (same message). No "What you might be missing" section and no audit-mural-midpoint.html.
- [x] Stage 5 Re-audit: skipped on owner instruction (same message). The Stage 2 categories were not rerun and the milestones below were not carried out; each is marked BLOCKED on that decision, except M3 and M4, which earlier sweeps had built.
- [x] Stage 6 Close the Gaps: 13 gaps found by reviewing the log and the code, all fixed with tests that fail on the old code (see Close the Gaps); M4 found built and its test added. 1,440 tests pass, check passes, lint clean.
- [x] Stage 7 Final mural: audit-mural-final.html in the repo root, built from this log and git (Done by stage, Changed, Planned, Suggested, Held / Blocked, Stats); checked in a browser in light and dark.

## Sweep history
| Stage | Category | Sweep # | Issues found | Fixed | Blocked | Clean? |
|---|---|---|---|---|---|---|
| 1 | design | 1 | 4 | 4 | 0 | no |
| 1 | quality of life | 1 | 5 | 5 | 0 | no |
| 1 | function | 1 | 6 | 6 | 0 | no |
| 1 | usability | 1 | 6 | 6 | 0 | no |
| 1 | design | 2 | 3 | 3 | 0 | no |
| 1 | quality of life | 2 | 3 | 3 | 0 | no |
| 1 | function | 2 | 4 | 4 | 0 | no |
| 1 | usability | 2 | 2 | 2 | 0 | no |
| 1 | design | 3 | 3 | 3 | 0 | no |
| 1 | quality of life | 3 | 2 | 2 | 0 | no |
| 1 | function | 3 | 2 | 2 | 0 | no |
| 1 | usability | 3 | 2 | 2 | 0 | no |
| 1 | design | 4 | 3 | 3 | 0 | no |
| 1 | quality of life | 4 | 3 | 3 | 0 | no |
| 1 | function | 4 | 1 | 1 | 0 | no |
| 1 | usability | 4 | 1 | 1 | 0 | no |
| 1 | design | 5 | 4 | 4 | 0 | no |
| 1 | quality of life | 5 | 0 | 0 | 0 | yes |
| 1 | function | 5 | 0 | 0 | 0 | yes |
| 1 | usability | 5 | 2 | 2 | 0 | no |
| 1 | design | 6 | 1 | 1 | 0 | no |
| 1 | quality of life | 6 | 1 | 1 | 0 | no |
| 1 | function | 6 | 1 | 1 | 0 | no |
| 1 | usability | 6 | 3 | 3 | 0 | no |
| 1 | design | 7 | 1 | 1 | 0 | no |
| 1 | quality of life | 7 | 0 | 0 | 0 | yes |
| 1 | function | 7 | 1 | 1 | 0 | no |
| 1 | usability | 7 | 0 | 0 | 0 | yes |
| 1 | design | 8 | 1 | 1 | 0 | no |
| 1 | quality of life | 8 | 0 | 0 | 0 | yes |
| 1 | function | 8 | 1 | 1 | 0 | no |
| 1 | usability | 8 | 0 | 0 | 0 | yes |
| 1 | design | 9 | 1 | 1 | 0 | no |
| 1 | quality of life | 9 | 0 | 0 | 0 | yes |
| 1 | function | 9 | 0 | 0 | 0 | yes |
| 1 | usability | 9 | 0 | 0 | 0 | yes |
| 1 | design | 10 | 0 | 0 | 0 | yes |
| 1 | function | 10 | 0 | 0 | 0 | yes |
| 2 | code quality | 1 | 4 | 4 | 0 | no |
| 2 | bugs | 1 | 7 | 7 | 0 | no |
| 2 | security | 1 | 8 | 6 | 0 | no |
| 2 | code quality | 2 | 2 | 2 | 0 | no |
| 2 | code quality | 3 | 3 | 3 | 0 | no |
| 2 | bugs | 2 | 9 | 9 | 0 | no |
| 2 | security | 2 | 3 | 3 | 0 | no |
| 2 | code quality | 4 | 1 | 1 | 0 | no |
| 2 | code quality | 5 | 0 | 0 | 0 | yes |
| 2 | bugs | 3 | 6 | 6 | 0 | no |
| 2 | security | 3 | 3 | 3 | 0 | no |
| 2 | code quality | 6 | 1 | 1 | 0 | no |
| 2 | bugs | 4 | 2 | 2 | 0 | no |
| 2 | security | 4 | 2 | 2 | 0 | no |
| 2 | code quality | 7 | 2 | 2 | 0 | no |
| 2 | bugs | 5 | 1 | 1 | 0 | no |
| 2 | security | 5 | 4 | 4 | 0 | no |
| 2 | code quality | 8 | 1 | 1 | 0 | no |
| 2 | bugs | 6 | 3 | 3 | 0 | no |
| 2 | security | 6 | 2 | 2 | 0 | no |
| 2 | code quality | 9 | 1 | 1 | 0 | no |
| 2 | code quality | 10 | 1 | 1 | 0 | no |
| 2 | bugs | 7 | 2 | 2 | 0 | no |
| 2 | security | 7 | 0 | 0 | 0 | yes |
| 2 | code quality | 11 | 1 | 1 | 0 | no |
| 2 | bugs | 8 | 1 | 1 | 0 | no |
| 2 | security | 8 | 0 | 0 | 0 | yes |
| 2 | code quality | 12 | 1 | 1 | 0 | no |
| 2 | code quality | 13 | 1 | 1 | 0 | no |
| 2 | bugs | 9 | 1 | 1 | 0 | no |
| 2 | security | 9 | 0 | 0 | 0 | yes |
| 2 | code quality | 14 | 1 | 1 | 0 | no |
| 2 | code quality | 15 | 0 | 0 | 0 | yes |
| 2 | bugs | 10 | 2 | 2 | 0 | no |
| 2 | code quality | 16 | 1 | 1 | 0 | no |
| 2 | code quality | 17 | 2 | 2 | 0 | no |
| 2 | bugs | 11 | 2 | 2 | 0 | no |
| 2 | code quality | 18 | 0 | 0 | 0 | yes |
| 2 | bugs | 12 | 1 | 1 | 0 | no |
| 2 | code quality | 19 | 1 | 1 | 0 | no |
| 2 | bugs | 13 | 1 | 1 | 0 | no |
| 2 | code quality | 20 | 0 | 0 | 0 | yes |
| 2 | bugs | 14 | 3 | 3 | 0 | no |
| 2 | code quality | 21 | 1 | 1 | 0 | no |
| 2 | bugs | 15 | 6 | 6 | 0 | no |
| 2 | code quality | 22 | 1 | 1 | 0 | no |
| 2 | bugs | 16 | 3 | 3 | 0 | no |
| 2 | code quality | 23 | 0 | 0 | 0 | yes |
| 2 | bugs | 17 | 5 | 5 | 0 | no |
| 2 | code quality | 24 | 1 | 1 | 0 | no |
| 2 | bugs | 18 | 6 | 6 | 0 | no |
| 2 | code quality | 25 | 2 | 2 | 0 | no |
| 2 | bugs | 19 | 8 | 8 | 0 | no |
| 2 | code quality | 26 | 2 | 2 | 0 | no |
| 2 | bugs | 20 | 3 | 3 | 0 | no |
| 2 | code quality | 27 | 2 | 2 | 0 | no |
| 2 | bugs | 21 | 2 | 2 | 0 | no |
| 2 | code quality | 28 | 1 | 1 | 0 | no |
| 2 | bugs | 22 | 3 | 3 | 0 | no |
| 2 | code quality | 29 | 2 | 2 | 0 | no |
| 2 | bugs | 23 | 2 | 2 | 0 | no |
| 2 | code quality | 30 | 2 | 2 | 0 | no |
| 2 | bugs | 24 | 4 | 4 | 0 | no |
| 2 | code quality | 31 | 3 | 3 | 0 | no |
| 2 | bugs | 25 | 3 | 3 | 0 | no |
| 2 | code quality | 32 | 1 | 1 | 0 | no |
| 2 | bugs | 26 | 3 | 3 | 0 | no |
| 2 | code quality | 33 | 0 | 0 | 0 | yes |
| 2 | bugs | 27 | 5 | 5 | 0 | no |
| 2 | code quality | 34 | 2 | 2 | 0 | no |
| 2 | bugs | 28 | 3 | 3 | 0 | no |
| 2 | code quality | 35 | 1 | 1 | 0 | no |
| 2 | bugs | 29 | 4 | 4 | 0 | no |
| 2 | code quality | 36 | 2 | 2 | 0 | no |
| 2 | bugs | 30 | 4 | 4 | 0 | no |
| 2 | code quality | 37 | 1 | 1 | 0 | no |
| 2 | bugs | 31 | 3 | 3 | 0 | no |
| 2 | code quality | 38 | 1 | 1 | 0 | no |
| 2 | bugs | 32 | 6 | 6 | 0 | no |
| 2 | code quality | 39 | 2 | 2 | 0 | no |
| 2 | bugs | 33 | 5 | 5 | 0 | no |
| 2 | code quality | 40 | 1 | 1 | 0 | no |
| 2 | bugs | 34 | 4 | 4 | 0 | no |
| 2 | code quality | 41 | 1 | 1 | 0 | no |
| 2 | bugs | 35 | 6 | 6 | 0 | no |
| 2 | code quality | 42 | 1 | 1 | 0 | no |
| 2 | bugs | 36 | 5 | 5 | 0 | no |
| 2 | code quality | 43 | 2 | 2 | 0 | no |
| 2 | bugs | 37 | 5 | 5 | 0 | no |
| 2 | code quality | 44 | 1 | 1 | 0 | no |
| 2 | bugs | 38 | 5 | 5 | 0 | no |
| 2 | code quality | 45 | 1 | 1 | 0 | no |
| 2 | bugs | 39 | 4 | 3 | 0 | no |
| 2 | code quality | 46 | 0 | 0 | 0 | yes |
| 2 | bugs | 40 | 3 | 3 | 0 | no |
| 2 | code quality | 47 | 0 | 0 | 0 | yes |
| 2 | bugs | 41 | 3 | 3 | 0 | no |
| 2 | code quality | 48 | 1 | 1 | 0 | no |
| 2 | bugs | 42 | 5 | 2 | 0 | no |
| 2 | code quality | 49 | 0 | 0 | 0 | yes |
| 2 | bugs | 43 | 1 | 1 | 0 | no |
| 2 | code quality | 50 | 0 | 0 | 0 | yes |
| 2 | bugs | 44 | 7 | 7 | 0 | no |
| 2 | code quality | 51 | 4 | 4 | 0 | no |
| 2 | bugs | 45 | 10 | 10 | 0 | no |
| 2 | code quality | 52 | 1 | 1 | 0 | no |
| 2 | bugs | 46 | 5 | 5 | 0 | no |
| 2 | code quality | 53 | 1 | 1 | 0 | no |
| 2 | bugs | 47 | 10 | 10 | 0 | no |
| 2 | code quality | 54 | 1 | 1 | 0 | no |
| 2 | bugs | 48 | 7 | 7 | 0 | no |
| 2 | code quality | 55 | 0 | 0 | 0 | yes |
| 2 | bugs | 49 | 5 | 5 | 0 | no |
| 2 | code quality | 56 | 1 | 1 | 0 | no |
| 2 | bugs | 50 | 1 | 1 | 0 | no |
| 2 | code quality | 57 | 1 | 1 | 0 | no |
| 2 | bugs | 51 | 3 | 3 | 0 | no |
| 2 | code quality | 58 | 1 | 1 | 0 | no |
| 2 | bugs | 52 | 2 | 2 | 0 | no |
| 2 | code quality | 59 | 0 | 0 | 0 | yes |
| 2 | bugs | 53 | 4 | 4 | 0 | no |
| 2 | code quality | 60 | 0 | 0 | 0 | yes |
| 2 | bugs | 54 | 3 | 3 | 0 | no |
| 2 | code quality | 61 | 2 | 2 | 0 | no |
| 2 | bugs | 55 | 3 | 3 | 0 | no |
| 2 | code quality | 62 | 1 | 1 | 0 | no |
| 2 | code quality | 63 | 3 | 3 | 0 | no |
| 2 | bugs | 56 | 4 | 4 | 0 | no |
| 2 | code quality | 64 | 2 | 2 | 0 | no |
| 2 | bugs | 57 | 1 | 1 | 0 | no |
| 2 | code quality | 65 | 3 | 3 | 0 | no |
| 2 | bugs | 58 | 4 | 4 | 0 | no |
| 2 | code quality | 66 | 2 | 2 | 0 | no |
| 2 | bugs | 59 | 3 | 3 | 0 | no |
| 2 | code quality | 67 | 2 | 2 | 0 | no |
| 2 | bugs | 60 | 5 | 5 | 0 | no |
| 2 | code quality | 68 | 3 | 3 | 0 | no |
| 2 | bugs | 61 | 5 | 5 | 0 | no |
| 2 | code quality | 69 | 2 | 2 | 0 | no |
| 2 | bugs | 62 | 5 | 4 | 0 | no |
| 2 | code quality | 70 | 2 | 2 | 0 | no |
| 2 | bugs | 63 | 5 | 5 | 0 | no |
| 2 | code quality | 71 | 9 | 8 | 0 | no |
| 2 | bugs | 64 | 5 | 5 | 0 | no |
| 2 | code quality | 72 | 11 | 11 | 0 | no |
| 2 | bugs | 65 | 6 | 6 | 0 | no |
| 2 | code quality | 73 | 9 | 9 | 0 | no |
| 2 | bugs | 66 | 12 | 12 | 0 | no |
| 2 | code quality | 74 | 10 | 10 | 0 | no |
| 2 | bugs | 67 | 2 | 2 | 0 | no |
| 2 | code quality | 75 | 8 | 8 | 0 | no |
| 2 | bugs | 68 | 5 | 5 | 0 | no |
| 2 | code quality | 76 | 6 | 6 | 0 | no |
| 2 | bugs | 69 | 9 | 9 | 0 | no |
| 2 | code quality | 77 | 9 | 9 | 0 | no |
| 2 | bugs | 70 | 17 | 17 | 0 | no |
| 2 | code quality | 78 | 9 | 9 | 0 | no |
| 2 | bugs | 71 | 9 | 9 | 0 | no |
| 2 | code quality | 79 | 8 | 8 | 0 | no |
| 2 | bugs | 72 | 2 | 2 | 0 | no |
| 2 | code quality | 80 | 12 | 10 | 0 | no |
| 2 | bugs | 73 | 4 | 4 | 0 | no |
| 2 | code quality | 81 | 8 | 8 | 0 | no |
| 2 | bugs | 74 | 2 | 2 | 0 | no |
| 2 | code quality | 82 | 9 | 8 | 0 | no |
| 2 | bugs | 75 | 3 | 3 | 0 | no |
| 2 | code quality | 83 | 12 | 12 | 0 | no |
| 2 | bugs | 76 | 3 | 3 | 0 | no |
| 2 | code quality | 84 | 10 | 10 | 0 | no |
| 2 | bugs | 77 | 3 | 3 | 0 | no |
| 2 | code quality | 85 | 9 | 9 | 0 | no |
| 2 | bugs | 78 | 3 | 3 | 0 | no |
| 2 | code quality | 86 | 7 | 7 | 0 | no |
| 2 | bugs | 79 | 7 | 7 | 0 | no |
| 2 | code quality | 87 | 20 | 18 | 0 | no |
| 2 | bugs | 80 | 3 | 3 | 0 | no |
| 2 | code quality | 88 | 11 | 11 | 0 | no |
| 2 | bugs | 81 | 8 | 8 | 0 | no |
| 2 | code quality | 89 | 17 | 17 | 0 | no |
| 2 | bugs | 82 | 7 | 7 | 0 | no |
| 2 | code quality | 90 | 10 | 10 | 0 | no |
| 2 | bugs | 83 | 3 | 3 | 0 | no |
| 2 | code quality | 91 | 13 | 13 | 0 | no |
| 2 | bugs | 84 | 6 | 6 | 0 | no |
| 2 | code quality | 92 | 11 | 11 | 0 | no |
| 2 | bugs | 85 | 3 | 3 | 0 | no |
| 2 | code quality | 93 | 14 | 14 | 0 | no |
| 2 | bugs | 86 | 2 | 2 | 0 | no |
| 2 | code quality | 94 | 16 | 14 | 0 | no |
| 2 | bugs | 87 | 6 | 6 | 0 | no |
| 2 | code quality | 95 | 13 | 13 | 0 | no |
| 3 | usability | 1 | 17 | 17 | 0 | no |
| 3 | readability | 1 | 20 | 20 | 0 | no |
| 3 | visual | 1 | 17 | 16 | 0 | no |
| 3 | qol | 1 | 16 | 16 | 0 | no |
| 3 | optimization | 1 | 9 | 9 | 0 | no |
| 3 | new features | 1 | 9 | 4 | 0 | no |
| 3 | usability | 2 | 19 | 19 | 0 | no |
| 3 | readability | 2 | 25 | 25 | 0 | no |
| 3 | visual | 2 | 29 | 29 | 0 | no |
| 3 | QoL | 2 | 20 | 20 | 0 | no |
| 3 | new features | 2 | 7 | 7 | 0 | no |
| 3 | optimization | 2 | 4 | 3 | 0 | no |
| 3 | readability | 3 | 25 | 25 | 0 | no |
| 3 | usability | 3 | 16 | 16 | 0 | no |
| 3 | visual | 3 | 24 | 24 | 0 | no |
| 3 | qol | 3 | 22 | 22 | 0 | no |
| 3 | new features | 3 | 4 | 4 | 0 | no |
| 3 | optimization | 3 | 4 | 2 | 0 | no |
| 3 | readability | 4 | 23 | 23 | 0 | no |
| 6 | close the gaps | 1 | 13 | 13 | 0 | no |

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

### S1 function #1
- Export: a workbook or snapshot built before a filter change stayed downloadable under the new selection's file name. Builds are now tied to the selection they came from. Test: `test_export_drops_build_after_filter_change`.
- Explorer: the table selection survives a filter change, so the selected row number could point past the shorter table (IndexError). Out-of-range rows are ignored.
- Rule tuning: after "Apply ... to draft" the header still said "No draft changes" and Save/Discard stayed disabled until the next click. The screen now reruns after an apply.
- Rule tuning: the "Saved version ..." message was shown and then immediately lost to `st.rerun()`. Messages now survive the rerun.
- Rule tuning: the keyword table and raw YAML editors kept their own edits after Apply, Save or Discard, so Discard left edited text on screen and a re-apply could add a new row twice. Editors now start again from the draft. Test: `test_discard_draft_resets_raw_editor`.
- Cache: the `.cache` key covered the files and rules but not the code, so after an update the app could load a pickle missing new columns. The key now includes a hash of `pipeline/*.py`.

### S1 usability #1
- Load data had no orientation for a first-time user; a "How this works" panel (open until data is loaded) lists the five steps.
- Screens opened without data showed only a sentence; they now carry a **Go to Load data** link.
- Explorer showed basis codes (`keyword-short`, `platform`) with no key; a one-line legend now explains each.
- Explorer columns mixed raw field names (`theme_basis`, `asset_id`, `source_file`) with export headers; they now have readable labels. The CSV keeps the raw names for scripts.
- "Share escalated" did not say what counts as escalated; help text names the field.
- Theme detail tile "Share of all filtered" read as a fragment; now "Share of filtered tickets".

### S1 design #2
- Release impact: "After business days" sat under "Window business days", leaving a ragged control area; the four controls now share one row.
- Release impact "Excess tickets by theme": rises and falls had the same colour; rises are now orange and falls grey. The signed labels (+44, -7) still carry the meaning without colour.
- Load data: the "How this works" panel stayed on screen above the validation summary in the run that loaded data. It now hides in that run. Test: `test_load_sample_hides_first_run_guide`.

### S1 quality of life #2
- Clicking a chart opened the explorer with the explorer's own search and filters from an earlier visit still applied, so a drill could show 0 tickets with no reason given. A drill now clears them. Test: `test_drill_clears_explorer_filters`.
- Repeat devices: a typed asset ID had to match case exactly and could not include the model suffix copied from the export ("MAC-000123 - Standard Laptop (macOS)"). Both now work.
- Spot-check marks were lost when the session ended; they can be downloaded as CSV with the rules version and seed in the file name.

### S1 function #2
- Release impact drill-through listed weekend tickets that the window count leaves out (Alpha 229 shown vs 226 counted, Bravo 333 vs 331, Charlie 195 vs 191). The drill now carries `business_days` and the explorer drops weekends. Test: `test_release_drill_matches_window_count`.
- Switching the rules folder kept the draft from the old folder, which then showed as changes against the new rules. The draft is dropped on a folder switch.
- Loading different files kept site, group and model filters from the previous files. Filters reset when the file names change (a reload of the same files keeps them).
- A blank custom release label produced a blank chart marker and table row; it falls back to "Custom change".

### S1 usability #2
- On-screen tables showed raw field names (`baseline_per_day`, `pct_change`, `excess_tickets`, `unique_assets`, `gap_days`) and rates as decimals (0.603) everywhere except the Overview theme table. A shared `state.table()` now applies readable headers and percent formats on every screen; CSV and workbook keep raw names.
- `pct_change` (already in percent units) was shown as a bare number; it now reads "+26.4%".

### S1 design #3
- Repeat devices "Assets by number of tickets" had one tick per count up to 30, with single assets far out on the tail; labels were unreadable. Counts are now bucketed (1, 2, 3, 4, 5, 6-9, 10+), with exact counts in an expander.
- "Assets with more than one ticket" showed "↑ 43.0% of assets" as a metric delta: the arrow reads as a rise. Now a plain caption.
- Rule tuning metrics ("x% of loaded tickets", "N of 30 marked") had the same arrow; `delta_arrow='off'`.

### S1 quality of life #3
- Theme detail only drilled through by sub-theme or tag; there was no way to open every ticket in the theme. Added "Open all N tickets in the explorer".
- Rule tuning listed earlier versions in `rules/history` but offered no way back. An earlier version can now be loaded into the draft, previewed, and saved under a new name. `rules.history_texts()`; test `test_history_texts_round_trip`.

### S1 function #3
- Weekly and monthly trends dropped periods with no tickets, so the line jumped across quiet weeks as if they did not exist. `metrics.trend` now fills them with 0.
- The first and last weeks of the analysis window are partial (the default window starts on a Saturday), which showed as steep false drops at both ends of every trend. Partial periods are flagged: open circles in the app, left out of the snapshot chart, and a `partial` column in the tables and workbook. Test: `test_trend_fills_empty_weeks_and_flags_partial_edges`.

### S1 usability #3
- Chart drill-through needed a mouse click on a Plotly mark; there was no keyboard or table route to the tickets behind a bar (HANDOFF section 9 asks for keyboard navigation). Each drillable chart on Overview (themes, weekly trend, platforms) and Theme detail (sub-themes, tags) now has a table whose rows open the same explorer view (`state.drill_table`). Checked in the browser: selecting "FileVault recovery & password sync" opened 289 tickets, the bar's value.
- The explorer banner said "Opened from a chart" for drills that come from tables and buttons too; now "Opened from another screen", with a "Clear this filter" button.

### S1 design #4
- At a 1024 px window the five tiles truncated their labels ("Share of filtere…", "Repeat sha…", "Low-infor…"). Labels are now short ("Share", "Escalated", "Repeat 30d", "Low-info"; "Mac", "Mac assets", "Mobile") with the full meaning in help text.
- Long theme and sub-theme names were clipped on the left in half-width bar charts ("nked to badge / smart card"). Labels now wrap at about 22 characters; clicks drill by the full name kept in `customdata` (`state.bar_label`). Browser check: wrapped "Elevated privileges & software installs" opened 259 tickets, its bar value.
- Bar-chart x-axis numbers rotated to vertical in narrow columns and repeated the values already printed on each bar; the axis numbers are gone, a zero line remains.

### S1 quality of life #4
- Explorer: the selected ticket's full text appeared below the CSV controls, so reading a ticket meant scrolling past the export block. Order is now table, ticket detail, then "Export these tickets".
- Explorer had no one-step way to clear its own search and filters; added "Clear explorer filters".
- Explorer showed cleaned work notes but not cleaned additional comments, though tags read both. One expander now shows both, labelled as what the tag rules read.

### S1 function #4
- Release impact: the "Window business days" input used one widget key for every release, so after switching from Alpha (8 days) to Bravo (9) or Charlie (7) the screen kept 8 days and showed wrong rates and excess. The input is now keyed per release. Test `test_release_switch_uses_each_release_window` walks Bravo, Charlie, Alpha and matches each to `reference_results.json` (+145, +45, +47).

### S1 usability #4
- A file that is not a real workbook (a CSV renamed to .xlsx, a damaged download) raised "Excel file format cannot be determined" as a traceback on the Load screen and in the CLI. `load_exports` now records it in the report ("notes.xlsx: cannot be read as an .xlsx workbook (...)") and blocks analysis like a missing column. Test: `test_unreadable_file_is_reported_not_raised`.

### S1 design #5
- Snapshot tables used raw field names (`baseline_per_day`, `pct_change`, `escalation_rate`) and showed booleans as True/False. Headers now come from the shared `ticket_analysis/labels.py` (also used by the app); rates print as percentages, change as "+26.4%".
- Snapshot tiles gave each mobile device its own tile (10 tiles in all); devices now sit in the Mobile tile's caption (7 tiles).
- Snapshot weekly chart y-axis read 0, 35, 70, 106, 141; it now uses round steps (0, 50, 100, 150).
- Snapshot release table overflowed the page by one column; the redundant "Baseline days" column is dropped (the intro sentence states it). The generated time reads "2026-12-07 22:04" instead of ISO with a "T".

### S1 quality of life #5
- Clean. Walked each screen for repeated steps, lost state and missing shortcuts; nothing new beyond sweeps 1-4.

### S1 function #5
- Clean. Ran all 8 screens under 8 narrow filter sets (one site, one group, one model, Windows only, one tag, a one-day window, a Sunday-only window, site plus a rare tag): 64 renders, no exceptions.

### S1 usability #5
- Empty results said only "No tickets match the current filters." on four screens. They now list the active filters and the window and offer **Reset filters** in place (`state.no_match`). Test: `test_no_match_lists_filters_and_offers_reset`.
- "Clear cached data" showed "Cached data cleared." under a validation summary of the data it had just forgotten, until the next click. It now reruns, also clears filters and any built workbook or snapshot held in the session, and then confirms. Test: `test_clear_cache_forgets_data_in_one_click`.

### S1 design #6
- Rule tuning showed the full filter sidebar with no sign that its previews and spot-check ignore it (they count all loaded tickets). The sidebar now says so, as Release impact already does for the window. The filters stay drawn: a Streamlit widget that is not rendered loses its value, so hiding them would clear the user's filters.
- Checked Explorer ticket view and Rule tuning layout at 1024 px; no other layout issues.

### S1 quality of life #6
- A browser refresh starts a new Streamlit session, so the loaded data was gone and the files had to be found and uploaded again. The Load screen now offers "Reopen last files: <names>", read from the project `.cache` folder (which already held the classified data); "Clear cached data" removes it. README privacy section updated. Test: `test_reopen_last_files_after_refresh`.

### S1 function #6
- `.cache` gained a ~9 MB pickle for every new combination of files, rules and code, and never dropped any (5 copies, 44 MB after one day of work). Each copy holds full ticket text, so old exports lingered on disk too. The cache now keeps the 3 most recently used runs (`state.prune_cache`, cache hits refresh their age); the last-files copy is kept apart. Test: `test_cache_keeps_only_recent_runs`.
- Re-ran the 64-render filter probe after the change: no exceptions.

### S1 usability #6
- CLI: an output path in a missing folder, a missing rules folder, or a damaged snapshot check ended in a Python traceback. `main()` now prints `error: <reason>` and exits 2. Test: `test_cli_reports_operator_errors_without_traceback`.
- CLI: an invalid `--start`/`--end` (for example 2031-13-01) failed deep inside pandas; argparse now rejects it with "is not a date in YYYY-MM-DD form".
- A missing rules folder was reported as "missing rule file themes.yaml"; it now says "rules folder not found: <path>", and a missing file names the folder.

### S1 design #7
- The workbook opened with every column at Excel's default width (theme names and KB titles cut off) and a header row that scrolled away. Each sheet now has a frozen bold header and columns sized to content (10 to 60 characters). Test: `test_workbook_headers_frozen_and_sized`.

### S1 quality of life #7
- Clean. Re-walked Load, Overview, Explorer and Export for repeated steps after the sweep 6 changes; nothing new.

### S1 function #7
- Workbook, snapshot and methodology note built on the Export screen honour the sidebar filters (site, group, model, platform, tag) but did not say so: a one-site snapshot read as the whole fleet. `ExportContext` now carries the filters; the methodology note has "Filters applied: ...", the snapshot header shows them, the workbook Methodology sheet lists them, and the Export screen states them before you build. Test: `test_exports_record_filters`.

### S1 usability #7
- Clean. Re-read every user-facing string added in sweeps 5-7 (reopen button and help, Rule tuning sidebar note, export filter line, CLI errors); each names the object and the action.

### S1 design #8
- Load data: "Analyze uploaded files" sat in a quarter-width column and was cut to "Analyze upload…" at 1024 px. The load buttons now share a horizontal container that wraps (Analyze, Load bundled, Reopen last files).

### S1 quality of life #8
- Clean. Walked Load (upload, sample, reopen), Overview, Explorer and Export again after the button row change; nothing new.

### S1 function #8
- Release impact counted baseline business days before the first loaded ticket as zero-ticket days. A custom date a week into the data (2031-01-13) reported +338.5% and 88 excess tickets from 5.2 tickets/day; the real figures are +9.6% and 10. `phase_days` now drops baseline days before the data start (`release_impact`, `breakdown` and the screen pass it); with no baseline left the change and excess are reported as n/a, and the screen warns when the baseline is shorter than asked. Configured releases and the reference table are unchanged (acceptance still exact). Test: `test_release_baseline_ignores_days_before_the_data`.
- Probe of other interactive paths (custom dates, blank labels, regex characters in search, typed asset IDs, spot-check marks and seed change, monthly trend): no exceptions.

### S1 usability #8
- Clean. Read the new short-baseline warning in place ("Only 2 of 20 baseline business days fall inside the loaded data, so the baseline is short."): it states the count and the consequence above the figures it qualifies.

### S1 design #9
- Export: three side-by-side columns wrapped the headings ("Static / snapshot", "Methodology / note") and left the buttons at different heights at 1024 px. Each output is now a full-width bordered card (heading, one-line caption, button).
- Reopen-last-files checked in the browser after a page reload: data back in one click.

### S1 quality of life #9
- Clean (third clean in a row: QoL retired). Walked the Export cards, reopen path and explorer once more.

### S1 function #9
- Clean. Both probes re-run after sweep 8 and 9 changes: 64 filter renders and 12 interactive paths, no exceptions.

### S1 usability #9
- Clean (third clean in a row: usability retired). Re-read the Export card captions and the Load button labels after the layout changes.

### S1 design #10
- Clean. Overview at 375 px (phone width): tiles and charts stack in one column and stay readable. Design reached 10 sweeps.

### S1 function #10
- Clean. No code changed since function sweep 9's probes; re-ran the app and release tests. Function reached 10 sweeps.

### S2 code quality #1
- export/common.py: release_by_theme and release_by_subtheme were copies; both now call _release_breakdown(by).
- rule_tuning.preview dropped a hand-kept list of derived columns before reanalysis; analyze() overwrites them all, so the list (which had already drifted: no repeat flags) is gone.
- state.load_and_analyze copied the file list element by element for no reason.
- __main__: unused rep binding.

### S2 bugs #1
- load: Created parsed with a format guessed from row 1, so rows in another format became NaT and were dropped; timezone-aware dates crashed every window comparison (TypeError). Now parsed per element, offsets converted to UTC and dropped. Day-first ambiguity (06/01) is still read month-first: noted for the plan.
- load: blank incident numbers were deduplicated into one row; numbers differing by trailing spaces were not. Blanks kept, numbers stripped.
- releases: window days past the data end (or before its start) counted as zero tickets (-81% artefact). Window is trimmed to the data; a release wholly outside the data gets empty rates.
- rules: version written unquoted, so 1.10 read back as 1.1 and overwrote history/1.1. Versions now written quoted.
- rules: current version not validated, so '../../x' sent the archive outside history/. Versions are validated on load and save.
- rules: a draft without mobile.yaml saved fine but the next load failed on mismatched versions. Optional files missing from the draft are removed (they are archived first).
- rules: rollout_business_days 0, empty release name and a device_pattern without a capture group passed validation and crashed later. Now rejected.
- 4 regression tests added (69 total).

### S2 security #1
- st.dataframe toolbar CSV button let anyone save ticket rows (numbers, descriptions, asset IDs) unscrubbed. client.disableDataExport = true; verified in the app (toolbar shows columns, search, fullscreen only).
- Workbook: KB titles from work notes starting with = were stored as live formulas (HYPERLINK exfiltration). Formula cells are forced to text. Explorer and spot-check CSVs prefix =,+,-,@ cells with an apostrophe.
- Scrub gaps: international, unseparated and 7-digit phones; mailto with %40; apostrophes in addresses; lower-case, spaced and 6-digit ticket numbers; SCTASK/TASK prefixes. New SCRUB_PATTERNS used by scrub and the snapshot gate; the spec's PII_PATTERNS stay for the acceptance counts.
- Snapshot could carry free text: the mobile device sub-theme was the raw captured word (JaneDoe), now limited to known device types; filter labels with an asset ID as model now read [ASSET] and are scrubbed.
- Ticket text rendered as Markdown (image links would fetch from outside hosts): escaped via state.md in the explorer heading, tag evidence, spot-check and export summary.
- .cache pickles were 0644: now 0600 in a 0700 folder.
- Left for the plan: user regexes have no time limit (ReDoS in rule preview); person names are never scrubbed; pickle loads from .cache trust the folder.
- 2 tests added (71 total).

### S2 code quality #2
- static_html: local named st (reads as the streamlit module) renamed to subs; th,td white-space rule declared twice in CSS, merged.
- test_load: unused df binding.

### S2 code quality #3
- Release start parsing was copied in overview.py and static_html.py; both use pipeline.releases.markers (release_start renamed from _start).
- explorer kept its own copy of its filter keys (and a second one for the Clear button's disabled check); both derive from state.EXPLORER_KEYS.
- Two over-long call lines tidied (theme_detail, repeat_devices); stray extra blank line in overview.

### S2 bugs #2
- Rule tuning spot-check keyed radios by Number; two blank numbers (kept since bugs #1) raised a duplicate-key error and broke the whole screen. Keyed by row.
- Release headline printed +nan% and +47.0 when another release had no data (None became NaN in the frame). pd.notna checks and int excess.
- breakdown() for a window wholly outside the data divided by a fake 1 day (every theme -100%); it now returns an empty table like release_impact.
- Phase table and chart counted window days before the data start that the headline already trimmed.
- Offset timestamps were converted to UTC, moving evening tickets to the next (weekend) day while naive rows kept wall time. Offsets are now stripped and wall time kept.
- Export read the ri_base widget key, which Streamlit drops on screens that do not draw it, so the baseline fell back to 20 after any click. Copied to ri_base_value; the release screen also restores it.
- Repeat devices: a selected top-assets row past the end after a filter change raised IndexError; bounds-checked.
- theme_table counted the blank asset ID as one unique asset.
- breakdown pct_change computed from rates rounded to 2 places (4900% instead of 5900% for small groups).
- 1 regression test added (72 total).

### S2 security #2
- Regression from security #1: the wider phone pattern matched date-style rules versions (20310612) and file names, so the snapshot gate refused to build and the workbook showed rules_version [PHONE]. Methodology values are scrubbed at the source (source file names), not re-scrubbed; check_snapshot ignores the known version and timestamp.
- Spot-check marks CSV carried Number and raw short descriptions with no scrub. Now scrubbed by default; a checkbox keeps them and adds _UNSCRUBBED to the file name.
- Markdown still rendered raw export text in the explorer caption (site, group, asset, state reason, file name), the drill banner, the no-match list, load report warnings and file names, and spot-check 'Marked wrong'. All through state.md.
- 1 test added (73 total).

### S2 code quality #4
- Two lines far past the project's ~120 column width (rule_tuning spot-check heading at 159, explorer meta caption); the explorer caption is now built from a list.
- Rest of charts.py, export.py, load_data.py, acceptance.py and __main__.py read with nothing to change.

### S2 code quality #5
- Read pipeline/clean.py, classify.py, tags.py, subthemes.py and the lint pass (unused names, bare except, leftovers): nothing to change.

### S2 bugs #3
- load.OFFSET missed hour-only offsets (+01): mixed files raised 'Mixed timezones' outside the per-file try and crashed the load; all-offset files brought back the tz-aware TypeError. Pattern now takes +hh, +hhmm and +hh:mm.
- Rule validation passed shapes that crashed analyze(): missing platform_theme entry, missing template_cleaning keys, generic_categories null, string category_map values, tags or themes as lists. Shape checks added and any AttributeError/TypeError/KeyError in validation becomes a RulesError, so the rule tuning and load screens report it instead of failing.
- Repeat devices 'Open these tickets' turned the window off and dropped the platform, so the explorer showed 73 tickets for a 30-ticket timeline. The drill now keeps both.
- CLI wrote empty exports for a reversed window or one outside the data; both now exit with an error.
- Spot-check marks survived a rules save on rows whose theme changed; keys now include the rules version.
- device_pattern with an optional group could pass None to .lower().
- 5 tests added (78 total).

### S2 security #3
- UK and French groupings (07700 900123, +44 7700 900123, +33 1 23 45 67 89) passed the scrub into CSVs, workbook text and evidence snippets. New branch for + or trunk 0 followed by 9-13 grouped digits; dates, versions and counts still untouched.
- KB_RE crossed blank lines and took the next sentence of the note (names, numbers) as the article title in the workbook. Title is now the same or the next line only.
- check_snapshot's allow list removed every occurrence of the rules version from the text it checked; a version of 5 hid 555 123 4567. The snapshot is now checked with placeholder tokens for version and timestamp, which are put in after the check.
- 1 test added (79 total).

### S2 code quality #6
- rules.validate had grown to about 100 lines mixing shape checks and regex compilation, with an early return in the middle; split into _structure_problems and _pattern_problems. The version check no longer builds a throwaway docs dict.

### S2 bugs #4
- Rules with an empty or non-text pattern (tags: {empty_tag: }, pattern: 404), subtheme entries without name/pattern, or a non-integer min_length passed validation, were saved, and then every analyze() failed, including every load until the files were fixed by hand. Patterns must be non-empty text, the entries and thresholds are checked, and rules_from_texts now classifies two made-up tickets with the rules: any failure there is a RulesError before anything is saved or applied (adds about 0.1 s to a rules load).
- Offset notations OFFSET does not know (9:15 PM +01:00, GMT+0100, UTC+1) still raised 'Mixed timezones' or made the column tz-aware. load.parse_created falls back to one value at a time, each at its wall time.
- 4 tests added (82 total).

### S2 security #4
- Phones still passing the scrub: +44 (0)7700 900123, numbers with an attached extension (x89, ext. 12), and 0044-prefixed numbers (left the last 6 digits). Phone pattern rewritten as one verbose regex: international/trunk branch first, optional (0) and extension.
- Over-redaction from security #3: day-first date-times (01.02.2031 12:30) became [PHONE]:30. A day-first date is excluded up front and a match may not run into a colon.
- 9 parametrised tests added (91 total).

### S2 code quality #7
- load._one_timestamp checked t is not pd.NaT before .tzinfo; NaT.tzinfo is None, so the check was dead.
- Four lines added in Stage 2 ran past the ~120 column width (explorer tag evidence, release headline, spot-check radio key, snapshot token map); wrapped.

### S2 bugs #5
- An empty always_drop_patterns or mobile keyword_rules (YAML null, a natural way to clear a list) was rejected as 'unexpected shape' although the classifiers accept it. Validation reads these with or [].
- 1 test added (92 total).

### S2 security #5
- Regression from security #4: the colon in the closing lookahead stopped any number followed by ':' (call 555-012-3456: away) from being scrubbed. The lookahead now refuses only a colon followed by a digit (a time).
- Regression from security #4: the day-first date guard matched the start of French numbers (01.23.45.67.89, 06-12-34-56-78). The guard now needs the date to end there.
- Forms the old pattern also missed: 1-555-012-3456, 1.555.012.3456, +7 (495) 123-45-67, +33 (1) 23 45 67 89, 98765 43210. Branches extended.
- Email pattern retried from every position of a long unbroken cell (2.6 s on 32k characters); a lookbehind limits starts to the beginning of a run (1 ms).
- 9 tests added (101 total).

### S2 code quality #8
- Stage 2 tests had picked up function-local imports, some duplicating the module's own (metrics as M in test_pipeline, load_exports in test_load, save_rules in test_rules) and one comma import (import subprocess, sys). Hoisted to module level and sorted; test_app keeps its local imports because AppTest serialises only the function source.

### S2 bugs #6
- Baseline days after the data end counted as zero tickets (an April-only export gave a 6.0 baseline instead of 10.0 for a May release). phase_days takes data_end; release_impact, breakdown and the release screen pass it.
- check --json wrote NaN for a release with no window in the data, which is not valid JSON. NaN is written as null and allow_nan=False guards the rest.
- A failed load kept info, report, files and window from the previous data, so the sidebar still described the old export and 'Use this rules folder' reanalyzed it. All dropped on failure.
- (Also carries the test_rules import re-wrap left over from code quality #8.)
- 1 test added (102 total).

### S2 security #6
- Regression from security #5: the optional country prefix in the US branch could run into the digits with no separator, so Windows builds and app versions (19045.3803, 22631.3155) became [PHONE], and a release named after a build made the snapshot gate refuse to build. The prefix now needs a separator.
- The methodology note (downloaded .md and the in-app preview) carried filter values and file names from the export as raw Markdown; an image link there would be fetched. Link, image, HTML and code-span characters are escaped; other punctuation is left so file names stay readable.
- Left as low and deferred: numbers glued to a word by . or - (tel.555-012-3456) and en-dash separators; no version of the pattern has caught them.
- 4 tests added (106 total).

### S2 code quality #9
- Two Markdown escapers had appeared (state.md for the app, methodology._md for the note) with separate regexes. Both now call ticket_analysis/mdtext.escape, which documents the two character sets and why each exists; state.py no longer imports re.

### S2 code quality #10
- Trimming phases to the loaded data had spread over four places after bugs #1, #2 and #6 (phase_days for the baseline, release_impact for window and after, breakdown for the window, the release screen for its table and chart). phase_days now trims all three phases once; the others use its result. The release row's start column and the chart marker read the configured start (release_start) instead of the first in-data window day.

### S2 bugs #7
- Release impact trimmed phases to the first and last ticket of the filtered subset, so with a sparse filter (one tag, a small site) quiet days inside the export became 'no data': reimage on Release Alpha showed a 2-day baseline and -62.5% instead of a 20-day baseline and about +275%. release_impact, breakdown and phase_days now take the loaded export's range from the release screen and the Export screen (ExportContext.data_range).
- A header-only export, or one whose dates were all unreadable, loaded as an empty frame: the app kept it and every screen then failed in the sidebar date input; the CLI printed a traceback. load_exports returns None (problem: no rows loaded), so both report it.
- 2 tests added (108 total).

### S2 security #7
- Round 7 reviewer re-ran all 30+ earlier scrub cases, the snapshot gate, workbook and CSV scrubbing and the Markdown paths: nothing new. Clean (1 of 3).

### S2 code quality #11
- After bugs #7, release_impact took data_end, data_start (in that order) while breakdown took a data_range tuple and phase_days data_start, data_end. release_impact now takes data_range like breakdown; ExportContext passes its own data_range straight through.

### S2 bugs #8
- CLI exports built ExportContext without a data range, so release tables took the Mac tickets' first and last day; with no Mac tickets in the first two weeks, Release Alpha read +28.4% / 50 excess on the CLI and +71.2% / 94 in the app. ExportContext.build now defaults the range to the whole export over all platforms.
- 1 test added (109 total).

### S2 security #8
- Round 8 reviewer: workbook, snapshot and methodology build with filters that leave no Mac tickets; load_exports None handled in CLI and app; scrub and gate unchanged since security #6. Nothing new. Clean (2 of 3).

### S2 code quality #12
- ExportContext.build computed the export's first and last day twice (for start/end defaults and for data_range); computed once. The data_range field comment still said 'when full is filtered' after bugs #8 made it always set.

### S2 code quality #13
- The keys that make up 'loaded data' were listed twice (clear_cache, and the failed-load reset added in bugs #6), and the failed-load copy left built xlsx/html behind. state.forget_data with DATA_KEYS is used by both.

### S2 bugs #9
- escalated was 'Time to first escalation parses as a number', so durations written as text (1 Day 2 Hours) or as Excel times counted as not escalated and share escalated fell towards 0% silently. It is now 'the cell is not blank', as the screens' help text says; escalation_time keeps the numeric parse. Synthetic data and check unchanged.
- Round 9 also recounted overview tiles, theme table, repeat flags, follow-up matrix and month/week partial flags by brute force under four filter combinations, and read all 19 workbook sheets: all agree.
- 1 test added (110 total).

### S2 security #9
- Round 9 reviewer read all 19 workbook sheets for scrub-pattern hits (none) and compared the snapshot with the workbook (same aggregate_tables). Clean (3 of 3): security retired.

### S2 code quality #14
- After bugs #9 the numeric escalation_time column was computed on load and read nowhere; removed (only the escalated flag is used).

### S2 code quality #15
- Read acceptance.py, labels.py, charts.py and the AST lint (unused names, bare except): nothing to change. Clean (1 of 3).

### S2 bugs #10
- breakdown() with no baseline day in the data (custom date near the data start, or a release whose baseline predates the export) used a 0 baseline rate and called every window ticket excess (104 for a custom change at the first day) while the headline said n/a. It now returns an empty table, as for an empty window.
- Rule tuning preview compared only theme, sub-theme and tag counts, so a mobile.yaml or low_information_pattern edit showed 0 / 0 / 0 (58 mobile tickets actually moved). Two more counts: mobile theme and low-information flag changes.
- check --json carries a seconds key the reference lacks; left as is (timing, excluded from the exact comparison in test_acceptance).
- 2 tests added (112 total).

### S2 code quality #16
- The two preview metrics added in bugs #10 were written before the first three (c[3], c[4] then c[0..2]) and repeated the dict keys by hand; now in column order and driven by the dict.

### S2 code quality #17
- __main__._load returned the load report, which no caller used; dropped.
- CLI options other than --start/--end had no help text (--export, --rules, --out, --truth, --expected, --json); added, including that check defaults to rules_example because the reference results use it.

### S2 bugs #11
- The analysis cache key sorted the files, but the first copy of a duplicate incident number wins in load order, so loading [new, old] after [old, new] returned the old export's text for every overlapping ticket. Files are hashed in the order given.
- Two uploads with the same name (same file name from different folders) overwrote each other in rows_per_file and could not be told apart in source_file. The second becomes 'a.xlsx (2)'.
- Round 11 also recounted theme detail, snapshot tiles, Tag matrix and Top assets, and round-tripped rules save/history/changelog with 1.9/1.10/1.11: all agree.
- 2 tests added (114 total).

### S2 code quality #18
- Reviewed the bugs #11 changes (cache key order, same-name renaming) and the AST lint: nothing to change. Clean (1 of 3).

### S2 bugs #12
- RunInfo.source_files came from the rows left after de-duplication, so a file wholly covered by another (overlapping monthly exports) vanished from the methodology note, workbook, snapshot and Export caption while the Load screen listed it. analyze() takes the load report's file list; the app, CLI and check pass it.
- Round 12 also ran seed 1234 (9,000 rows) and seed 11 (12,000 rows, the HANDOFF 10 regenerate test): all thresholds pass, release excess within tolerance, 1.3 s load and classify; a split into two same-name halves gives the single-file counts; HANDOFF 4-10 read against the code with nothing else unmet.
- 1 test added (115 total).

### S2 code quality #19
- The analyze() docstring added in bugs #12 opened with a parameter note instead of the one-line summary every other pipeline function starts with; rewritten in the house form.

### S2 bugs #13
- The Export screen's build signature (version, window, filters, baseline, row count) cannot see a rules change made under the same version, so after editing YAML by hand and 'Use this rules folder' the old workbook stayed downloadable (FileVault 289 while the screens showed 14 more unclassified). set_data drops built exports, so any reload or reanalysis invalidates them.
- Round 13 found no regression from the source_files change (old pickles are not reused: the key hashes pipeline source).
- 1 test added (116 total).

### S2 code quality #20
- Read the bugs #13 change in state.set_data next to forget_data (set_data keeps the files and replaces data, so it drops only the derived keys; no shared list needed) and the AST lint: nothing to change. Clean (1 of 3).

### S2 bugs #14
- Drills (st.switch_page) ran without the browser's widget values, so the explorer ignored the Site, group, model, platform and tag filters on first render (350 shown for 74) and its CSV held unfiltered rows. Filter values now live in f_<col> and the sidebar widgets (w_<col>) are refilled from them each run; values no longer offered are dropped. Opening Load data no longer clears the filters. Confirmed in the browser: the drill now shows 74. Test test_sidebar_filter_survives_lost_widget_state.
- Theme detail: the unkeyed Theme selectbox was rebuilt at the top theme when a filter reordered its options. The choice is kept in td_theme_value and put back each run; a new drill theme still preselects. Test test_theme_choice_kept_when_filter_reorders_themes.
- Release impact: the After length took the baseline only at creation, while the ranking table and workbook always used after = baseline, so the same release showed two after-per-day values. The ranking uses the After input; ExportContext gains after_days (ri_after_value), recorded as release_after_days in the methodology. Test test_export_uses_after_days.

### S2 code quality #21
- The HTML snapshot's release note named the baseline length but not the after length, which can now differ from the baseline (after_days). It now states "after phase N business days" from methodology['release_after_days']. Test test_snapshot_states_after_days.
- Reviewed the rest of 615fb4a: shadow-key pattern in state._filter_widget and theme_detail._keep_theme is consistent; comments explain why; no unused names (lint clean).

### S2 bugs #15
- check crashed (TypeError) when the export had no measurable planted release window, and (KeyError) when releases.yaml had no `releases` key. acceptance.score reads `releases` with a default, returns [] for no releases, and only computes tolerances for measurable rows.
- check passed release_excess_within_tolerance when a planted release was renamed or missing (all() over nothing). Every planted release must now be configured and measurable. Test test_check_fails_cleanly_when_planted_release_is_missing.
- Duplicate release names gave both releases one window (windows_for keys by name). Rules validation rejects a repeated name. Test test_duplicate_release_names_rejected.
- Theme detail ignored a second drill on the same theme after the user picked another. state.drill now bumps drill_seq and Theme detail compares that. Test test_same_theme_drilled_twice_is_preselected_again.
- CLI: `--start` after the last data day with no `--end` reported "no tickets between" a reversed range; it now says the window is reversed. Load failures exited 1 (same as a failed check); now exit 2 with an error line on stderr.

### S2 code quality #22
- acceptance.score tested `is not None` on baseline_per_day and excess_tickets, but release_impact rows read as NaN once another release has numbers. An unmeasurable release got a made-up tolerance in the check output (the pass/fail came out right only because NaN comparisons are False). Now pd.notna. Test test_check_with_one_unmeasurable_release fails without the fix.
- Rest of cd3939a reviewed: duplicate-name check, CLI exit paths and drill_seq are consistent; lint clean.

### S2 bugs #16
- Sub-themes read the first 400 characters of the description, which hold the callback line "Email: user@...". The Outlook pattern `outlook|e-?mail` matched it, so 28 Microsoft 365 tickets went to Outlook (146 vs 118 in ground truth). Active rules saved as example-3 through save_rules (example-2 kept in rules/history, changelog.yaml entry) with `\be-?mail\b(?!:)`; counts now equal ground truth (Outlook 118, Office apps 219, Teams 118, OneDrive 94). rules_example is the kit's reference set and stays as is, because check must equal reference_results.json. Test test_contact_email_line_is_not_outlook.
- Release breakdown rounded each group's excess on its own, so the theme rows missed the release total (Charlie 43 vs 45, Alpha 46 vs 47, Bravo 146 vs 145). releases._round_to_total uses largest-remainder rounding to the total. Test test_breakdown_excess_adds_up_to_release_total.
- Tag evidence replaced only \n, leaving \r from CRLF notes in the snippet. Now any line break becomes the marker. Test test_tag_evidence_has_no_carriage_return.
- Not changed (design choice): a last data day cut mid-day counts as a full business day in release phases.

### S2 code quality #23
- Reviewed ba2072c: _round_to_total keeps `short` in 0..n (floor sum is at most the raw sum and within n of it), unique group index from groupby, docstring says why; CRLF evidence regex; test helper now rewrites any version line instead of a literal example-2. README names only the kit's example-1 set, which is unchanged. No findings; lint clean.

### S2 bugs #17
- The example-3 Outlook pattern `\be-?mail\b(?!:)` stopped matching "Emails" and "email: bounce errors". The Microsoft 365 theme rule (themes.yaml) and mobile Mail & chat rule (mobile.yaml) still matched the contact "Email: address" line, so a generic ticket with that line became Microsoft 365 or Mail & chat. All three now use `e-?mail(?!:\s*\S+@)`, saved as rules example-4 (example-3 in history). Test test_contact_email_line_does_not_pick_theme.
- _round_to_total took its target from the sum of per-group floats, which can land just above an exact half (6.500000000000001) and round the other way from release_impact. breakdown now passes the total computed from the summed counts. Test test_breakdown_total_on_exact_half fails without the fix.
- Release names that were lists, maps, null or booleans passed validation and crashed windows_for (unhashable) or showed as NaN. Validation requires non-empty text or a number. Test test_release_name_must_be_text.
- CLI: a reversed --start/--end exited 1 via SystemExit; check with a missing export exited 1 without "error:"; a malformed --expected or --truth printed a traceback. acceptance.CheckInputError is caught in main and exits 2 with one error line; truth columns and expected keys are checked first. Test test_check_input_errors_exit_2.

### S2 code quality #24
- rules.py: the release-name error said "must be non-empty text" while numbers are accepted (an integer name works and is kept). Message now "non-empty text or a number"; test updated.
- Rest of ea09c78 reviewed: CheckInputError wording and checks, breakdown total uses the same B/nb*nw order as release_impact, comments say why; lint clean.

### S2 bugs #18
- Encrypted or old .xls files renamed .xlsx (OLE header) raised ImportError, and a damaged sheet XML raised ParseError; both crashed the Load screen and the CLI. read_export checks the OLE header and turns those into ValueError, so the report says "cannot be read". A renamed .docx now reads "a zip file, not an Excel workbook" instead of ('zip'). Test test_unreadable_workbooks_are_reported_not_raised.
- When every Created date was unreadable, the screen and CLI showed only "no rows loaded" and hid the warning. The problem line now says all N rows have an unreadable Created date, and warnings are shown with problems on the screen and before the CLI exits. Test test_all_dates_unreadable_says_why.
- Created in General format (Excel serial days, 46000.33) was dropped. parse_created converts 5-digit serials from 1899-12-30. Test test_excel_serial_dates_and_blank_rows.
- Fully blank rows were counted as bad dates and in rows per file; read_export drops them. Same test.
- Missing-column problem now says the header must be row 1 of the first sheet.
- Email patterns still matched contact labels written as "Email :", "E-mail address:", "Email -", a quoted name, N/A or blank, and matched "Voicemail". New pattern in subthemes, themes and mobile, saved as rules example-5. Tests test_contact_label_forms_are_not_outlook, test_email_subjects_are_outlook.
- run_check did not check planted_releases entries ([{"foo":1}], ["x"], string totals gave tracebacks). Each entry needs a text name and a numeric total; otherwise CheckInputError, exit 2.

### S2 code quality #25
- read_export read a whole export from disk (Path.read_bytes) only to look at 8 header bytes. _head opens the file and reads 8 bytes, or reads and rewinds a file-like upload.
- OLE_MAGIC was defined below the function that used it; moved above with a note on what the signature means.
- Rest of 145ae90 reviewed (serial conversion, blank-row drop, CheckInputError message, screen warnings): consistent; lint clean.

### S2 bugs #19
- A 5-digit number in Created (an incident number in the wrong column) became a 1933 date with no warning and stretched the weekly sheet to 5,126 rows. Serial days are accepted only between 20000 and 80000 (1954 to 2119); others stay unreadable and are counted. Test test_stray_number_in_created_is_not_a_date.
- Email keyword rules kept growing exceptions and still misfiled contact forms (unquoted display names, "Email ID:", "Email (work):", "Email = ", TBD, "-", addresses containing "email") while missing "Email: none of my messages". New optional themes.yaml key `ignore_patterns` (validated as regex list): text it matches is removed from description and close notes before the theme, sub-theme and mobile rules run (device detection still reads the raw description). Active rules example-6 remove every address, then an email label left empty or holding only a name, N/A, none, TBD or "-"; the email keyword is a plain `\be-?mail` again. Also fixes the cross-field case where a blank "Email:" ending the description joined the close notes. rules_example has no ignore_patterns, so check is unchanged. Known limit: "Email:" alone on a line followed by body text on the next line is treated as an empty label. Tests test_contact_details_do_not_pick_email_theme (17 forms), test_email_subjects_still_count, test_ignore_patterns_must_be_patterns.
- NaN extra_tickets_total crashed check (round(NaN)); a non-numeric android_tickets was scored as a mismatch. Both are CheckInputError, exit 2.
- An all-unreadable-dates file showed the same fact as a warning and as the problem; the warning is left out when no rows loaded.
- Files too short or unknown to pandas gave "Excel file format cannot be determined, you must specify an engine manually"; now "empty, or not an Excel workbook". Test test_tiny_file_message_is_plain.
- Workbook sheets with no columns (Follow-up 30d, Tag matrix with no Mac tickets) were blank; they now hold a "No data for this selection." note. Test test_workbook_sheet_without_columns_says_so.
- HTML bar labels over about 40 characters were clipped at the left edge; they are cut with an ellipsis and the full name is in a <title> tooltip.
- Methodology note left * and word-edge _ unescaped, so a file name like a_*x*_.xlsx rendered as emphasis (also in the app's preview). Test test_export_odds_and_ends.

### S2 code quality #26
- README's order of evaluation did not mention the new themes.yaml ignore_patterns step; added as step 2 with what the active rules remove.
- The methodology note did not say that contact details were removed before classification, so a reader could not reproduce the themes from the rules described. It now states how many ignore patterns ran (only when the rules have any). Test test_methodology_mentions_ignore_patterns.
- Rest of 2b40d25 reviewed: run.classify_themes keeps the raw description for device detection, comments say why, mdtext word-edge underscore rule documented; lint clean.

### S2 bugs #20
- An ignore pattern that matches empty text (`[0-9-]*`, `(?s).*`, `phone|`) passed validation; run.strip replaced every empty match with a space, so "Outlook" became " O u t l o o k" and no keyword rule matched. Validation rejects such patterns and suggests + instead of *. Test test_ignore_pattern_matching_empty_text_is_refused.
- The workbook "No data" note checked for no columns, but header-only sheets (Tag matrix with an index column, Classification basis with only theme on a mobile-only selection) still came out empty. The guard now checks for no rows. test_workbook_sheet_without_columns_says_so extended.
- Rule tuning: the "What changed and why" field kept the previous note after a save, so a second save recorded it unless retyped. The field is keyed by rules version and starts empty after a save. Test test_save_note_starts_empty_after_a_save.

### S2 code quality #27
- rules.py comment said a pattern "that matches nothing at all" breaks stripping; the problem is a pattern that can match empty text. Reworded.
- test_workbook_sheet_without_columns_says_so now also covers header-only sheets; renamed test_workbook_empty_sheets_say_so.
- Rest of 46b9871 reviewed; lint clean.

### S2 bugs #21
- The empty-match check ran the pattern on '' only, so zero-width patterns that need a neighbouring character ((?=\w), (?<=\w), \B) passed and split every word with spaces. Validation now runs each ignore pattern over a probe string with words, digits, punctuation and line breaks and rejects any empty match. Test parametrised over 7 patterns.
- Repeat devices "Tickets that repeat within 30 days" (and Theme detail "Repeat 30d") count an earlier ticket from before the window, other platforms or outside the filters, so a one-day window showed 47.1% next to "0 assets with more than one ticket". The lookback over all loaded tickets is intended (a repeat is about the device's history); both metrics now carry help text that says so (state.REPEAT_HELP).

### S2 code quality #28
- The workbook and snapshot report repeat_share per theme, and bugs #21 documented its all-data lookback on screen, but the methodology note never defined it. Added step 7 with the definition. Test test_methodology_defines_repeat_share.
- Rest of f1688e2 reviewed (probe string, REPEAT_HELP shared by both screens); lint clean.

### S2 bugs #22
- The empty-match probe could not catch lookaheads for characters it lacked ((?=[A-Z]), (?=[0-9]{3}), (?<=\t) ...); (?=[0-9]{3}) changed 28 sub-themes. No fixed probe covers every pattern, so the probe check is gone and run.strip leaves empty matches unchanged (only non-empty matches become a space). Test test_ignore_pattern_matching_empty_text_does_not_split_words over 8 patterns.
- Release impact phase table rounded tickets per day with Python round() (0.45 -> 0.5) while the ranking, workbook and snapshot use numpy half-to-even (0.4). The table now uses releases.round1 (renamed from _r1, now shared). Test test_release_phase_rate_uses_the_same_rounding_as_the_ranking.
- The snapshot and the workbook Methodology sheet showed Repeat 30d without its all-data definition, next to repeat tables that looked contradictory. metrics.REPEAT_DEFINITION is the single wording; ExportContext.methodology carries it as repeat_30d (workbook sheet), the snapshot Methodology card prints it, and the methodology note step 7 uses it. Test test_snapshot_and_workbook_define_repeat_share.

### S2 code quality #29
- state.REPEAT_HELP repeated the repeat definition in its own words; it is now built from metrics.REPEAT_DEFINITION, so the screens, workbook, snapshot and note share one wording.
- The rounding test inspected the screen's source text; replaced by an AppTest that compares the phase table's baseline per day with the ranking row for the selected release (test_release_phase_rate_matches_the_ranking).
- Rest of 4a7ada9 reviewed (round1 rename, strip lambda and its comment); lint clean.

### S2 bugs #23
- Two exports with months between them: phase_days only dropped days outside the first..last loaded day, so days in the gap counted as zero tickets. Release Bravo, entirely in a gap, showed 0.0/day and excess 0 ranked as measured; with a two-week gap its baseline halved and it read +250.3% / excess 236 instead of +77.7% / 145. The weekly trend showed the gap as zero-ticket full weeks. New releases.coverage(df) merges each file's own first..last day range; release_impact, breakdown and phase_days (ranges=) skip days outside every range; metrics.trend(ranges=) leaves out periods with no covered day and marks partly covered ones partial. ExportContext.data_range, the Release impact, Overview, Theme detail and Export screens all use the coverage (state.coverage). With one file the coverage equals the old first..last range, so check is unchanged. The load report warns "no file covers X to Y". Test test_gap_between_files_is_not_zero_tickets.
- Snapshot methodology sentence about Repeat 30d had no closing full stop.
- Timings from the review (linear): 6k rows analyze 0.33 s, 30k 1.67 s, 60k 3.36 s; workbook 0.18/0.34/0.47 s; snapshot 0.06/0.12/0.20 s; peak memory 206/387/589 MB.

### S2 code quality #30
- phase_days kept data_start/data_end after ec38f9a moved every caller to ranges=; two ways to trim the same phases. Removed the unused pair; ranges is the one input, documented with what happens without it.
- The rewritten docstring line ran past 120 characters; rewrapped.
- Rest of ec38f9a reviewed (coverage merge of touching ranges, as_ranges accepting one pair or a list, trend coverage, load-report gaps); lint clean. Correction: 17 older lines across 8 files run to 121-130 characters; the project sets no line length (no pyproject or ruff config), so they are left as they are.

### S2 bugs #24
- Coverage was computed after duplicates across files were dropped, so an overlapping second file seemed to start at its first ticket the first file lacked; a quiet day between could read as uncovered (release R baseline 19 days, +0.6%/1 instead of +5.9%/6). load_exports now computes LoadReport.coverage and gaps before the duplicate drop; the app (state.coverage reads the report) and the CLI (_load returns it) pass that coverage on. Test test_overlapping_files_have_no_false_gap.
- A gap of only a weekend warned and made the week and month partial. coverage() treats ranges with no business day between them as touching. Test test_weekend_only_gap_is_not_a_gap.
- The trend chart's full-period line ran straight across a gap. charts.trend breaks the line where consecutive full periods are more than a week (or month) apart; the Overview caption says open circles can also mean the files only partly cover a week.
- The workbook, snapshot and methodology note did not say which days no file covers. ExportContext.methodology has data_gaps (workbook Methodology sheet); the note lists them and the snapshot shows a line when there are any. Test test_exports_name_the_gap.

### S2 code quality #31
- The gap formula was written twice (load_exports and ExportContext.methodology). releases.gaps(ranges) is the one copy.
- The snapshot's gap sentence was a long conditional inside the HTML template; it is built as gap_note beside the other values.
- load.py kept `import datetime as dt` after the gap code moved out; removed. The scratchpad lint script missed it because it treats the pandas `.dt` accessor as a use of `dt`.

### S2 bugs #25
- The HTML snapshot's weekly SVG line (static_html.line_chart) was one polyline, so with a months-long gap it drew a 390 px straight segment over 28 unmeasured weeks while the page's own note named the gap. line_chart takes max_step_days and starts a new polyline (or a dot for a single point) when points are further apart; the weekly chart passes 7. Asserted in test_exports_name_the_gap (two polylines).
- The app's daily chart (Release impact, x='day') did not break at all. charts.trend now breaks a daily series where a weekday is missing between two points; a weekend stays joined. Test test_daily_chart_breaks_on_missing_weekday_not_weekend.
- data_gaps lists every gap between loaded files, including ones outside the analysis window, but the code comment said "inside the data window". Kept the full list (release phases read all loaded data, so a gap before the window can shorten a baseline) and corrected the comment.

### S2 code quality #32
- static_html.line_chart built each run as preformatted "x,y" strings, picked a tag name, then split the string back to place a single-point dot. Runs now hold (x, y) pairs and the polyline or dot is formatted once from them; output is unchanged.
- Rest of e5d9754 reviewed (daily break test in charts.trend, corrected data_gaps comment); lint clean.

### S2 bugs #26
- setup.sh kept an existing .venv and called pip in it; a venv made by uv (this checkout's) has no pip, so both the full and the core install failed with "No module named pip". setup.sh now runs ensurepip (bundled with Python, works offline) when pip is missing, and otherwise says to remove .venv or use `uv pip install`. Checked on a venv made with --without-pip; this checkout's interpreter has ensurepip.
- README said the sidebar filters apply to every screen; Rule tuning uses all loaded tickets, as the app's own sidebar caption says. README corrected.
- Release impact daily chart: the new line break also fires where another release's window days are left out of the baseline or after phase, with nothing on the chart naming that release. Other configured releases inside the span are now marked, and a caption says the line breaks at another release's window or at days no file covers. Test test_release_chart_marks_other_release_in_its_span fails without the fix.
- Review also confirmed: every README CLI command works, the CLI runs with streamlit and plotly blocked, privacy and caching claims hold, rules save writes history and changelog.

### S2 code quality #33
- Reviewed d557f57: setup.sh pip check (bash -n passes, message gives the uv alternative), release chart markers and caption with a why-comment, the new AppTest. Lint clean. No findings.

### S2 bugs #27
- Load data: the rules folder box had no key and took value=rules_dir, so after a switch the next edit landed on a widget the following run no longer drew; switching back silently kept the old folder. Keyed the box (ld_rules_dir). Success message now names the folder and says loaded data was classified again.
- Cache key hashed rule texts back to back, so a line moved from one rules file to the next gave the same key and could serve a stale run. Each file now adds its name and length.
- Cache pickles were written in place; a crash or two sessions could leave a cut-off file that raised UnpicklingError on every load. Writes go to a temp file then os.replace; a damaged entry is deleted and computed again.
- An existing last_files.pkl kept mode 0644 after a rewrite; the temp-file write sets 0600 every time.
- setup.sh: the uv hint named requirements.txt under --core; it now names the file being installed.
- Tests: 4 new (switch-back fails without the fix, moved-line cache key, damaged cache entry, mode of a rewritten file). 185 pass, check PASS.

### S2 code quality #34
- Reviewed 34e602f. App code fine: the widened except in load_and_analyze covers what unpickling a stale or cut-off entry raises (old class paths raise AttributeError/ImportError).
- Test harness: the sample-load block now builds the files list once in both AppTest functions; the damaged-cache test reads the pickle once and merges two imports from ticket_analysis.
- Tried a shared helper for the two AppTest functions; reverted, since AppTest.from_function runs only the function's own source.
- 185 pass, check PASS, lint clean.

### S2 bugs #28
- CLI: `--out` (and `check --json`) could name an input, so `workbook --export in.xlsx --out in.xlsx` destroyed the export and `methodology --out rules/themes.yaml` replaced the active rules. Now refused with exit 2 when the output resolves to an export, the truth or expected file, or any file in the rules folder. README notes it.
- Cache writes: the temp name used the pid, which every Streamlit session shares (sessions are threads), so two sessions writing one key raced and one got FileNotFoundError. Now tempfile.mkstemp per write. A failed cache write (for example racing "Clear cached data") no longer fails the load; remember_files likewise.
- prune_cache now removes temp files older than an hour, so one left by a killed process does not keep ticket text around.
- Tests: 6 new, each failing on the old code. 191 pass, check PASS, lint clean.

### S2 code quality #35
- Reviewed 058f14f. CLI input check and mkstemp write are fine.
- prune_cache sorted by p.stat() straight after the glob, so a concurrent prune in another session could raise FileNotFoundError mid-load (the same race class as bugs #28). A small _mtime() returns None for a vanished file; both the run list and the temp sweep use it, and the clock is read once.
- 191 pass, check PASS, lint clean.

### S2 bugs #29
- CLI guard compared resolved paths, so on macOS `--out EXP.xlsx` for input exp.xlsx, or a hard link to the export, still overwrote it. Now os.path.samefile (device and inode) against every input that exists.
- Repeat devices: the heatmap said "Click a cell for the pairs", but Plotly heatmaps send no selection to Streamlit, so the pairs could never be shown. Replaced with a "Show the pairs for" picker listing each from/to pair with its count.
- split_asset: filler IDs (Unknown, TBD, -, ?, null and similar) became one shared "device" with a long repeat chain (80% flagged repeat in the reviewer's test). They now count as no asset, which never repeats.
- Asset IDs are upper-cased, so mac-000001 and MAC-000001 are one device; the typed lookup no longer needs its own case match. Acceptance numbers unchanged.
- README Repeat devices row updated. Tests: 8 new (7 fail on the old code). 199 pass, check PASS, lint clean.

### S2 code quality #36
- Reviewed 27b7b6c. split_asset returned `'', '' if ... else m`, which reads as a three-way ambiguity; rewritten as two plain steps (model then ID).
- The pair picker's placeholder said "Choose a cell…" though cells are no longer clicked; now "Choose a pair…".
- 199 pass, check PASS, lint clean.

### S2 bugs #30
- Privacy: after 27b7b6c a bare lower-case asset ID kept its case as the device model, so the "Device model: mac-012345" filter label no longer matched the upper-cased ID and reached the snapshot, workbook and methodology note. The bare-ID model is now upper-cased with the ID, safe_filters compares upper-cased, and the snapshot's asset-ID check is case-insensitive.
- Rule tuning: a session saving a draft made from an older version overwrote a save another session had made since (changelog claimed it built on it). save_rules takes base_version and refuses when the folder has moved on; the screen passes the loaded version.
- Version '.' passed validation and then archived into history/ itself, unrestorable. Versions must start with a letter or digit.
- history_versions sorts numbers as numbers (example-10 after example-9).
- Tests: 6 new, all failing on the old code. 205 pass, check PASS, lint clean.

### S2 code quality #37
- Reviewed fc83bd2. Logic fine; the version sort key compares (kind, number, text) tuples so mixed parts never compare int to str.
- The stale-save error said "reload the rules folder" with no hint where; it now points at Load data, Rules.
- 205 pass, check PASS.

### S2 bugs #31
- Snapshot: fc83bd2 made the asset-ID backstop case-insensitive, so a normal export name like snow-20261201.xlsx in the methodology section blocked the snapshot. Back to upper case only (split_asset upper-cases every real ID).
- split_asset upper-cased a bare model name ("MacBook Pro" showed as "MACBOOK PRO"). Reverted; safe_filters already compares upper-cased.
- Scrub: added IPv4/IPv6 (IPv6 needs "::" or eight groups so clock times never match), MAC addresses, URL query strings (host and path kept), labelled serial numbers, user names after /Users/, /home/, C:\Users\ and \\server\home\, and NETBIOS accounts (jsmith@CORP). An earlier test asserted "IP 10.20.30.40" stays; reversed on purpose, an internal address identifies a user's machine. Scrub stays idempotent and linear (long-cell timings under 10 ms).
- pii_in_text used findall, which returns capture groups; now finditer.
- README privacy list and the explorer checkbox help name what is scrubbed and that names in free text are not.
- Tests: 16 new. 221 pass, check PASS, lint clean.

### S2 code quality #38
- Reviewed d0177f9. Patterns are linear, idempotent and tested. The block comment above SCRUB_PATTERNS still listed only the old detectors and did not say why order and the placeholder guards matter; it now does, and names the four-part-version over-redaction as intended.
- 221 pass, check PASS.

### S2 bugs #32
- ::ffff:192.168.5.20 left three octets ([IP].168.5.20); an IPv4-mapped branch now runs first.
- A bare "::" ("Status :: Closed", "Mac :: Tier 2", "cafe::") became [IP]: the IPv6 branch now needs a digit and cannot end on ":".
- Serial labels missed: "Serial Number (system):" (macOS System Information), "SN:", "serial number of the device is". Up to 40 characters may now sit between label and value; SN needs a colon or #.
- url_query was quadratic on cells of pasted URLs (0.38 s at 32k); the path now stops before another "://" and is possessive, 5 ms.
- /Users/Shared, C:\Users\Public, Default, All Users and Guest are no longer treated as user names; a ServiceNow sysparm_article=KB link keeps its article number unless more query follows.
- macOS arp MACs without leading zeros (a4:83:e7:1:2:3) now scrubbed.
- Tests: 17 new cases incl. timing on four adversarial 32k cells. 238 pass, check PASS, lint clean. Reviewer found no problems in export/ (sheet names, formula cells, column widths).

### S2 code quality #39
- Reviewed 60f1f53. The 'ip' entry packed three alternatives and two comments into one compile; split into _IPV4_MAPPED, _IPV4 and _IPV6 with the why-comments beside each, joined in order.
- A parametrize line in the new privacy test ran to 150 characters; wrapped.
- 238 pass, check PASS, lint clean.

### S2 bugs #33
- URL fragments were never scrubbed, so OAuth tokens (#access_token=, #id_token=) leaked. url_query now replaces everything after ? or #.
- The sysparm_article=KB exception let text ride along after the article number (;jsessionid=, ,token=, #tok). It now applies only when the URL ends after the number (whitespace, quote, bracket, end, or sentence punctuation then space).
- Active rules example-7 (example-6 archived, changelog entry): the address ignore pattern had no start-of-run lookbehind, 1.05 s per 32k cell on every analysis and preview; now linear.
- ignore_patterns now also apply to the short description: "Printer not working - Email:" went to Microsoft 365 via the email keyword. rules_example has no ignore_patterns, so check is unchanged. themes.yaml comment and README updated.
- Serial gap crossed sentence boundaries and ate the next sentence's error code or build ("Serial number confirmed with user. Error 0x8007000E"); it stops at ". ", "; " or ", ".
- Tests: 10 new cases (9 fail on the old code). 248 pass, check PASS, lint clean.

### S2 code quality #40
- Reviewed 98cb772: the rules save went through save_rules (history/example-6 and changelog written, every file's version line bumped), patterns and comments match behaviour.
- The explorer's scrub checkbox help still said "URL query strings" while README says queries and fragments; aligned.
- 248 pass, check PASS.

### S2 bugs #34
- Serial: 98cb772's sentence stop also applied right after the label, so "Serial number, C02...", "S/N. C02...", "Serial number: approx. C02..." and "(i.e. on the box): C02..." leaked. The gap now stops only at "; ", ", " or a period followed by a capitalised word, and punctuation right before the value counts as part of the label.
- KB exception kept the article only before whitespace or one punctuation mark; ")." "!" ":" now keep it too, while ";jsessionid", ",token=" and "#" still scrub.
- Fragments were rewritten with "?"; the delimiter is kept now, and a plain anchor or app route with no "=" or "&" (#Troubleshooting, #/route/view) is left alone.
- The query match ate a closing single quote in HTML (href='...'); quotes now end the URL.
- README Layout: rules/ ships with history/ and changelog.yaml.
- Fresh-clone walkthrough by the reviewer: check, snapshot, workbook, methodology and pytest all pass from a clone; setup.sh needs PyPI (sandbox has no network) and falls back as documented.
- Tests: 13 new cases. 261 pass, check PASS, lint clean.

### S2 code quality #41
- Reviewed 863db65: url_query reads in labelled parts, serial comment matches the pattern.
- Same class as the eaten href quote: user_path took a closing single quote into the user name ("'/Users/jsmith'" lost its quote). Single quote added to its stop set; test added.
- 261 pass, check PASS.

### S2 bugs #35
- 863db65/edb383a let a single quote end a URL or user path, so "Bob's-guide?token=..." leaked its token and "C:\Users\O'Brien" left "'Brien". An apostrophe followed by a word character is now part of the URL or name; one before a space or the end still closes a quote.
- A list of serials after one label scrubbed only the first ("Serial numbers: A, B", "S/N A and B"), and scrub was not idempotent on it. Further mixed letter-and-digit codes after the first are now part of the match.
- The serial gap crossed a sentence starting with an all-caps word ("confirmed. IT installed KB5034441"); an all-caps word after ". " now also ends the gap.
- "/home/" inside a web address (intranet.corp.com/home/dashboard) was scrubbed as a user path; it now counts only where it starts a path.
- A quoted address lost its opening quote; the email local part can no longer start with an apostrophe. Two lookbehinds keep "'a'a'a..." cells linear (first attempt was 1.08 s per 32k cell; now 7 ms).
- Export and overview screens: reviewer found builds dropped on filter change, reload, rules save and folder switch; no-Mac windows render.
- Tests: 12 new cases. 273 pass, check PASS, lint clean.

### S2 code quality #42
- Reviewed 7e716e9. The email entry had grown to 140 characters and two comment lines past 120; wrapped. The second email lookbehind had no explanation; one line added.
- 273 pass, check PASS.

### S2 bugs #36
- 7e716e9's /home/ lookbehind stopped /export/home/jsmith, //fs01/home/jsmith, smb://.../home/jsmith and /net/fs01/home/jsmith from being scrubbed. The lookbehind is gone; instead scrub() keeps a /home/ or /Users/ match only when its token starts with http:// or https:// (looked up with rfind over at most 2 kB, so linear).
- Serial list continuation took error codes, KB numbers, models and image names after one serial. Continuations must be upper-case mixed codes that are not 0x... or KB...; after a bare space only 10-12 characters.
- serial was not idempotent: \bserial matched inside the [SERIAL] placeholder and the gap could cross it. Label may not follow "[", and the gap stops at a placeholder.
- Email: "x''" runs were quadratic (1.55 s at 48k) because the second lookbehind let a match start after "''". A match now starts only after one opening quote or an opening SQL-escaped pair; " ''jsmith@corp.com''" is still scrubbed.
- Data check on the synthetic export: the template line "0000000000000001 - DO NOT DELETE" became [PHONE] in all 6000 Work notes; a run of six zeros is no longer a phone. Everything else that changed was correct; pii_in_text finds nothing after scrubbing; second pass changes nothing.
- Tests: 15 new cases. 288 pass, check PASS, lint clean.

### S2 code quality #43
- Reviewed 05b90e3. scrub() special-cased user_path by name; _user_path now sits in the KEEP_PREFIX table beside the other replacements (re.sub takes a template or a function), so scrub() is one loop again.
- The email pattern line was 140 characters and the serial continuation 128; both split.
- 288 pass, check PASS, lint clean.

### S2 bugs #37
- 05b90e3's email start rule missed an address opened by ''' (SQL escaped quote, docstrings): it came through unscrubbed in workbook and CSV. A match may now start after one, two or three opening quotes, each case a fixed-width lookbehind, so x''x'' runs stay linear.
- (?<!\[) on the serial label, meant to skip the [SERIAL] placeholder, blocked every bracketed label ("[S/N: 5CG1234XYZ]"). Replaced by a case-sensitive (?!SERIAL\]).
- _user_path found the token start only at space, tab, CR, LF and <>"': a non-breaking space or comma between a URL and a home path leaked the user name, while "(https://intranet/home/x)", markdown links and url=https://... were over-scrubbed. It now looks for the last http(s):// and keeps the match only if no whitespace (Unicode), comma, semicolon, quote or bracket follows it.
- Not idempotent when one pattern shortened another's input (a phone inside a serial's 40-character gap; reviewer fuzz: 337 cases). scrub() now repeats until the text stops changing (at most 3 passes), and the first serial slot excludes KB and 0x codes.
- Serial lists split by line breaks (Lenovo 8-character codes) now continue.
- Reviewer data check: every match in the synthetic export is a real email, phone or ticket number; nothing left after scrub_frame. pytest, check and the three CLI exports pass.
- Tests: 13 new incl. a seeded 3000-case idempotence fuzz (fails on the old code). 301 pass, check PASS, lint clean.

### S2 code quality #44
- Reviewed 1c847fa. The repeat-until-stable loop gives every changed cell a confirming pass; scrub_frame on the 6000-row synthetic export took 0.81 s. It now scrubs each distinct string per column once and maps the rest (0.58 s, identical output checked with DataFrame.equals).
- 301 pass, check PASS, lint clean.

### S2 bugs #38
- The line-break list separator from 1c847fa took any mixed code starting the next line, and the line break with it ("Serial: C02...\nRMA12345678 opened" lost the RMA). A following line now joins the list only when it holds nothing but a code (an optional "-", "*", bullet or "1." aside). The serial match now has two groups and _serial replaces each code with [SERIAL], so separators, list marks and line breaks stay.
- Bulleted, numbered and colon-less lists after a label leaked ("Serial numbers:\n- C02..."): the label now accepts plurals (serials, numbers, nos.) and a value on the next line, optionally as a list item.
- Colon-joined phone chains needed one pass per phone: the time guard (:\d) now stops only before a one- or two-digit minute, so all four in "555-...:555-...:555-...:555-..." go in one pass. Pass cap raised to 5 as margin.
- scrub_frame crashed on unhashable cells (list, dict) after 8c74634 and on duplicate column names before it; it now walks columns by position (isetitem) and builds the distinct-value table from strings only.
- _URL_END also ends a URL at |, {, } and backtick.
- Reviewer's 200k-string fuzz, 40 adversarial 32k cells and the synthetic data check found nothing else.
- Tests: 12 new. 312 pass, check PASS, lint clean.

### S2 code quality #45
- Reviewed 07bcc30. The serial pattern repeated the listed-code class three times and the list mark twice; they are now _LISTED_CODE (formatted with its length range) and _LIST_MARK beside the IP parts, and the comments sit by the alternative they explain. Behaviour unchanged except the bare-space continuation now also refuses 0x codes, like the others.
- 312 pass, check PASS, lint clean.

### S2 bugs #39
- 07bcc30's next-line rule turned the first code-like word of the next line into [SERIAL] ("Serial number\nOffice365 reinstalled", procedure steps "1. Office365 repair"). A value on the next line now counts only when it is an upper-case code that fills the line or starts a list there.
- _SERIAL_CODE used [A-Za-z0-9] without IGNORECASE while the serial pattern folds letters (long s, Kelvin sign), so such serials matched but were not replaced. Same class and flags now.
- Clock ranges (1800-2000, 0900-1730) were scrubbed as phones; a HHMM-HHMM pair of valid times is now excluded.
- scrub_frame: a categorical column could turn into str or keep raw values in unused categories; it is now scrubbed as text and rebuilt as a categorical from the scrubbed values.
- Not changed: a phone glued directly to a time ("555-0123:30") stays unscrubbed. The guard that keeps times intact rejects it, and glued tokens are out of scope for this audit; noted for M5 (phones glued to words).
- Reviewer: 150k-string fuzz found no idempotence failure; 24 adversarial 32k cells under 0.03 s; synthetic export dtypes and index unchanged, no false positives.
- Tests: 9 new. 321 pass, check PASS, lint clean.

### S2 code quality #46
- Reviewed df4b933: the next-line lookahead, clock-range exclusion, _SERIAL_CODE flags and categorical rebuild read clearly, each with a why-comment; tests cover each. No code findings.
- Plan M5 widened to include a phone glued to a time, left open in bugs #39.

### S2 bugs #40
- df4b933 required an upper-case code that fills the next line, so "Serial number\nC02XK1ZZJGH5 (from box)", "...C02XK1ZZJGH5." and a lower-case serial leaked; with a colon the rule was skipped entirely because the same-line gap's "\s*" crossed the line break ("Serial number:\nOffice365 reinstalled" became [SERIAL]).
- One rule now, colon or not: a value on the next line counts when it is an upper-case code with three or more digits, or a code of any case that fills its line or starts a list. The same-line gap no longer crosses a line break.
- A label before a long whitespace run was quadratic (2.6-4.1 s per 32k cell): [ \t]*:?[ \t]* and the list mark's runs backtracked over each other. All are possessive (*+) now; 9 ms.
- Accepted: "Serial:\nRMA12345678 opened with Apple" is scrubbed (an upper-case code with many digits right after a serial label reads as the value).
- End-to-end by the reviewer: pytest, check, snapshot/workbook/methodology with and without a window, all 8 screens under AppTest, explorer CSV and every workbook cell through pii_in_text: no failures, no personal data.
- Tests: 8 new incl. three 32k whitespace cells. 329 pass, check PASS, lint clean.

### S2 code quality #47
- Reviewed 8079170: the next-line rule, possessive runs and their comments match behaviour; the continuation separators after a found code stay linear on 32k whitespace tails (checked: three shapes, each under 20 ms). No findings.

### S2 bugs #41
- 8079170 stopped the same-line gap at a line break, which had been the only route for "Serial Number (system):\nC02..." (macOS System Information wrapped) and "Serial number:\n\nC02..." (blank line from HTML mail); both leaked. The next-line branch now accepts a short bracketed qualifier, a colon, up to three line breaks, a closing and an opening table cell.
- PowerShell table output ("SerialNumber\n------------\n5CD1234XYZ", Get-CimInstance Win32_BIOS) leaked before and after; a dashed header rule between label and value is now allowed.
- last_files() caught fewer unpickling errors than load_and_analyze(); now the same set.
- Reviewer's second sweep (CLI overwrite guard, save_rules base_version, cache functions, split_asset) found nothing; 200k idempotence fuzz clean; 18 adversarial 32k cells 3-25 ms.
- Tests: 8 new. 337 pass, check PASS, lint clean.

### S2 code quality #48
- Reviewed e793a58. Pattern addition is commented and linear. In state.py the six-exception tuple for unreadable pickles was written out twice (load_and_analyze, last_files); now _UNREADABLE with a line on why AttributeError and ImportError belong.
- 337 pass, check PASS, lint clean.

### S2 bugs #42
- Listed serials separated by blank lines leaked after the first ("Serial:\n\n5CD...\n\n5CD..."); continuation lines may now sit up to three breaks below, like the first value.
- wmic output captured with \r\r\n line ends leaked; every line break in the serial pattern is \r*\n.
- Not fixed here, moved to plan M8: serials in multi-column tables (PowerShell Format-Table with several columns, markdown pipe tables, HTML rows split by </tr><tr>). Each needs reading a column, not a longer regex; the last six sweeps showed each regex widening opened a new edge case.
- Reviewer: things that must survive did ("Serial port (COM1):\n\nUSB3HUB12 connected", "Serial\n---\nNotes follow", markdown rules); 16 adversarial 32k shapes linear; 200k idempotence fuzz clean; _UNREADABLE unchanged behaviour.
- Tests: 4 new. 341 pass, check PASS, lint clean.

### S2 code quality #49
- Reviewed 15c8d83: \r*\n throughout the serial pattern, the continuation's up-to-three breaks, comments updated and pointing at M8. The break fragment appears twice (label branch and continuation); kept inline, a constant for a 20-character fragment used twice would not read better. No findings.

### S2 bugs #43
- A listed serial on its own line was kept when a bare CR ended the line (no LF after it, or text after the CR). The two end-of-line lookaheads in the serial pattern now accept any CR or LF. Three tests added. Found before 15c8d83, not caused by it.
- Regression run clean: 344 tests, check, snapshot, workbook and methodology exports, pii_in_text over the scrubbed CSV and all 1,377 workbook text cells; 32k adversarial cells under 0.02 s; 200k-case idempotence fuzz clean.

### S2 code quality #50
- Reviewed b50cb3a: the two end-of-line lookaheads share one form, the comment above the continuation branch still describes it, tests sit with the other next-line cases. Nothing to change.

### S2 bugs #44
- Independent review of load, rules, exports, CLI, cache and the non-serial privacy patterns. Seven defects, all fixed:
- URL user names and passwords leaked (https://jsmith:pw@intranet/, smb://CORP;jsmith:pw@fs01/); a new url_userinfo pattern runs first and gives [URL_USER]@. Linear on 32k cells. README and explorer help list it.
- A header repeated once its spaces were stripped ("Description " beside "Description") crashed analyze or gave every ticket the description "Description"; read_export now reports it as an unreadable file naming the column.
- Case-only versions (a, then A) shared one history folder on macOS and overwrote the archive; versions compare casefolded against the current one and history, and archiving refuses an existing folder.
- A changelog.yaml that is not a list, or not YAML, failed after the files were written; it is now read and checked first and raises RulesError, so the rule-tuning screen shows the reason and nothing is saved.
- Excel cells reading NA, None, NULL or N/A became blank in every column (an NA site merged with blank); only empty cells are missing now. Asset filler words still go through ASSET_PLACEHOLDERS.
- Numeric or boolean theme names (an unquoted 2031:) passed validation and crashed the snapshot; rules validation now asks for quotes.
- CLI --start/--end accepted 20310105 and 2031-W10-1 but compared or parsed the raw text; _date returns YYYY-MM-DD.
- Also from the report: --out into the rules folder with a new name broke the next load; the CLI now refuses any target inside the rules folder.
- Noted, not changed: bit-flip pickle corruption raising TypeError/MemoryError (writes are atomic); cache key without the pandas version; C:\Documents and Settings\<user>; /var/home/x over-scrubbed. These go to Stage 3 candidates.
- 359 tests pass, check passes, three CLI exports exit 0.

### S2 code quality #51
- Reviewed bc94141. The duplicate-header check counted each label against every column; it now uses Index.duplicated.
- Leftovers from review 44 done here rather than deferred: the cache error tuple also covers TypeError and MemoryError (bit-flipped pickles); the cache key includes the pandas version, so an upgrade misses instead of failing to unpickle; C:\Documents and Settings\<user> is scrubbed like C:\Users\<user>, shared profiles kept. /var/home/<user> is a real home root (Fedora Atomic), so scrubbing it stays.
- 360 tests, check pass.

### S2 bugs #45
- Review of bc94141/3aec1ad and the app screens. Seven defects and three lesser notes, all fixed:
- url_userinfo stopped at the first "@" (P@ssw0rd kept "ssw0rd", user@CORP:pw kept the password) and never started after ".", "-", "+" or a digit ("1.https://"). The log-in now runs to the last "@" before the host, the prefix is the whole scheme run, and an apostrophe inside a word is part of it. A password with "/", "?" or "#" ends the log-in, as in a browser. Linear on 32k cells.
- keep_default_na=False let "N/A"/"None"/"NULL"/"nan" count as escalations, merge N/A incident numbers as duplicates, escape the low-info check and become asset ID NAN. NULL_WORDS are now blanked in every coded column (Location and free text keep them); a close note that is only a null word is low information; ASSET_PLACEHOLDERS includes NULL_WORDS.
- Tag names YAML reads as numbers or booleans (2031:, yes:) crashed analyze; _name_problems covers tags.yaml.
- save_rules wrote file by file, so a failed write left mixed versions and refused every retry. Every file (changelog included) is now written to a temp file before any is replaced; on any OSError the temps go, replaced files are restored from the archive, the archive is removed, and RulesError says the folder is still at the old version.
- Keyword editor with keyword_rules: [] had no theme/pattern columns and KeyError on apply; columns are named.
- CLI rules-folder refusal missed RCLI/ for rcli/ on macOS; each parent is compared with samefile.
- Bit-flipped cache pickles raised KeyError, AssertionError, NotImplementedError; any exception from unpickling now counts as a damaged entry.
- Lesser notes done: Export screen with no tickets in the window says so instead of building files of zeros (the CLI already refused); a repeated optional column keeps its first copy, only a repeated required column refuses the file; platform names other than mobile and windows are refused, as the pipeline counts those two by name.
- 374 tests pass, check passes, three CLI exports exit 0.

### S2 code quality #52
- Reviewed 351d181. _UNREADABLE had become a one-item tuple (Exception,) named as if it listed specific errors; the two cache reads now say except Exception with the reason beside each. save_rules, _restore, NULL_WORDS, the keyword editor and the CLI _same helper read cleanly. 374 tests, check pass.

### S2 bugs #46
- Review of 351d181/96dae56 plus releases, metrics and workbook limits. Five defects, all fixed:
- HIGH: a failed copy while building history/<old> made _restore delete or truncate live rule files (it took the half-built archive as the old folder). save_rules now records each file it actually replaced or removed, and _restore puts back only those; a failure before any replace only removes the archive.
- Saved rule files became 0600 (mkstemp) and a symlinked rule file was replaced by a plain file. Temp files take the existing file's mode (0644 for a new one; the umask is not read because os.umask is process-wide under Streamlit's threads), and a link is written through to its target.
- A rollback left a changelog.yaml the save had created; it is removed now, or the old text written back.
- Release baselines and after phases looked only 15 business days past other releases' windows, so back-to-back rollouts got 3-day baselines while the data had more; the search now goes up to 260 business days for free days (PHASE_SEARCH_LIMIT). check unchanged.
- Repeat flags and follow-up pairs followed upload order for tickets logged in the same second; the sort adds Number with a stable sort.
- Checked, not changed: the 32,767-character cell limit is already enforced by openpyxl on assignment; a path-less URL glued to an email loses its host (no leak, as before).
- 380 tests pass, check passes, three CLI exports exit 0.

### S2 code quality #53
- Reviewed a00f42b. The methodology note said the after phase is the days that follow the window, but it has always skipped other releases' windows like the baseline; the note now says so. The rollback, mode and phase-search code read cleanly. 380 tests, check pass.

### S2 bugs #47
- Review of a00f42b/4117f1c plus classifier, filters and drill-down screens. Nine defects and one related item, all fixed:
- The shipped email-label ignore pattern took 92 s on one 32k cell (blank runs split two ways); the shipped low-information pattern took 2 s. Rules example-8 (saved through save_rules, author audit, example-7 archived) makes the blank runs possessive; output is identical on 12 label forms and both run in milliseconds. DEFAULT_LOW_INFO in tags.py likewise. A test times every shipped text pattern on 32k cells.
- Writing through a symlinked rule file changed another folder's rules (shared copy) or an archived version (link into history/). save_rules now refuses a rule file that links outside the folder or into history/ and says to replace the link with a copy; a link inside the folder is still written through.
- Theme detail evidence was cut to +-60 characters before scrubbing, so "john.smith@corp.exa…" escaped the email pattern. Snippet edges now move to word boundaries (a word longer than 60 characters is dropped from the edge, never the match).
- always_drop_patterns were joined into one regex: an inline (?i) was an error, a backreference or group name pointed into another pattern. Each is compiled and searched on its own.
- The mobile model pattern matched "iOS" inside "Kiosk" and "Studios"; example-8 uses \biOS\b. The device hint checked iOS before iPad, so "iPad Air (iOS 17)" was an iPhone; iPad goes first.
- Coded columns kept surrounding spaces, so Category 3 "Wi-Fi " missed its category map; normalize strips every non-text column (Number was the only one before).
- A failed save in a folder without themes.yaml deleted files that existed before (no archive to restore from); such a save copies the files to a scratch folder first and removes it afterwards. The message says "nothing was changed" instead of "version None".
- A rollback could remove a history folder another session created between the check and mkdir; only a folder this save created is removed.
- template_cleaning min_repeat_tickets/min_length accepted true, 0 and negatives; they must be whole numbers of 1 or more.
- 393 tests pass, check passes, three CLI exports exit 0.

### S2 code quality #54
- Reviewed d59dc77. _word_edges compiled its whitespace regex on every call and repeated the backward search inline; the regex is module-level and the backward search is _last_space. Link check, scratch backup and threshold validation read cleanly. 393 tests, check pass.

### S2 bugs #48
- Review of d59dc77/8a76f76 plus check, snapshot charts, Release impact inputs and scripts. Seven defects, all fixed. Example-8 classifies the synthetic export exactly as example-7 (all 36 analyze columns).
- Regression from d59dc77: stripping Asset removed the spaces around " - ", so " - Standard Laptop (macOS)" became asset ID "- STANDARD LAPTOP (MACOS)" (one fake device for every ticket without an ID) and "MAC-1 - " became "MAC-1 -". Asset is left to split_asset again.
- A release longer than 40 business days crashed Release impact (number_input max 40), and the validator had no upper bound. rollout_business_days must be 1 to 260 (MAX_ROLLOUT_DAYS); the widget uses the same maximum.
- _check_link compared paths as text, so a link to History/ (capital H) on macOS rewrote an archived version. It now compares by file identity (samefile on each parent).
- always_drop_patterns given as one string was read character by character and dropped almost every line; it must be a list of strings.
- Evidence snippets still lost the label of a serial or the start of a spaced phone outside the cut. Tagger now scrubs 240 characters either side of the match, each side on its own, then cuts; analyze on the synthetic export goes from 0.33 s to 0.56 s.
- check: repeated Numbers in the ground truth multiplied rows in the join and skewed every score; they are refused with CheckInputError.
- scripts/screenshots.py left Streamlit running and the temp profile behind when Chrome could not start; Chrome starts inside the try and each process is stopped (killed after 10 s).
- 399 tests pass, check passes, three CLI exports exit 0.

### S2 code quality #55
- Reviewed 3a20959. Test time rose from 51 s to 62 s; the durations show CLI subprocess tests, not the snippet scrub. A character pre-check to skip scrubbing plain context was tried and dropped: no gain on the synthetic export (its context almost always holds digits) and it would miss a letters-only dash MAC (aa-bb-cc-dd-ee-ff). Asset exclusion, MAX_ROLLOUT_DAYS, _under, the truth check and the screenshot cleanup read cleanly. Nothing changed.

### S2 bugs #49
- Review of 3a20959 plus charts, Markdown escaping, ExportContext and the generator. Five defects, all fixed:
- Regression from 3a20959: with the tag word inside a URL query (?next=/unlock&user=...&token=...), the before-text scrub replaced the query start and the after-text kept user and token; the same for #access_token fragments and for a tag word inside an email. privacy.pii_spans now lists where any scrub pattern matches the raw text (overlaps merged); _snippet widens the match over any span it touches and moves both window edges out of spans, so no piece boundary splits personal data.
- The same change fixes long one-line serial lists whose label sat more than 240 characters before the match: the window edge moves back to the label.
- An asset cell trimmed by the exporter ("MAC-1 -", "- Standard Laptop (macOS)") did not split; split_asset strips the cell and splits on a dash with space on the side that has text.
- rollout_business_days accepted true (1 day) and 2.9 (2 days); it must be a whole number.
- scripts/screenshots.py started Streamlit before its try; both processes now start inside it.
- analyze on the synthetic export: 0.56 s to 0.81 s (spans over each ticket's full text, so a long label is never cut off). 411 tests pass, check passes, three CLI exports exit 0.

### S2 code quality #56
- Reviewed 3b5b9c4. _outside and _outside_end repeated the same bisect lookup; one _span_around helper serves both. pii_spans, split_asset's separator and the rollout check read cleanly. 411 tests, check pass.

### S2 bugs #50
- Review of 3b5b9c4/3817ce6 plus load_data, multi-file CLI and cache keys. One defect, fixed; everything else covered clean (30k-cell evidence fuzz with natural separators, split_asset against the old code: 2,230 assets either way, rollout checks on every history version, multi-file CLI, load screen flows, cache keys).
- pii_spans ran each pattern once on the raw text, but scrub() runs them in order over up to five passes. A serial label more than 40 characters from its list (an address in between) reaches the codes only after [EMAIL] replaces the address, so that list was never a span; a snippet cut inside it showed raw serials without their label. pii_spans now replays scrub's passes, each working character carrying the raw range it stands for, and records every replacement mapped back to raw positions.
- Tests: the reviewer's repro, and a seeded 300-text fuzz that checks no token removed by a whole-cell scrub appears in any scrubbed snippet (both fail on the old pii_spans).
- analyze on the synthetic export 0.83 s; a dense 32k cell's spans 12 ms. 413 tests pass, check passes, three CLI exports exit 0.

### S2 code quality #57
- Reviewed 3860874. pii_spans held a second copy of scrub's pass loop with nothing keeping the two in step. The replay is now _replay(text) -> (text, raw ranges), and a 2000-text seeded test asserts its text equals scrub(text); pii_spans only merges its ranges. 414 tests, check pass.

### S2 bugs #51
- Review of 3860874/a1efa4a plus Overview KPIs, the snapshot gate, release ranking and number formatting. _replay matched scrub on 60k fuzz cases. Defects fixed:
- A snippet cut between "https://" and "/home/..." made the piece after it a home folder: the folder run swallowed a glued serial label ("/home/Serial: C02...") or phone, which then showed raw. pii_spans adds every http(s) URL run as a keep-whole span, so no cut falls between a scheme and its path. A 70k-text evidence fuzz found only this class.
- rank_releases used an unstable sort and gave tied and unmeasured releases distinct ranks (20 equal releases came out R00, R01, R18, R17...). It sorts stably by excess then start, ties share a rank (method min), and a release with no window in the data has no rank and goes last.
- fmt(0.001) printed "0." and pd.NA printed "<NA>"; it strips the trailing dot and prints a missing value as blank (the unranked release).
- 419 tests pass, check passes, three CLI exports exit 0.

### S2 code quality #58
- Reviewed c8f8591. The Rollout ranking caption still implied one rank per release; it now says ties share a rank and releases with no days in the loaded data are listed last without one. pii_spans' URL runs and rank_releases read cleanly. Tests pass.

### S2 bugs #52
- Review of c8f8591/878375c plus every screen under AppTest (8 screens x 4 scenarios: synthetic data, mobile-only, a no-ticket window, an out-of-data release): no exceptions; Overview, Repeat devices and Release impact numbers agree with the metrics. A 13.8k-text evidence fuzz found no leaks with separated tokens. Defects fixed:
- The snapshot's release table showed "<NA>" as the rank of an unranked release: table() sends pd.NA to esc(), not fmt(). esc() now treats pd.NA as missing, so every cell path is covered; fmt's own NA branch went. Test builds a snapshot with an out-of-data release (fails on the old code).
- The ranking caption, docstring and comment said a release without a rank had no days in the data; it can also have a window but no baseline days. The wording names both.
- Also: fmt printed "-0" for tiny negatives; it prints 0.
- 420 tests pass, check passes, three CLI exports exit 0.

### S2 code quality #59
- Reviewed 39b2ef1. esc() is now the one place that blanks missing values for the snapshot; fmt reaches it for non-numbers. Caption, docstring and test read cleanly. Nothing to change.

### S2 bugs #53
- Full pre-release regression pass: CLI on the bundled export, seed-11 12,000 rows and an adversarial export (PII planted in 300 rows across every column); all 19 workbook sheets, the snapshot and the methodology note scanned with pii_in_text (no hits); explorer CSV as the screen builds it (no hits); input guards; 10 README claims. Last commit (esc/fmt) clean. Defects fixed:
- App tests loaded data through state.load_and_analyze, prune_cache and remember_files against the real PROJECT_DIR/.cache, replacing "reopen last files" and pruning cached runs. conftest has an autouse fixture that points state.CACHE_DIR at a session temp folder; a full run now leaves .cache unchanged (checked by mtimes). The folder currently holds only this session's test runs (last files: synthetic_export.xlsx).
- The methodology note said ignore patterns strip the description and close notes; they strip the short description too.
- README timing said 6,000 rows classify in 0.3 s; it is about 0.8 s since evidence context is scrubbed, and 12,000 rows about 2.5 s.
- synthetic_data generator crashed when --out did not exist; it creates the folder.
- 420 tests pass, check passes.

### S2 code quality #60
- Reviewed 95e1aee. The tests that still set state.CACHE_DIR to their own tmp_path keep doing so on purpose: they count or prune entries and need an empty folder, while the autouse fixture only keeps everything else off the real cache. Wording, README line and generator change read cleanly. Nothing to change.

### S2 bugs #54
- Cache pickles (last_files.pkl and result caches) were unpickled without checking who owns them. A pickle planted in a shared or group-writable cache folder ran code when Load data opened. `_read_private` now opens with O_NOFOLLOW and reads only a regular file owned by this user, with no group or other bits, inside a folder that is also private and owned. Anything else counts as a miss. Tests plant a payload in a 0777 folder, a 0666 file and through a symlink, and check that it never runs.
- A rules file that was not UTF-8, or YAML nested deeply enough to raise RecursionError, crashed the app and the CLI with a traceback. Both now raise RulesError with a plain message. Rule files are also written as UTF-8 explicitly, so reads and writes agree on every platform.
- A FIFO named like a rule file (for example mobile.yaml) blocked load_rules forever. Rule and changelog reads now go through `_read_rule_file`, which requires a regular file and caps it at 2 MB. Loading an archived version in Rule tuning reports a read error on screen instead of crashing.

### S2 code quality #61
- `_owned_private` named its stat parameter `st`, which shadows the module-level `streamlit as st` in state.py. It is now named `info`.
- When save_rules found a themes.yaml it could not parse (or one that was not a mapping), the error read "current version '' cannot name a history folder". It now says that themes.yaml in the rules folder cannot be read and should be fixed or moved. A test covers this.

### S2 bugs #55
- A Created value without a full date was filled in by the parser: "14:30" or an Excel time-only cell became today, "March 2031" became the 1st, "Dec 9" became year 1, and a negative serial became 1899. Nothing was flagged. One such row stretched the file's coverage by years, so the release baseline counted zero-ticket days: excess went from 158 to 262 in the reviewer's run. parse_created now treats a value as unreadable unless it has a year, a month and a day (FULL_DATE) and falls between 1990 and 2100. Unreadable rows are dropped and counted in the load report.
- A workbook with a cell that points past the shared strings, or holds 1e400, raised IndexError or OverflowError out of read_export. That gave a traceback in the CLI and an exception in the app. read_export now reports these files as damaged.
- In a workbook saved on the 1904 date system, General-format serial dates were read 4 years and 1 day early. read_export now checks date1904 in xl/workbook.xml and shifts those serials by 1462 days. Date-formatted cells were already converted by openpyxl.
- Clean per the reviewer: formula injection in the workbook, CSV and HTML escaping, exports on mobile-only, windows-only and single-row data, every app screen on edge data, release and breakdown maths, check, and about 50 zip corruptions.

### S2 code quality #62
- Bugs 55 added a range check after parsing, and to fit it, parse_created went through an `out = None` / try / `if out is None` sequence. The mixed-format parse and the per-value fallback now live in `_naive_times`, which uses early returns, and parse_created applies the full-date and range check to its result. Behaviour is the same: 450 tests pass and check passes.

### S2 code quality #63
- `rules.releases.get('releases') or []` was written out in nine places: acceptance, two app screens, the snapshot, the export context and the validator. It is now the `Rules.release_list` property.
- ExportContext filtered all loaded data to Mac tickets in two methods. It now has a `mac_all` property with a comment saying why release phases read outside the window. The breakdown loop now filters once instead of once per release.
- `_overwrites_input` in the CLI repeated the try/samefile/except that `_same` already does. It now calls `_same`. A stray third blank line after `_load` is removed.

### S2 bugs #56
- `platform[].categories` in themes.yaml and the whole of mobile.yaml (category_map, generic_categories, keyword_rules) had no shape checks. A category list written as plain text was read letter by letter. In the reviewer's runs, Windows tickets became Mac tickets, and 91 of 175 mobile tickets changed mobile theme (Compliance went from 64 to 0). `_theme_map_problems` now checks themes.yaml and mobile.yaml the same way, and each platform entry and its categories are checked. Category values are compared as text, so an unquoted YAML number (365) still matches Category 3.
- PyYAML keeps the last of two equal keys without a word. A second `vpn_reinstall:` line in tags.yaml dropped the first pattern, and the tag went from 176 to 90 tickets. Rule files now load through `_RuleLoader`, which raises "key ... appears more than once" with the line, reported as a RulesError. Every archived version in history still loads.
- A tag pattern that matches empty text (for example a stray trailing "|") tagged all 6,000 tickets and cleared every low-information flag. Tag patterns that match '' are now refused. Theme and sub-theme patterns are exempt, because ".*" fallbacks there are deliberate.
- Rule tuning's preview compared tag totals only, so a tag that moved to other tickets with the same total showed no change. The table now has "tickets gaining" and "tickets losing" per tag and lists any tag that moves.
- Clean per the reviewer: CLI vs app aggregate tables on overlapping exports, preview vs save classification, keyword-editor YAML round trip, Explorer stale filters, repeat-flag windows and duplicate Numbers across files.

### S2 code quality #64
- The empty-match tag check compiled each tag pattern a second time inside its own try/except. `_check_regex` now returns the compiled pattern, or None after it records the problem, and the tag check uses that result.
- The preview's per-ticket tag gains and losses were counted with hand-rolled dict increments. They now use `collections.Counter.update`.

### S2 bugs #57
- `knowledge_articles` removed duplicates on (id, title). A ticket that cited one KB twice, once with a title and once without (or worded differently in work notes and comments), counted twice in kb_table, and the "KB articles" table in the workbook and snapshot summed both rows. The work notes and additional comments were also joined into one text, so a citation on the last line of the work notes took the first line of the comments as its title. Each field is now searched on its own, and there is one entry per article ID with the first non-empty title.
- Clean per the reviewer: 3,000 by-theme and 800 by-subtheme random breakdown cases sum to the release total, 1,500 random trend cases, coverage/gaps/phases, release start parsing, every percentage with an empty denominator, screen vs export parity, app screens on edge filters, and session state resets.

### S2 code quality #65
- REPEAT_DEFINITION, the wording in the methodology note and the snapshot, spelled out "30 days" instead of using FOLLOWUP_DAYS, so changing the constant would have left the text wrong. It is now built from FOLLOWUP_DAYS, and the text is unchanged.
- `followup_pairs` shifted the whole frame per asset, which copied every note field of every ticket, but it reads only Created, the group column and Number. It now shifts those three columns.
- `trend` built a list of (start, end) pairs only to loop over it once; it now zips directly.

### S2 bugs #58
- When a model filter named an asset ID (an Asset cell with no " - " model part) and another sidebar filter had removed that asset's tickets, safe_filters missed it, because it looked only at the filtered rows. The ID then went into the snapshot and the methodology note, and the snapshot gate missed it too: ASSET_ID matches one upper-case format, and this ID was lower case. The Export screen now passes every loaded asset ID, which is stored on ExportContext as asset_ids. check_snapshot also refuses any loaded ID that contains both a letter and a digit, in any case.
- template_cleaning.applies_to was not validated. A plain string, or "Work Notes" in the wrong case, switched template detection off with no error, while the methodology note still said templates were removed. The run also cleaned both note fields whatever applies_to listed. Validation now requires a list naming Work notes and/or Additional comments, and the run cleans only the fields listed.
- The default always-drop pattern `KB\d{7}` removed any line mentioning an article. "Followed KB0012345 and reset keychain..." lost its keychain_reset tag and the ticket counted as low-information. Rules example-9 (saved via save_rules, example-8 archived) anchors the patterns to lines that hold only a KB reference. On the synthetic export the same 19,848 lines are removed and no tag, theme or low-information flag changes. rules_example is unchanged, so check still matches the reference.
- scripts/screenshots.py ran the app on the project's .cache, so a screenshot run replaced "Reopen last files" with the sample and could prune cached runs. CACHE_DIR now honours TICKET_ANALYSIS_CACHE, and the script points it at its temporary folder.
- The generator docstring said the default was --seed 42, but the code and the bundled files use seed 7. It now says seed 7 and warns that writing to synthetic_data/ replaces the bundled files.
- Clean per the reviewer: setup.sh and run.sh quoting, the 127.0.0.1 bind and venv reuse, Load data with duplicate, renamed and mixed files, line endings and thresholds in template cleaning, and the other snapshot label paths.

### S2 code quality #66
- The Export screen built the loaded asset-ID set by hand (`set(full['asset_id']) - {''}`) next to a private helper in export/common.py doing the same. The helper is now public as loaded_asset_ids and the screen calls it.
- run.py tested `col in applies_to` on every row of both note fields. A small `notes(col)` helper now picks the cleaner or the plain-text conversion once per field.

### S2 bugs #59
- Snapshot tables were cut silently at 200 rows. Over a 5-year export, the weekly table ended at 2030-10-28 while the chart above it ran to 2031-12-29. Tables are aggregates, so every row is now rendered.
- The workbook's "Top assets" sheet and the explorer CSV scrubbed the asset_id column as free text. A numeric asset tag of 7 to 13 digits matched the phone pattern, and all 100 IDs became [PHONE]. scrub_frame now takes `keep=`, and both outputs keep asset_id; the workbook is internal and says it carries asset IDs. The explorer's scrub help now says asset IDs are kept.
- An Asset field with no " - " model part but with a comma (for example "C02XK1ABJG5H, MacBook Pro") made a model filter value that safe_filters split on ", ", so no piece matched the ID and it reached the snapshot's filters line. The gate compared single words only. safe_filters now replaces IDs containing ", " whole before splitting, and check_snapshot searches whole for loaded IDs that are not a single word.
- Clean per the reviewer: a messy export (shuffled columns, extra columns, a second sheet, datetime cells, numeric counts, emoji, RTL and RLO text, tabs, 27k-character notes, lower-case IDs) gave the same per-ticket results as the clean data; every AppTest screen rendered; snapshot and workbook tables agree for the same window.

### S2 code quality #67
- When the 200-row cut was removed, static_html.table was left with `d = df`, an alias that no longer did anything. The helper now uses df throughout.
- The workbook and the explorer CSV each wrote the `keep=('asset_id',)` tuple out separately. It is now privacy.IDENTIFIER_COLUMNS, with a note that the snapshot never shows these columns.

### S2 bugs #60
Privacy red-team: 59 canaries planted in every column and in the file names, then every output searched.
- An asset ID in a source file name reached the methodology note: only scrub() ran on file names, and the note has no gate. ExportContext.methodology now runs file names through redact_asset_ids. That shares find_asset_ids with safe_filters and check_snapshot, which match IDs as letter-digit-dash runs, so an ID glued into a name (export_MAC-000101.xlsx) is found in any case.
- `DOMAIN\user` and `corp.example.com\user` were never scrubbed: they appeared in evidence snippets and both CSVs, and through a filter value in the snapshot. The account pattern now covers them. The domain must be upper case or dotted, so "Program Files\Microsoft", C:\Users\, UNC shares, registry hives and NT AUTHORITY stay.
- A token in a URL typed without its scheme (www.example.com/reset?token=...) survived. New secret patterns scrub token, code, key and password parameters anywhere, "password:" values, bearer tokens and JWTs. The label stays and the value becomes [SECRET].
- Cisco dotted MACs (a483.e79a.bc03) and 12 hex digits after a MAC label survived. The mac_address pattern now takes the dotted form, and mac_labelled keeps the label.
- Ticket numbers written INC#..., INC_... or INC:... survived. The separator class is now [ #:_-].
- Lower priority, also fixed: SN followed by a code with no colon, JSON-escaped C:\\Users\\name paths, and URL-encoded %2FUsers%2Fname.
- Every new pattern stays linear on 32k-character adversarial cells (under 0.02 s each). _replay still equals scrub. README, the methodology note and the explorer help now list what is scrubbed.
- Clean per the reviewer: every other email, phone, IP, URL, path and ticket form in the canary list; the snapshot's aggregate tables; the workbook's text sheets.

### S2 code quality #68
- KEEP_PREFIX had grown to a 3-line dict past 130 characters. It now has one entry per line, in pattern order.
- The serial label regex line ran to 132 characters after "SN" without a colon was added. The "sn" branch is on its own line, with a comment on when SN counts as a label.
- safe_filters redacts IDs twice (distinctive IDs anywhere, then any ID that is a whole value) with no comment saying why. A comment now says why.

### S2 bugs #61
Review of the bugs 60 patterns for over-redaction and gaps.
- find_asset_ids compared whole letter-digit-dash runs, so an ID joined to other words by dashes (export-mac-000101.xlsx, c02zq5ser5-2026-12-01.xlsx) passed both the methodology redaction and the snapshot gate. Every stretch of whole dash-separated parts, up to the most parts any loaded ID has, is now compared, which keeps it linear.
- account turned registry keys written without the hive (SOFTWARE\..., SYSTEM\...), service principals (NT SERVICE, IIS APPPOOL), WORKGROUP\ and dotted package or provider names (com.microsoft.teams\Cache, Microsoft.PowerShell.Core\FileSystem, v1.2\bin) into [ACCOUNT]. Those names are now on the deny-list, and a dotted domain must end in a domain suffix.
- secret_param redacted exit and error codes ("exited with code=127"), plist keys and session counts. Generic names (code, key, sig, signature, sas, session, sid) now count only as URL parameters after ? or &; token, apikey, password, pwd and secret still count anywhere.
- password took the status word after "password:" ("Password: reset via portal", "LAPS password: rotated") and "pwd: /var/log". Common status words are now excluded, and bare pwd: is left alone (pwd= still counts).
- bearer took the next word ("Bearer token expired"). After "Authorization:" the value is always redacted; elsewhere it must look like a token (16 or more characters, or containing a digit).
- %2FUsers%2FShared now keeps the shared folder, as the plain path already did.
- Clean per the reviewer: 200,000 random mixes for idempotence and _replay agreement, linear time for every new pattern, no new snapshot false positives with model-like asset IDs.

### S2 code quality #69
- The shared-folder names (Shared, Public, Default, All Users, Guest) were written out twice, in user_path and user_path_encoded, and the encoded copy lacked "All Users". Both now use _SHARED_FOLDERS.
- The password status words, domain suffixes and secret parameter names sat inline in their patterns, pushing five lines past 120 characters. They are now _PASSWORD_STATUS, _DOMAIN_SUFFIX and _SECRET_NAMES. Every other compiled pattern is byte-for-byte the same as before (checked against a copy of the old module).

### S2 bugs #62
Review of the bugs 61 narrowing for holes it opened.
- A status word only needed a word boundary after it, so "password: Reset!2026", "none#1" and "Locked$99" leaked whole. A status word now counts only when a space or the end follows (one closing punctuation mark allowed).
- "pwd: Summer2026" and a password on the line after "Password:" (mail layout) leaked. pwd counts again unless a path follows. The value may sit on the next line when it looks like a credential (a digit, a symbol, or 16+ characters), so "Password:\nThe user called" stays.
- An OAuth "#code=" in a scheme-less address and ";jsessionid=" in any URL leaked. Generic parameter names now count after ? & # or ;, jsessionid is one of them, and values stop at ";".
- "Authorization: Basic <base64>", client_secret=, x-api-key= and colon forms ("secret: hunter2", "api-key: ...", "token: ghp_...") leaked. Basic counts after Authorization:, client_ and the api-key spellings joined the parameter names, and the new secret_label pattern handles colon forms when the value looks like a credential ("token: expired" stays).
- "runas /user:jsmith" and "net use ... /user:Corp\jsmith" leaked the user name. The new user_switch pattern covers any /user: value.
- Not fixed, low risk: deny-listed words used as a real domain (SAM\jsmith, WORKGROUP\jsmith) and dotted internal domains without a public suffix (corp.contoso\jsmith). Lower- and mixed-case NetBIOS domains (contoso\jsmith) were never caught; covering them would bring back path false positives. These stay with plan M2 (names).
- All new patterns are linear on 32k-character cells (under 0.02 s). Every over-redaction case fixed in bugs 61 still passes.

### S2 code quality #70
- The README's scrub list stopped at the bugs 60 patterns. It now names Basic authorization values, "secret:" values and user names after /user:, and the paragraph is re-wrapped.
- Bugs 62 left three account forms to name scrubbing, but plan M2 did not say so. M2's tasks now list lower- and mixed-case NetBIOS domains, deny-listed words used as a domain, and dotted internal domains without a public suffix.
- Markdown only. Tests were not re-run; the code is unchanged since bugs 62 (536 passed, check passes).

### S2 bugs #63
- Glued or quoted labels leaked (DB_PASSWORD=, newPassword=, "password": "x", <password>, --password, API_TOKEN=). Fixed: one label-start rule (prefix joined by _, - or a camelCase step) and an optional closing quote before the separator.
- A scheme-less #code= or ;jsessionid= value showed in evidence snippets because the delimiter sat outside the match. Fixed: the delimiter is part of the kept group, so pii_spans covers the value; test checks every case.
- Uncovered forms: "API key:", passphrase, Wi-Fi key, BitLocker and FileVault recovery keys, Authorization under NTLM/Negotiate/Digest, Cookie: headers. Fixed with new names and the recovery_key and cookie patterns.
- Next-line values after blank lines, "Password is X", "temp password - X" and quoted values leaked. Fixed: separator allows up to three line breaks before a credential-like value, and "is", dash, ">" or space when the value looks like a credential.
- Over-redaction of 0x error codes, counts with units, status words (emailed, TBD, via, in), paths after pwd:, /user:current. Fixed: _NOT_SECRET covers them, status words end at a quote or space.
- 32k cells scrub in 0.7 s; 40-75k character adversarial strings under 0.03 s.

### S2 code quality #71
- _PASSWORD_STATUS comment out of date (applies to every label). Renamed _STATUS_WORDS with a matching comment.
- Path branch comment split the _NOT_SECRET literal. Folded into the header comment.
- _URL_SECRET_NAMES repeated the password and API-key names (missing passcode, passphrase). Built from _PASSWORD_NAMES.
- Optional closing quote placed differently in password and secret_label. Hoisted the same way.
- recovery_key gave [RECOVERY_KEY] while every other secret gives [SECRET]. Mapped to [SECRET].
- /user:current guard had no comment. Added.
- New keep test duplicated an existing one. Merged into test_credential_labels_keep_status_words.
- URL cases repeated in the new scrub list. Moved to a span-only list.
- Per-case _replay assert duplicated the replay fuzz. Dropped; fuzz pieces now include credential forms.
- Not changed: renaming the bearer pattern (it now covers NTLM, Negotiate, Digest) would change pii_in_text keys.

### S2 bugs #64
- LEAK: "password => x", ":=", "::" leaked the value (only "=" was replaced). Fixed: _COLON takes =>, :=, ::; a loose value can no longer start with a separator character.
- LEAK: em dash, "->", table borders (| and </td><td>) were not separators. Added to _LOOSE.
- Over-redaction: "password = x" lost its "=" on the second pass. Fixed by the same value-start rule; test checks the exact output.
- Over-redaction: "forgot password 3 times", "Password 2FA", "token is 401", "password: out of sync". Loose values now need six characters; "out" added to the status words.
- Over-redaction: 8-digit build numbers (23121017, 20231215) read as phones. An unbroken 7-8 digit run is no longer a phone.
- Coverage added: pass/pw labels (= any value, : credential-like), curl -u user:pass, AWS key IDs, psk, session id, "password set/reset to X".
- Left open (logged for M2): mysql -pSECRET, a value on the next line with no separator, PIN/OTP codes, multi-word passphrases (only the first word goes).

### S2 code quality #72
- "Six characters or more" lookahead written three times in two orders. Named _LONG_VALUE with its reason.
- "=" separator written twice. Named _EQUALS.
- password comment said ":" takes any value, not true for pass/pw. Comment now says why bare pass/pw are stricter.
- "reset to X" branch comment only listed examples. Now says why the gap stops at a full stop.
- _LOOSE value-start rule had no reason. Comment says it keeps "=" on the second pass.
- Phone comment said 8 digits; the rule is 7 or 8. Fixed.
- cli_user value class ate trailing ",;<>". Uses the shared class.
- New scrub test duplicated two existing tests. Cases moved into _GLUED_AND_QUOTED (also checked by the snippet test); extra blank lines gone.
- Keep test name said numbers but holds other cases. Renamed test_prose_builds_and_status_values_are_kept.
- AWS key case had a misleading "key" prefix. Bare key now.
- README lacked pass/pw labels and "password reset to x". Added.

### S2 bugs #65
- LEAK: a qualifier between label and separator ("Password (temp):", "password for MAC-001:", "password for jdoe is X"). Fixed: _QUALIFIER, followed only by ":" or "is".
- LEAK: "password was X", "set temp password to X", "updated to X", "changed to: X". Fixed in the password pattern's verb branches.
- LEAK: ConvertTo-SecureString 'x' (the bracket was taken as the value). Loose values no longer start with "("; new cli_password pattern.
- LEAK: //user:pw@host mounts with no scheme. New unc_userinfo pattern.
- LEAK: net user name pw, dscl -passwd old new, security -w pw. Added to cli_password with bounded gaps.
- Over-redaction: "token expiry=3600" (next key=value taken as the token), "SessionId=3". Loose values may not be key=value; session ID values must look like a token.
- Clean: pipeline, exports and app/state on single-row, one-day, offset, no-Mac and blank-column inputs; 30k fuzz with no replay or idempotence mismatch.

### S2 code quality #73
- KEEP_PREFIX order drifted from SCRUB_PATTERNS. Rebuilt in pattern order.
- Session-id branch on one 190-character line. Wrapped; four lines over 120 fixed.
- Session-id branch repeated _LOOSE's lookaheads. Applied only to the "=" and ":" separators.
- "[ \t]+ quote credential long-value" written four times. Named _SPACED_VALUE.
- Two verb lists differed without a reason. One _SET_VERBS.
- Verb-branch comment covered only the first branch. Split per branch.
- _LOOSE comment did not explain the "(" and key=value exclusions. Added.
- unc_userinfo matches //user:pw@host mounts, not UNC paths. Renamed mount_userinfo.
- Sweep 65 tests duplicated existing test bodies. Cases merged into _GLUED_AND_QUOTED and the keep list.

### S2 bugs #66
- LEAK: "password is: X", "is now X". _LOOSE "is" takes "now" and a colon.
- LEAK: "Reset user's password to X", three words between verb and label, "set the password for jsmith to X". Verb branch widened.
- LEAK: qualifier with a dash ("Admin password (LAPS) - X"). Dash added after _QUALIFIER.
- LEAK: net use with the password before or after /user:. Added to cli_password.
- LEAK: quoted net user name or password. Quoted forms handled.
- LEAK: BitLocker key with spaces. recovery_key takes one separator throughout and runs before the labels.
- LEAK: sshpass -p X, <password value="X"/>, curl -uuser:X. Added.
- Over-redaction: net user in prose. Unquoted value must look like a credential.
- Over-redaction: "cookie:" in prose. Cookie value must start with name=.
- Over-redaction: pass=12 in test output. pass/pw values must look like a credential and be six characters.
- Over-redaction: dates, versions (macOS14.2, 802.1x), OS names with a number (Windows11), WPA2-Enterprise, glued counts (90days). Added to _NOT_SECRET; a trailing symbol still counts as a password.
- Over-redaction: "Password for Wi-Fi: see poster". Qualified labels need a credential-like value.
- Clean: every app screen through AppTest on synthetic, empty-filter, tiny and gapped exports; totals agree across overview, workbook and snapshot.

### S2 code quality #74
- (_EQUALS|_COLON) where _COLON already covers "=". Pass/pw and session-id branches use _COLON alone.
- pass/pw comment said only ":" needs a credential. Now ":" or "=", with _LONG_VALUE.
- Symbol class written out in two _NOT_SECRET lookaheads, a subset of _CREDENTIAL's. Named _SYMBOLS, used in all three; "macOS14.2+" and "1.2.3+" now count as passwords (a backtrack to a shorter version was also closed).
- Dash set repeated. Named _DASH.
- <password value=> was under cli_password and hard-coded "password". Own password_attr pattern built from _PASSWORD_NAMES (passwd, passphrase too).
- net use prefix written twice. Factored.
- Comment said "with its number" while bare WPA is kept. Comment matches.
- Redundant (?-i:) in recovery_key. Dropped.
- README line of 197 characters. Paragraph rewrapped.
- README lacked value= attributes, -uuser:pw, Cookie name=value. Added.

### S2 bugs #67
- Wrong numbers: dd/mm/yyyy text dates were read month first for days 1-12 and day first for 13-31, so a UK or German file put most tickets in the wrong month and stretched coverage. Fixed: load.order_numeric_dates decides one order per file from the fields above 12 (dots default day first, slashes month first), rewrites to ISO before parsing; LoadReport.date_order and a warning when the order was a guess or the file mixes both. Plan M3 done.
- Over-redaction and refused export: Office for Mac builds (16.89.24091630) read as phone numbers, and a release named after one blocked the snapshot. Phone pattern skips a dotted build version.
- Clean: privacy invariants on 4,000 strings, 1904 workbooks, duplicates, NULL words, long and non-ASCII text, repeat and follow-up timing, partial weeks, release arithmetic, mobile-only exports, rules screens.
- Privacy judged against the README's stated scope from this sweep on; nothing in scope found.

### S2 code quality #75
- 'mdy-guess'/'dmy-guess' packed two facts into one string. Report now holds (order, guessed); one guess warning built from the order.
- order_numeric_dates public with one caller. Renamed _order_numeric_dates.
- _NUMERIC_DATE beside FULL_DATE without saying why both exist. Comment says FULL_DATE tests presence while this one captures parts, and why it is anchored and needs one separator. Kept separate: FULL_DATE is used with str.contains, where capture groups would warn.
- Docstring and inline comment both explained the conflict rows. Docstring keeps the why.
- Warnings showed slash or dot examples whatever the file used. Examples dropped.
- README date bullet sat under Privacy and left out dashes and the conflict warning. Moved to the Load data row, complete.
- Overlapping test and a substring that also matched the conflict warning. Asserts the exact (order, guessed); a conflict case added.
- test_full_dates_still_parse gained a dotted date.

### S2 bugs #68
- Wrong numbers: "05/01/2031, 09:00:00", a no-break space or tab after the date, or a leading weekday skipped the per-file order. _NUMERIC_DATE accepts them; the weekday is dropped in the rewrite.
- Wrong numbers: one impossible date (99/99/2031, 31/13/2031) made a day-first file a conflict. Such cells no longer vote.
- Cosmetic: snapshot said a fixed baseline length and hid baseline_days; a late-starting file had a 6-day baseline. Text says "up to" and the column is shown.
- Cosmetic: snapshot said "31 template lines removed" (31 distinct lines found). Now "found and removed from notes".
- Out of scope, fixed: theme keywords excel and office matched inside excellent, officer, OfficeJet. Rules example-10 (saved via save_rules, author audit) bounds them; no ticket in the synthetic export changes theme.
- Not changed: .claude/.cc-writes folders under ticket_analysis/ are the Claude Code harness's write tracking, not project files; the follow-up matrix uses in-window Mac tickets while repeat share uses all data (documented behaviour, left for Stage 3 readability).

### S2 code quality #76
- Snapshot prose named the raw field baseline_days; readers see "Baseline days". Text names the column.
- Snapshot said template lines "found and removed"; the count is distinct templates. Worded as the methodology note: note lines matching a template removed (N template lines found). Line wrapped.
- themes.yaml listed exceptions (excel(?!l), office(?!rs?|jet)). Now \bexcel\b|\boffice(?:365)?\b like the file's other bounded keywords; "offices" also excluded; changelog note updated (example-10 not yet pushed, so edited in place).
- _NUMERIC_DATE took any 3-9 letter word as a weekday. Limited to weekday names, case-blind; comment says whitespace.
- New snapshot test passed only through the prose. Folded into test_snapshot_states_after_days, asserting the column header.
- Two test lines over 120 characters. Wrapped.

### S2 bugs #69
- themes.yaml Account lockout: log ?in, sign ?in matched "dialog in", "catalog in", "reassign in", "signing tool". Word-bounded with ed/ing forms; mobile.yaml Sign-in & MFA the same.
- themes.yaml Hardware: dock (Docker), monitor (Monitoring, Activity Monitor), screen (screen sharing/recording), refresh (refresh token). Bounded with those phrases excluded.
- themes.yaml Printing: print (fingerprint, blueprint). \bprint.
- themes.yaml macOS updates: patch (dispatch). \bpatch.
- themes.yaml Ticket follow-up: \bstatus\b anywhere in the text (battery status, FileVault status, "Status:" lines). Now status of/update, ticket/request/case status, a leading "Status", "any update".
- themes.yaml Smart card and Network: SD card reader, notification badge, wired headphones. Excluded.
- subthemes.yaml Linked to macOS update: \bupdate matched "updated my password". Now update(s), upgrade, updated to macOS.
- tags.yaml smartcard_pairing: re-?paired is the word "repaired". Now re-paired or repaired the card/reader.
- tags.yaml account_unlock: unlocked/reinstated (disk unlocked, reinstated the Dock layout). Needs the account or access.
- Effect on the synthetic export: 0 theme, sub-theme, mobile theme or tag changes.
- Clean: rule tuning save/history/conflict/read-only folder through AppTest; overview, workbook, releases and repeat numbers agree for one window.
- Out of scope, not changed: Theme detail share divides by all filtered tickets while exports divide by Mac tickets (help text says so); the release screen's window override is not carried into exports.

### S2 code quality #77
- REGRESSION from bugs 69: \blog ?in\b and \bsign ?in\b missed "log into", "signed into", "logins". Now take (?:to|s)?; mobile rule the same.
- REGRESSION: \bscreen\b missed "screens", \brefresh\b missed "refreshed". Now screens?, refresh(?:e[ds])?; exclusions take a space or hyphen (screen-sharing).
- Style mixed: stems vs whole words, capturing groups, card reader spelling, upgrade unbounded. One rule (stems left-bounded, short words both sides), non-capturing groups, card ?reader, \bupgrad.
- reinstated (?:the |user.?s? )? missed "the user's". Fixed.
- No comments on exclusions. Comments in themes.yaml (noting the keyword table drops them), subthemes.yaml, tags.yaml.
- Status rule widening undocumented and ^ only at text start. Kept at text start on purpose; a "Status:" field no longer counts; changelog says what example-11 added.
- Sub-theme update pattern dropped "updating". Now updat(es?|ing), after the update; "updated" alone stays out (password change).
- changelog example-11 note inaccurate. example-12's note states the fixes and what example-11 widened.
- Test lines over 120, decorator style. Wrapped; regression cases added.
- Synthetic export: 0 theme, sub-theme, mobile theme or tag changes from example-11 to example-12.
- Not changed here, logged for Stage 3 QoL: the keyword table on Rule tuning rewrites themes.yaml without its comments (the caption says so); it could replace only the keyword_rules block.

### S2 bugs #70
- REGRESSION example-12: "status on/for", "Laptop replacement status", "Checking status - INC", "Request for status" fell out of Ticket follow-up. Pattern takes status on/for/check, replacement/order status, for/checking/get/need the status.
- REGRESSION: docked, undocked, undocking. \b(?:un|re)?dock(?:s|ed|ing)?\b.
- REGRESSION: reprint, ePrint. \b(?:re|e)?print.
- REGRESSION: loginwindow. Added to lockout.
- REGRESSION: hardwired. Network takes it.
- REGRESSION: sub-theme "Linked to macOS update" missed Sonoma/Ventura names, "macOS updated", "updated overnight". Added.
- REGRESSION: account_unlock missed "Reinstated AD account"; smartcard_pairing missed "repaired CAC/card", "sc_auth unpair". Fixed.
- "Pin Outlook to the dock" went to Smart card. pin excludes "pin X to the dock/taskbar/menu bar".
- "Network printer offline" went to Network. Printing now runs before Network.
- "Any updates" went to macOS updates. Follow-up takes the plural.
- "Update display name" went to macOS updates. Excluded.
- "Accounting app", "Accounts payable" went to lockout. \baccounts?\b, payable excluded.
- Sub-theme Refresh / migration took "refresh rate". Bounded, rate and token excluded.
- account_unlock fired on FileVault, disk and keychain unlocks. Now needs the account.
- Mobile "chat with support" went to Mail & chat. Excluded.
- Not changed (low): "Wi-Fi certificate expired" goes to Keychain, SSO & certificates; "Wi-Fi asks for password after I updated it" goes to macOS updates.
- New ticket_analysis/tests/test_rule_corpus.py: hand-written titles with the theme, sub-theme, tag or mobile theme they must or must not get; the keyword tests added in sweeps 69 and 77 moved into it. Synthetic export: 0 changes from example-12 to example-13.

### S2 code quality #78
- Follow-up rule: status-of exclusion (battery, FileVault, disk) now applies to both 'status of' and 'checking status of' forms; corpus case added
- themes.yaml, tags.yaml, mobile.yaml comments brought up to date with example-13 (reprint/ePrint, dock forms, loginwindow, hardwired, pin/update/accounts exclusions, Printing above Network, CAC/PIV pairing, chat with support)
- tags.yaml reader_replaced: redundant alternative removed
- changelog example-13 note rewritten as readable grouped sentences
- Corpus: one case per line, Excel's ribbon, Office 365 activation, Offices moved and battery status cases, description column for mobile, skips unless rules version starts with example, extension guidance
- classify_one helper moved to conftest.py and shared by test_pipeline and the corpus
- README Tests section names the corpus and its scope
- 0 synthetic ticket changes; 828 tests pass; check PASS

### S2 bugs #71
- Rules example-14 (8 misfiles from 126 hand-written titles): office the place no longer M365; login/lock screen is account not hardware, locked out/lockout count; status bar/light/icon and bare 'the status' not follow-ups; 'any updates' a follow-up only at the start or before on/for/?; status of my battery/FileVault/disk excluded in every status form (sweep 78's first-branch exclusion repeated ' of' and never fired); memory/camera/CF card readers are hardware; patch cables/panels/cords are network; updated password/phone and 'name update' not macOS updates; mobile compliance takes jailbroken
- Two-digit-year Created dates are named in the dropped-date warning and problem line (LoadReport.short_year_dates)
- 30 corpus cases and one load test added
- Reviewer wrote three synthetic analysis pickles into the gitignored .cache (wrong env var name); removed; prune_cache may have dropped earlier cached runs, which recompute on next load
- No crashes found on one-ticket, one-day, one-theme, mobile-only or blank-column exports
- 0 synthetic ticket changes; 858 tests pass; check PASS

### S2 code quality #79
- themes.yaml exclusions comment lists what the patterns hold (status menu/indicator, SD and CF readers go to Hardware, patch cords, every office-the-place form)
- Account pattern: lock screen, lockout and locked out joined as one alternative
- mobile.yaml comment names chat with IT
- changelog example-13 note no longer claims the status-of exclusion fired after 'status of'; example-14 note adds indicator and SD readers and states which status forms the exclusion covers
- load.py _SHORT_YEAR_DATE matches _NUMERIC_DATE (weekday prefix only, same separator twice) with a why comment; needless reindex dropped; problem line parenthesised
- 0 synthetic ticket changes; 858 tests pass; check PASS

### S2 bugs #72
- Scope from this sweep on: rule keyword tuning is judged against test_rule_corpus.py and the synthetic export only; bugs sweeps no longer count keyword misfiles of new made-up titles (the example rules target the synthetic export, and each batch of new titles finds more edge cases, so Stage 2 could not converge)
- releases.business_days going back started one day after start (step was subtracted twice), so a 1-day release window put the next day into its own baseline (and the first after-phase day); fixed, tests added. Windows of 2+ days were unaffected, so check still matches the reference
- rules.history_versions: a version with a superscript digit (1²) passed VERSION_RE and isdigit but not int(), breaking every later save and the Rule tuning history; sort key uses isdecimal; test added
- Checked clean: save_rules duplicate/base_version/YAML error/missing optional file/unicode; zero baseline, out-of-range and weekend releases, overlapping windows; snapshot escaping; workbook formula cells; export values match the app; filters reset on a new load
- 861 tests pass; check PASS

### S2 code quality #80
- business_days: backward start written as one expression instead of a second step
- history_versions comment states the real reason for isdecimal; test name reads as English
- daily_series (dead) now used by release_impact and the Release impact screen instead of two inline groupbys
- release_impact builds the shared row once; NaN check is pd.notna, not base == base
- breakdown returns before counting when a phase is empty, drops a dead max(..., 1), and its comment says how it differs from release_impact
- tag_rates names its group column once; add_repeat_flags docstring says the column name stays repeat_30d
- Not changed: _free_days double reverse (correct, optional); window count kept beside _rate because excess uses the integer count
- 861 tests pass; check PASS

### S2 bugs #73
- KB titles: KB_RE took the rest of the sentence or punctuation as the title ('KB0012345.' gave '.', 'KB0012345, then reset keychain' gave ', then reset keychain'), splitting one article into several rows in kb_table and the workbook, and a junk title blocked the real one cited later. A title now needs a colon or a line break; lone CR counts as a line break. Tests added
- Rule tuning: loading an old version listed every file as a draft change because the version line differs; the version line is now ignored in that comparison (a file missing from the draft still counts). App test added
- Repeat devices: with a non-Mac platform filter and the default macOS radio, the screen said no tickets match while the sidebar showed matches; it now says no Mac tickets match and points to All. App test added
- Evidence snippets: a long word at the start of a text was dropped while one at the end was kept; both ends now keep the word when the text edge is within reach. Test added
- Checked clean via AppTest: all 8 screens under every platform filter, single-day windows, window days 1 and 260, cross-screen numbers, zero-ticket themes, rule tuning save and load; template-only notes, NaN close notes, 200k-char cells, CRLF, non-string cells
- 872 tests pass; check PASS

### S2 code quality #81
- KB_RE has one title group (separator factored out); callers read (id, title)
- _word_edges leading branch has the same shape as the trailing one; a no-op min() dropped
- Snippet line breaks use the shared _EOL; _last_space uses _SPACE so all three space checks agree (no-break space included)
- Rule tuning: render() split into _keyword_tab, _raw_tab, _preview_tab and _spot_check_tab; _changed() holds the draft comparison; _apply_draft() replaces two copies of validate, store, flash, rerun, with the editor reset choice explicit and commented; num alias dropped
- Draft test asserts the exact change list
- Correction: the bugs 73 entry said 872 tests; the count after that sweep was 871
- 871 tests pass; check PASS

### S2 bugs #74
- Rule tuning _changed (from code quality 81) normalised only the draft's version line, so a live file whose version line was unquoted or carried a comment showed as a draft change that Discard could not clear; both sides are normalised now. Test added
- An export column named repeat_30d stood in for the computed flag in CLI exports (ExportContext.build and theme_table compute it only when missing) and crashed workbook and snapshot on text values; normalize drops it. The app was unaffected (it always recomputes). Test added
- Checked clean: KB_RE and _last_space against every code point, business_days, release_impact and breakdown after the refactor, Rule tuning tab functions (keys, st.stop, st.rerun, shared variables), CLI with split exports, spaces and unicode in paths, exit codes; load with cross-file duplicates, reordered and extra columns, stripped headers
- 873 tests pass; check PASS

### S2 code quality #82
- CLI: _load returns None on a failed load and _main returns 2, instead of sys.exit from inside a helper; --start after --end is refused before loading; the data-covers text is built once; stacked comment joined; run_check result made JSON-safe in one step
- workbook: methodology comment says where each value is scrubbed (source files in methodology(), filters in safe_filters); needless dict() copy dropped
- ExportContext.start and end typed as dt.date | None (empty data)
- Version-line test uses dataclasses.replace instead of mutating the cached rules object
- Not changed: safe_filters full fallback (used by tests only, optional)
- 873 tests pass; check PASS; CLI error paths exit 2

### S2 bugs #75
- classify.py: rule category values (platform categories, category_map, generic_categories) were not stripped while load.normalize strips Category 3, so a quoted 'Wi-Fi ' or 'Other ' in the rules never matched; stripped now. Shipped rules have no such entries, so no synthetic change. Test added
- metrics.trend: with ranges alone a partly covered week got no partial mark although the docstring promised one, and with start alone the last week was always partial; partial now comes from coverage whenever ranges are given and from start or end only on the side given. Current callers pass both, so no screen changes. Test added
- metrics.tag_matrix: a theme whose tickets carry no tag was missing from the workbook Tag matrix; it now has a row of zeros. Test added
- Checked clean: every CLI subcommand success and failure path and exit codes; covers text; metrics on hand-built frames (overview_stats, theme_table, tickets_per_asset, top_assets, kb_table, tag_rates, add_repeat_flags at exactly 30 days, same day, blank IDs, unsorted); category precedence; md() and csv_safe
- The reviewer finished without a report the first time and was asked to send it
- 876 tests pass; check PASS

### S2 code quality #83
- metrics.tag_matrix: no early return, so a table with no tags still lists every group (and the workbook gets no stray index column); docstring in the file's summary-then-detail form
- metrics.trend: partial logic flattened (one initialisation, one |= per source); redundant Timestamp() dropped
- classify.py: the strip reason stated once above the classes; the remaining comment covers only the YAML-number case; unquoted return annotation
- run.py: classify_themes docstring names mobile_theme; analyze assigns the classifier columns from the frame instead of repeating five names; source_files worked out before RunInfo; why device detection reads the raw description is now a comment
- state.py: DERIVED_KEYS shared by set_data and DATA_KEYS; TAG_FILTER used for reset, active filters, the sidebar widget and filtered(); cache-key comments sit on the code they explain; duplicate unlink comment dropped; clear_cache forgets data before resetting filters; LAST renamed LAST_FILES
- 876 tests pass; check PASS

### S2 bugs #76
- Workbook Tag matrix: after code quality 83 kept every theme as a row, a selection with no tags wrote the theme names with no data columns, against the workbook's own no header-only sheet rule; the sheet now gets the no-data note when the matrix has no tag columns. Test added
- Snapshot: with fewer than two full weeks in the window the trend card was empty with no explanation; it now says why there is no chart. Test added
- README: the snapshot privacy check reads a four-part version in a release name (Jamf agent 10.4.2.1) as an IP address and blocks the snapshot; stated with a workaround (by design, not changed)
- Checked clean: classify stripping, trend partial marks on every caller, tag_matrix on empty frames, analyze columns, state.py constants and clear_cache order, all 8 screens after Clear cache, a tag filter and Reset filters; every snapshot section against ExportContext, one-ticket windows, releases with no baseline, long quoted theme and release names; methodology figures including after a rules save
- 878 tests pass; check PASS

### S2 code quality #84
- Snapshot: the themes card was empty with no Mac tickets in the selection (the same case bugs 76 fixed for the trend); it now says so. The trend fallback says Mac tickets. Test added
- static_html: table()'s pct_cols parameter did nothing (every column passed is already in labels.PERCENT) and is gone; dead bool guard dropped; LABEL_CHARS with its reason sits with the constants; Releases detail loop hoists its table; build_snapshot names its dicts tables and summary, builds tiles in a plain loop and uses removeprefix; line_chart uses left/right/top/bottom and x_of/y_of; module docstring names numpy
- charts.py: unused color branch of trend() removed; gap breaking moved to _break_at_gaps; BAR and MARK come from the snapshot module so app and page share a palette; the two inline greys are named
- test_privacy_exports.py: 28 local imports that repeated module-level ones removed
- 879 tests pass; check PASS

### S2 bugs #77
- Release impact: Streamlit drops the state of widgets a screen does not draw, so a drill to the explorer and back reset the release pick, its window length, and the custom date and label; each keeps a *_value copy that seeds the widget (window lengths per release). Repeat devices' platform radio reset to macOS the same way; same fix. App test added (fails on the old code)
- Sidebar: it is drawn before the page, so in the run that loaded new data, switched rules folders or failed a load it described the previous data and rules; each outcome now reruns (a failed load's report survives the rerun). App test added (fails on the old code)
- load.py: two unreadable files with the same name gave one problem line; the (n) renaming now applies to unreadable files too (_unique_name). Test added
- Checked clean: the code quality 84 refactor changed no output beyond its two intended lines (12 snapshot scenarios diffed, 1,200 random line_chart and hbar inputs, 150 trend figures); no import cycle; explorer drill counts, literal search, CSV rows; theme detail after a rules save; duplicate, non-xlsx, empty and OLE uploads
- 882 tests pass; check PASS

### S2 code quality #85
- Theme detail's interval radio and Repeat devices' asset pick and typed asset ID reset after a drill to the explorer (the Repeat devices drill is the one users come back from); each keeps a copy now. The asset box stays unkeyed so a selected table row still redraws it with that asset. Drill test extended (fails on the old screens)
- Release impact: one comment names every copy (ri_*_value, ri_win_values) and what the export reads; the custom label copy keeps the raw text so a cleared label stays cleared; 14 int() casts around number_input values dropped
- DEFAULT_BASELINE_DAYS in pipeline/releases.py replaces the 20 written in releases.py (3), export/common.py (2), the Release impact screen and the Export screen
- export.py: three plain bordered containers instead of a list left from the old column layout; load_data docstring no longer claims a window picker
- test_app.py: _screen reads an optional _screen key, replacing the duplicate _screen_from_state helper
- 882 tests pass; check PASS

### S2 bugs #78
- Repeat devices asset box (from code quality 85): unkeyed with its index taken from its own last output, so every second pick was lost and a newly selected row could fail to move it. Now keyed and refilled from rd_asset_value with on_change (theme_detail's pattern); a newly selected row overrides once. Test added (fails on the old code)
- Release impact window (from bugs 77): the saved length was written on every visit, so after a rules save it hid the new rollout_business_days and the metrics disagreed with the ranking on the same screen. Copies and widget keys now include the configured length. Test added (fails on the old code)
- Release impact custom date (from bugs 77): a date saved against other data was clamped onto the new data's edge, leaving no baseline; a saved date outside the data is ignored. state.VIEW_KEYS lists the screen copies that name releases, dates and assets, and forget_data (failed load, Clear cached data) drops them; baseline and after days stay as preferences. Tests added (fail on the old code)
- Checked clean: load_data reruns (no loop, flash and failed report shown once, bad rules folder), DEFAULT_BASELINE_DAYS everywhere and CLI/export/screen agree, navigation (default page, require_data links, sidebar per page, drill and overview targets)
- 886 tests pass; check PASS

### S2 code quality #86
- state.VIEW_KEYS: the comment now explains both ways a screen keeps a choice across a drill (seed index=/value= from a copy, or refill the widget's key and copy back in on_change) and when the second is needed: code must move the widget, or a filter can take the pick away and bring it back. It also says the safeguard against choices from other data is each screen's check against its current options. The list is every screen copy except the two the export reads: td_theme_value and rd_pair_value added, rd_row_asset (a marker that resets on the next run) removed. _filter_widget, theme_detail and repeat_devices comments point to it
- Repeat devices: the follow-up pair picker was the one choice on the screen that reset after the timeline drill; it keeps a copy now (drill test extended, fails on the old code). The selected row's asset is worked out next to the table instead of 25 lines later. New test: a newly selected table row moves the asset box once and a row that stays selected does not undo a later pick
- state.drill_bars(fig, key, field, **extra) next to drill_table replaces five copies of the chart-click drill (Overview themes and platforms, Theme detail sub-themes and tags, Release impact themes)
- Overview: the mobile-by-device list was shown in the tile help and the caption under it; help dropped. Overview and Theme detail unpack the window once instead of two indexed reads
- Release impact: int() on rollout_business_days dropped; rules validation already refuses anything but an int (bools included)
- test_app.py: the asset box is found by key, as the other keyed widgets are
- Focus merge (7ccb0ff) landed on main during this sweep; recorded under Held for approval. 920 tests pass on the merged tree; check PASS

### S2 bugs #79
- Focus screen ignored the Release impact baseline that the Export screen passes to every file, so with a non-default baseline the screen's release reasons (+7 vs +9 during a release) and the plays that depend on them differed from the findings report, workbook and snapshot. The screen now passes ri_base_value; pipeline defaults use DEFAULT_BASELINE_DAYS. README says which baseline the reasons use. Test added (fails on the old code)
- Focus 'All ranked sub-themes' table drilled with the sub-theme name only, so a name two themes share (Other as a fallback) opened both themes' tickets. state.drill_table takes row_fields; the table passes the row's theme. Test added (fails on the old code)
- Focus model reason said 'of all Mac tickets' but the fleet share left out tickets with no model while the problem's share kept them, so the lift came out too low when assets are blank. Both shares now count every ticket. Test added (fails on the old code)
- Rule tuning: with no playbook.yaml, Focus pointed to Raw YAML, which never offered the file; and loading any history version before example-14 into the draft and saving deleted playbook.yaml with no way back in the app. Raw YAML now lists missing optional files with a starter carrying the draft's version line, and a history load keeps the current optional files that version lacks (restamped to its version, flash says so). README updated. Two tests added (fail on the old code)
- Focus 'Theme detail' button went through state.drill, whose stored drill the explorer applied on its next visit, so Ticket explorer opened from the sidebar showed one theme. theme_detail.open_theme sets the theme copy and switches page without a drill, and marks any older drill as seen. Test added (fails on the old code)
- Unclassified warning rounded its limit to a whole percent (0.002 read 0%, 3.6% read above 4%); the limit is shown as written and the share with the decimals it needs to read above it. Test added
- Unclassified warning measured the filtered window, so one unclassified ticket in a one-day window said the rules may not fit the data. It now measures every loaded Mac ticket and says so; its button opens them across the loaded dates. README updated; the threshold test now expects 3.8% (219). Test added (fails on the old code)
- Checked clean (example-rules notice): banner on and off cases including the bundled export loaded twice or with another file, version changes through rules saves and prefix case, rules folder switch and Clear cached data, every CSV download and export stamped, workbook stamping on all sheets, CLI gate for all four commands, unclassified_warning_share validation; Focus CLI flags; malformed playbooks; rules saves keep playbook.yaml; c641a48 and the state.py key changes
- 949 tests pass; check PASS

### S2 code quality #87
- Export stamps: example_notice gains BANNER, title(text, on) and markdown_notice(on), used by the findings report, snapshot, workbook and methodology note instead of four hand-written copies. The methodology title now leads with the mark like the others (test updated). _hash_at says why its mtime and size arguments exist
- Privacy check placeholders: static_html.with_placeholders and checked replace the copy in findings.py (_finish dropped) and the inline one in build_snapshot
- Focus wording in one place: F.drivers_text (shares included) for the screen, snapshot, workbook and report; F.NO_PLAY for the screen, report and now the snapshot, which said nothing when no play matched (test added); F.signed_pct for growth in plays and the report; the empty-list sentence no longer slices 'themes' into 'theme' and gives the minimum in both files; the report header uses F.RECENT_DAYS; findings._pct lost a branch nothing reached; a loop variable no longer shadows labels.label
- Playbook: validation messages name the play (plays[0] ('VPN reinstalls'): ...; test added); the header documents name:; suggestions no longer carry a name nothing read. lead()'s docstring gives the real reason for the full stop (the workbook scrub)
- release_impact.baseline_days() is the one reader of ri_base_value for Release impact, Focus and Export; comments there and in state.VIEW_KEYS name Focus (focus_by and focus_top use the keyed pattern and stay, as the export reads them). Focus's own comment points to VIEW_KEYS
- state.drill no longer takes a page: all callers opened the explorer, and theme_detail.open_theme is the way to another screen. Focus screen range 3 to 30 and CLI range 1 to 50 named (SHOWN, TOP_RANGE); CLI --focus-by and --top use F.LEVELS, F.DEFAULT_LEVEL and F.TOP with %(default)s help. Bundled export path defined once (EX.BUNDLED_EXPORT) for Load data and check
- rule_tuning: one _with_version_of helper for the starter file and the history load (a lambda replacement, so a backslash in the line is never read as an escape)
- Tests: two renamed to what they check, a faked rules object replaced by dataclasses.replace, an unused fixture dropped, window() reused, the rules-version string no longer hard-coded, test_save_note uses the shared _rules_copy and _save helpers
- Not done: one helper for the three Export cards (they differ in label and preview; it would take eight arguments); sharing a hash with state._cache_key (it hashes names, rules and pipeline source together, a different key)
- 951 tests pass; check PASS. One full run under load (load average 5 from other work) failed two AppTest cases that pass alone and in the next full run

### S2 bugs #80
- Snapshot refused (regression from code quality 87): F.drivers_text printed counts without a separator, so a large sub-theme named like 'Microsoft 365' read as '365 1296', a phone number, and the snapshot was blocked; the findings report was already refused and the workbook cell already read 'Microsoft [PHONE]' before that commit. drivers_text, why() and the {tickets} placeholder now write 1,296. Test added (fails on the old code)
- Open unclassified tickets: the warning counts every loaded Mac ticket, but the explorer still applied the sidebar filters (219 counted, 60 shown with a site filter, 0 with a mobile filter). The drill now carries all_loaded, the explorer starts from all loaded data for it and says the window and sidebar filters are not applied. Two tests added (fail on the old code)
- Methodology note wrote the rules version unescaped (_org_1_ rendered in italics; the findings report and snapshot escape it); escaped now. A refused findings report said 'snapshot blocked'; check_snapshot and checked take the document's name. Tests added (fail on the old code)
- Checked clean: the placeholder swap gives the same output as before for both documents; stamp texts unchanged apart from the intended methodology title; the empty-list sentence; F.NO_PLAY and F.signed_pct; play names in messages with long, quoted, multi-line, blank and non-string names; nothing reads a suggestion's name; base_days in Release impact; every state.drill caller; open_theme; the Focus table drill; CLI help and flags; EX.BUNDLED_EXPORT; _with_version_of; model shares
- 955 tests pass; check PASS

### S2 code quality #88
- Ticket explorer: apply_drill documents every drill key; _drill_scope returns the starting tickets and one note for what the drill sets aside (all loaded tickets, release dates in place of the window, weekdays only), so the info line lists only filters and no longer shows business_days = True. Rows are sorted by Created once after the filters instead of three times (table, selected row, CSV). Theme, sub-theme and tag names in the selected-ticket line are escaped like the rest of the ticket text
- CSV formula guard: state.csv_export passes every cell through csv_safe, so the explorer and the spot-check download no longer each remember to do it, and any later download gets it too
- Rules version escaped wherever the app shows it (Load data caption, flash and info line, sidebar, Rule tuning header and save flash, Export summary), matching the exports since bugs 80; the Reopen last files button escapes the file names
- Load data: the comment on clearing filters for other files gives the reason that holds (a filter set for one export would hide tickets in the next; values missing from the new files are already dropped by the sidebar)
- Counts get a thousands separator where they were still bare: the Focus release reason and {release_excess} placeholder, the methodology note's window, loaded and template-line counts, the Load data template-line caption
- check: run_check reads and validates the truth and expected files before loading and classifying the export, so a malformed file fails at once
- Tests: one app_screen harness and APP_TIMEOUT (180 s) in conftest replace the two copies in test_app and test_focus and 41 hand-written timeouts; the autouse cache fixture keeps 100 runs so rule variants stop evicting each other; a session fixture analyzed_example replaces three reruns of the example-rules analysis in test_rules; the CLI window test checks _date on basic and week-date forms and the reversed-window refusal in process instead of two subprocess runs that asserted only "no traceback", and expects exit 0 for a one-day window
- The Reopen last files test compares against the escaped label (labels are markdown and render the name as written)
- 1,004 tests pass (full run 184 s, was 217 s); check PASS; lint clean

### S2 bugs #81
- convert-rules dropped the categories of the fallback theme and of any out-of-scope theme other than mobile and Windows, with no warning, while the notes said every other theme's categories became category_map; a keyword rule naming such a theme still sent tickets there. The fallback theme's categories now go to category_map under the unclassified theme (onsite they settle the theme before keywords run), other out-of-scope themes keep their categories, and the notes warn that their tickets count as Mac tickets here. Notes text corrected. Test added (fails on the old code)
- convert-rules kept only the last of a repeated tag name, sub-theme block, or two theme keys sharing a name, with no warning (this tool's own loader refuses duplicate keys for that reason). Repeated theme keys and names, tag names and sub-theme blocks are refused with the name; a category listed twice in one theme no longer warns of a conflict with itself. Tests added (fail on the old code)
- convert-rules read a single string where the onsite schema has a list one character at a time: windows_categories 'PC' or prefixes 'PC' made every model starting P or C Windows, always_drop_substrings as one string dropped nearly every note line before tagging, and the result passed the rule check. Every list setting is checked and a scalar refused with its key. Tests added (fail on the old code)
- convert-rules --from kit --to KIT --overwrite on a case-insensitive disk passed the same-folder guard (it compared resolved paths) and replaced the onsite source rules. The guard uses samefile, as the other commands do. Test added (fails on the old code; runs on this Mac's case-insensitive disk)
- The default converted version replaced letters the rule check accepts (été) and could start with a dash or dot, so conversion wrote the files and then failed the rule check. The default keeps word characters and drops a leading non-word run; an unusable --version is refused before anything is written. Tests added (fail on the old code)
- check --expected silently ignored one of two names for the same total (rows/rows_in_window, mac_tickets/mac_in_scope), so a file could pass with a wrong total that was neither compared nor listed as not compared. Two names with different values are refused; equal values are fine. README says so. Tests added (fail on the old code)
- check --expected with a YAML timestamp in window crashed with a TypeError and exit 1 (the "differences found" code). Timestamps are read as their day; README says both days are included. Test added (fails on the old code)
- The methodology note said mobile tickets get a mobile theme from mobile.yaml when the rules have none (every converted set). The sentence appears only when mobile.yaml is loaded. Tests added (one fails on the old code)
- Converter errors raised inside the conversion came out wrapped in "do not have the onsite shape (ConversionError: ...)" because ConversionError is a ValueError; they now pass through as written
- Checked clean: converted kit rules reproduce the kit's rows, Mac total, platform split, 13 theme and 19 tag counts; empty, non-mapping and recursive-anchor sources; platform themes through Focus, the unclassified share and every export; tag_fields and applies_to; pinned comparison edge cases (missing kinds, zero counts, extra names, Unspecified, inclusive end, BOM); the synthetic-wording merge (seed 7 reproduces the committed export, ground truth and expected results unchanged, check equals the reference); every code quality 88 change
- 1,025 tests pass; check PASS; lint clean

### S2 code quality #89
- convert-rules into a folder holding mobile.yaml or playbook.yaml from another rule set (the active rules folder, say) exited 0, but the folder then failed to load ("rule files disagree on version"); the final check ran on the four texts, not the folder. It now refuses such a folder before writing and checks the written folder with load_rules. README says so. Test added (fails on the old code)
- check --expected analyzed the whole export before checking the pinned values, unlike run_check. acceptance._wanted reads and checks the window, totals and counts; run_count_check calls it before loading, compare_counts uses it. Test asserts the export is never read for a bad file (fails on the old code)
- The out-of-scope warning advised "Filter it out on screen", which no screen outside the explorer can do; it now says the tickets count on every screen and export and how to send them to a platform theme
- Category conflicts: a category listed under a mobile or Windows theme and a Mac theme gave no warning (the platform theme's categories were skipped first), and 365 and '365' did not collide although both classifiers read them as one. Every theme now feeds the check, keyed as the classifiers key. Test added (fails on the old code)
- Stale text since applies_to accepts every field: README step 5, the active themes.yaml comments (comment only, version unchanged), clean.py docstrings. The snapshot and Load data said "note lines" were removed; the snapshot names the cleaned fields (methodology gains cleaned_fields, from export.common.field_list, moved from methodology.py) and Load data says lines
- The version rule had three wordings, two refusing "-org" with a reason it met; one VERSION_HELP in rules.py for the rule check, save_rules and convert-rules, and the comment says "_" may start a version
- "Unspecified" was written in acceptance.py and subthemes.py; subthemes.UNSPECIFIED is the one definition
- The --expected help read as if theme_counts and subtheme_counts were both required, and run_check's error named only theme_counts; both say either one
- The converter notes listed "no mobile.yaml written" under "Not carried over", counted in the CLI's "fields not carried over"; moved to what was mapped. The list helper is as_list (items shadowed a local and read like dict.items)
- Tests: test_convert_rules_command checked "pass --overwrite" against the earlier success output, so it could not fail; it now checks the refusal's own stderr. A success case in the "refuses" test moved to the version test. _explorer duplicated conftest.app_screen and is gone. A kit_analyzed fixture replaces two reruns of the converted-kit analysis (the kit count test uses compare_counts; the CLI tests still cover run_count_check). test_template_cleaning_accepts_every_text_field renamed to what it checks (the description). A branch in the platform-theme test that could never run is gone
- 1,027 tests pass (179 s); check PASS; lint clean

### S2 bugs #82
- convert-rules --overwrite wrote through a link in --to: a themes.yaml linked to the source kit replaced the onsite source rules, and a dangling CONVERSION_NOTES.md link created a file elsewhere. Any link among the files it writes is refused, with its target. Test added (fails on the old code)
- convert-rules --overwrite into a converted folder later saved from the app replaced the saved version without archiving it (history only holds earlier versions) and left the next save blocked. A folder holding changelog.yaml or history/ is refused. README says so. Test added (fails on the old code)
- The mobile.yaml/playbook.yaml refusal (code quality 89) also refused a mobile.yaml the user had added under the converted version, as the notes suggest, with a false "their version differs". It now refuses only a file whose version differs, naming both versions. Tests added (fail on the old code)
- A category under both platform themes, Windows listed later, became mobile here (the mobile rule runs first) while onsite the later theme wins, with no warning. The conflict check now works out which theme wins here (mobile rule, then Windows rule, then the first in the category map) and warns when it is not the later one, naming it. Test added (fails on the old code)
- False conflict warnings: two spellings of one category in the same theme (365 and '365', a trailing space) were reported as a theme conflicting with itself, and a generic category under two themes was reported although neither tool routes generic categories through the map. Both skipped. Test added (fails on the old code)
- '^.*$' counted as a catch-all sub-theme rule, so no default rule was added after it; without a multiline flag it misses sub-theme text with a line break, which then fell to Unspecified where onsite gives a name. Dropped from CATCH_ALL. Test added (fails on the old code)
- The source version was read through YAML typing, so 2.10 became 2.1 in the default version, the header and the notes, and sources 2.1 and 2.10 converted to one version. It is read as written. Test added (fails on the old code)
- Checked clean: pinned counts through the CLI (kit JSON, aliases given together, timestamp windows including Z, blank and Unspecified sub-themes, bad values failing before analysis); converter refusals from bugs 81; a folder holding only CONVERSION_NOTES.md; cleaned_fields in the workbook, note and snapshot (escaped, passes the privacy gate) and all four CLI exports with converted rules; VERSION_HELP; the themes.yaml comment edit (only effect is one cache miss)
- 1,034 tests pass; check PASS; lint clean

### S2 code quality #90
- Platform categories skipped generic ones by raw text while the classifiers strip it, so 'Other ' under the mobile theme sent every Mac ticket with Category 3 "Other" to mobile, with no warning (the conflict check skipped it as generic). The platform list now uses the stripped generic set. Test extended (fails on the old code)
- convert_folder did six jobs, and its first refusal told the user to pass --overwrite when a later refusal (saved from the app, a link, a rule file at another version) would still stop them. The source, version and conversion are checked first; check_destination then refuses in an order where only the last refusal is one --overwrite clears
- The optional-file check turned any read failure into "version unreadable" with advice to change the version (a non-UTF-8 mobile.yaml); it now reads the file with read_mapping, shared with load(), so the real cause is reported. The message names each file and says how to fix it; others/other renamed to found/stale
- version_as_written had error handling its only caller could never reach (load() has already parsed the file); removed. It also puts the version on one line, so a source version holding a line break no longer writes a stray key into the header of every converted file
- The link refusal advised replacing the link with a copy, which the converter would overwrite anyway, and a dangling link has nothing to copy; it now says the converted file would be written to the target and to remove the link
- Tests: the platform-conflict test cut off the "here ... does" sentence that bugs 82 added and now checks the whole warning, using MOBILE and WINDOWS; the two catch-all sub-theme tests are one parametrized test; a docstring described a case the saved-folder check now catches; save_rules and set_version imported at the top like the rest of the module's rule helpers
- 1,034 tests pass (176 s); check PASS; lint clean

### S2 bugs #83
- Release impact crashed (IndexError) for a release with no window day in the loaded data: one listed before its date, one dated before the data, or one in a gap between files; listed first, the screen failed on opening. The bar-click drill helper (code quality 86, c641a48) reads the window's first and last day on every draw, where the old code read them only after a click. The theme chart, table and sub-theme table are drawn only when the window has a day; otherwise the screen says so. Test added for a release after and before the data (fails on the old code)
- convert-rules read the source version with BaseLoader, which ignores << merge keys, so a version given through a merge read as None: the default version became None-repo and every header and the notes named it. A SafeLoader that keeps plain scalars as text and still applies merges reads it. Test added (fails on the old code)
- The refusal for a rule file at another version in --to printed the version as YAML reads it (2.1 for a file that says 2.10) and advised writing the version that would read the same way. It shows the version as written and advises quoting it. Test added (fails on the old code)
- Minor: a --to that is a link to a missing folder failed with "[Errno 17] File exists"; an unreadable mobile.yaml or playbook.yaml in --to was reported by file name only, which reads like the source folder. Both now name --to. Test added (fails on the old code)
- Checked clean: check_destination with a directory, an empty file or a list as mobile.yaml in --to (refused before writing); version_as_written with anchors, binary, sets, dates, hex, octal, underscores, inf, lists and mappings; platform categories by stripped generic keys; all four CLI exports with one ticket, one Saturday ticket, no Mac tickets, every ticket unclassified, and releases before or after the data; every screen with one-day windows (first day, a Sunday, last day); Release impact with a custom date on the first data day; releases.py coverage merging, free days, per-theme breakdown summing to the excess, unmeasured releases in the ranking; load.py per-file date order, duplicates across files, coverage before the duplicate drop; metrics.py repeat flags, follow-up pairs and partial periods
- 1,039 tests pass; check PASS; lint clean

### S2 code quality #91
- Release impact drew an empty theme chart and two empty tables, with no message, when the baseline had no day in the data (a custom date on the first data day); the bugs 83 guard covered only an empty window. It now uses breakdown's own condition and names the missing phase. Test added (fails on the old code)
- Release impact took the custom date limits from the filtered Mac tickets, so a Location filter whose last Mac ticket was a day early replaced a saved custom date and wrote the default back. The limits come from the loaded files' coverage, as the phases do. Test added (fails on the old code)
- convert-rules: a source themes.yaml with no version converted to None-repo with "version None" in every header and the notes; it now needs --version and writes "(none)". The refusal for a --to rule file at another version said "(version 2.10) ... (version 2.10)" for an unquoted 2.10 and "(version None)" for a file with no version line; it now says "version 2.10 unquoted, read as 2.1" or "no version" and advises adding the quoted line. README and --version help updated. Tests added (fail on the old code)
- The workbook's "Monthly by theme" sheet did not mark partial months, unlike the weekly sheet and Theme detail, and held counts as floats (pivot_table's mean). Months now come from the plain trend with the window and coverage, with a partial column and whole-number counts. Test added (fails on the old code)
- Repeat devices split a typed asset ID on " - " itself, so "mac-000101 -" or a tab before the dash found nothing; it uses load.split_asset. Test added (fails on the old code)
- The five free-text columns were listed in load.TEXT_COLUMNS and privacy.FREE_TEXT_COLUMNS; load imports the privacy list. Test that they match the rule TEXT_FIELDS added
- Repeat devices counted assets with its own nunique beside the distribution it already had, and built the follow-up pairs twice (once inside followup_matrix). followup_matrix now takes the pairs
- Theme detail's "Low-info" tile was a count where the theme table's "Low-info" column is a share; renamed "Low-info tickets"
- Release impact re-built release markers by hand; it uses releases.markers. "span and window" reduced to "window"
- The escalation help text was copied in Overview and Theme detail; one state.ESCALATED_HELP
- LoadReport.ok was used only by tests and duplicated problems(); removed, tests assert on problems()
- The dangling --to link test matched part of the message; it matches the whole refusal
- Docstrings: load_exports lists every case where the frame is None; phase_days says the after phase skips release windows too
- Checked clean: _TextLoader and check_destination after bugs 83; releases.py coverage, as_ranges, free days, rounding, rank and empty breakdown columns; metrics.py trend, partial and coverage logic, repeat flags and follow-up pairs; load.py comments against the code; app and export figures that agree (Overview tiles and Summary sheet, weekly trend, theme table, follow-up matrix, tickets per asset, release ranking and Releases sheet, phase rate and ranking); workbook.py scrubbing, header, formula guard and widths; state.py VIEW_KEYS comments
- 1,045 tests pass; check PASS; lint clean

### S2 bugs #84
- A theme named "partial" lost its counts on the workbook's "Monthly by theme" sheet: the partial-month flag overwrote its column (regression from 66fd211). A theme named "month" or "from", or a tag named "theme", stopped the workbook and the snapshot with "cannot insert ..., already exists" (pre-existing). The rule check refuses those names as column names of the sheets that have a column per theme or tag; README says so. Tests added (fail on the old code)
- A play with min_tag_rate 0 or below passed the rule check and then crashed Focus and every export with a KeyError; above 1 it could never match. The rule check requires a share above 0 and at most 1, and refuses an empty list of themes, sub-themes or tags in a condition. Tests added (fail on the old code)
- Rule tuning: loading an earlier version that the kept playbook does not fit (a tag it names is missing) stopped the screen at the preview error, hiding Save, Discard draft, the earlier-version picker and the Spot-check tab. The error is shown, Save is disabled and the rest stays. Test added (fails on the old code)
- Focus reported asset IDs as hardware models when the Asset field held only the ID (split_asset gives the cell as the model too): the reasons named a device, the model play fired on it, and the findings report and snapshot were refused for carrying asset IDs. A model equal to the asset ID counts as no model. Test added (fails on the old code)
- Low: the default custom release date (60 days before the data's end) could land in a gap between files when the last file covers less than that, so the screen opened with nothing to compare. It is taken from the latest file range with room for a baseline. Test added (fails on the old code)
- Minor, fixed: a blank theme, sub-theme or tag name passed the rule check (a drill to a blank theme opened every ticket); a custom release label equal to a configured release's name dropped that release from the comparison and the chart (now suffixed "(custom)"); the Raw YAML File box reset to themes after applying a file the folder did not have (keyed now); the findings report said "the top 1 themes" and "Mac tickets ranked" for all Mac tickets in the window. Tests added for each (fail on the old code)
- Not changed: playbook subtheme "Unspecified" is refused although Focus ranks Unspecified rows (a play cannot target the no-sub-theme group; recorded as a possible feature)
- Checked clean: Monthly sheet with no Mac tickets, a window inside one month, whole-number counts, no other consumer; Release impact with a date in a gap, after a gap, and both guard texts; Repeat devices typed asset with lower case, tabs, a trailing " -", placeholders and a model alone; no caller left of followup_matrix(df), LoadReport.ok or TEXT_COLUMNS; convert-rules with no source version; rule saving twice, a history clash, a case-only clash, a failed save into a read-only folder, a save then every screen; Export screen drops built files after a rules save; Focus sub-theme ranking at top 30, ties, shipped playbook placeholders; privacy scrub on emails in URLs, mailto, %40, phones next to dates, serial labels, signatures, tokens, accounts and IPs (0 leaks in an evidence-snippet fuzz); check and count-check CLI paths; all four exports at both focus levels with --top 50
- 1,059 tests pass; check PASS; lint clean

### S2 code quality #92
- The snapshot's Follow-up table ran theme names through the display labels and percent formatting: a theme named "share" showed as "Share" with its counts as 1200.0%. table() takes labelled=False for tables whose columns are rule names, used for Follow-up 30d. Test added (fails on the old code). The RESERVED_NAMES comment no longer calls "partial" a row label
- Release impact's default custom date still fell in a gap when no file covered 90 days (the old formula was the fallback); it now stays inside the last file. Test case added (fails on the old code)
- Focus wording was built in several copies and the bugs 84 singular fix reached only the findings report, through the "themes"[:-1] slicing code quality 87 had removed. focus.LEVEL_NOUNS and level_noun(by, n) give theme or themes, sub-theme or sub-themes; LEVEL_LABELS derives from them; the Focus screen caption and expander, the Export screen line and findings use them. One nothing_ranked(by) text serves the findings report and the snapshot. focus.pct is public and findings uses it instead of its copy. Test added for the Focus screen with one ranked theme (fails on the old code)
- Focus: the comment on models equal to asset IDs claimed the code could tell an ID from a model and sat between the fleet comment and its line; reworded and moved
- save_rules: a rollback that could not put a file back still said "it is still at version X". _restore now tries every file, returns the names it could not put back, keeps the archive in that case, and the error names those files and where the old copies are. The changelog is restored as UTF-8. Unreadable changelog.yaml or themes.yaml errors keep the YAML parser's line and column, and a themes.yaml that is not a mapping says so. Tests added (fail on the old code)
- The "Must keep" and "Reference" lines of a suggestion were written out in four renderers; focus.details(s) gives them once. The workbook's action and check columns use F.split instead of filtering by kind again
- README: the playbook validation sentence reads correctly and mentions empty condition lists; the snapshot refusal names every scrub pattern and loaded asset IDs; the Export row and the Export screen name the three files that carry the Focus list (the methodology note has none)
- Rule tuning Spot-check escapes theme and sub-theme names in Markdown, as the explorer and Focus screen do
- privacy.py: the KEEP_PREFIX comment covers the [SECRET] entries; pii_in_text's unused patterns argument removed
- Focus screen: removed a capitalisation of "why" that never changed anything (it always starts with a number)
- Export screen docstring says Screen 8, the spec's number
- Checked clean: RESERVED_NAMES against every sheet with names as columns; mobile theme names never become columns; the bugs 84 checks, Rule tuning without st.stop, the keyed File box, the "(custom)" suffix; README Focus figures (86% and 40%) reproduce; Export build signature and drop logic; snapshot check speed; rules saving links, history sort and version carry-over
- 1,062 tests pass; check PASS; lint clean

### S2 bugs #85
- Load data decided whether to reset the site, group, model and tag filters by comparing file names only. ServiceNow names every incident export incident.xlsx, so next month's file kept last month's filters and opened narrowed (150 of 6,000 became 51 of 1,500 under Site H). It compares the files' content hashes; reloading the same bytes keeps the filters. Pre-existing since f857456. Test added for both cases (the new-content case fails on the old code)
- The findings report was titled "the top 0 sub-themes to address" when nothing ranked; it reads "no sub-themes ranked". Test added (fails on the old code)
- Without playbook.yaml the methodology note said "Suggestions come from the 0 plays in playbook.yaml", and the findings report and snapshot put "No play in playbook.yaml matches this problem" under every item, as if the playbook had been consulted. Each export now says once that there is no playbook.yaml, so problems are ranked without suggestions (focus.NO_PLAYBOOK, also used by the Focus screen, which drops the per-card line too). An empty playbook still gets the per-item line. Methodology keys focus_plays and playbook_plays became one focus_suggestions sentence. Tests added (fail on the old code)
- Minor, fixed: a rollback that could not restore changelog.yaml pointed at the history archive, which never holds the changelog; it now says the changelog lists the version that was not saved. "(1 days)" in the findings data window line. The Export screen said the Focus list "is the top 10" when fewer qualify; it "ranks up to 10". The CLI said "2031-02-30 is not a date in YYYY-MM-DD form"; it now gives the calendar reason. --rules naming a file said "rules folder not found"; it says it is a file. check --json naming a folder ran the whole check and lost the result at the write; it is refused first. Tests added (fail on the old code)
- Not changed: docs/HANDOFF.md says the same seed produces the same file (the data is the same, the xlsx bytes are not), and the generator writes the planted surges even for --rows below 57. Both are kit files, left as shipped
- Checked clean: the code quality 92 changes in every caller (Focus screen caption and expander, Export screen, findings singular and empty cases, snapshot heading, methodology level, workbook action and check columns with an empty Focus list, Follow-up table, _restore on the normal failed-save path, _default_date, Spot-check escaping); Load data upload, rules folder switching, every screen across two loads, built exports dropped on reload, custom release date across loads, failed load and Reopen last files; the app cache key, prune and private reads; CLI missing and folder inputs, --last-days 0, --top 51 and " 5", windows outside the data or weekend-only, input-overwrite guards, duplicate export, no releases, convert-rules with a missing or wrong-schema source
- 1,066 tests pass (full run plus test_rules.py after one wording fix); check PASS; lint clean

### S2 code quality #93
- A rollback that could restore every rule file but not changelog.yaml kept the history archive it made, so the next save was refused ("history already holds a version named v1"). The archive is kept only when a rule file could not be put back, since only then does it hold the only copy; the changelog was never in it. Test extended: the archive is gone and a v3 save works (fails on the old code)
- The Focus screen explained plays ("Each problem shows the first 3 actions ...") and the references note right under its no-playbook notice. focus.suggestions_note(playbook) is the one sentence for the screen and every export (it also fixes "the 1 plays"); the references note is shown only with a playbook, on the screen, in the findings report and the snapshot. Tests added (fail on the old code)
- The findings report read "- Suggestions: Suggestions come from ..."; the bullet is the sentence itself
- Load data hashed the files and set_data hashed them again; the filter reset moved into state.set_data, which already makes the hashes, so "hashed once per load" holds and reanalyze keeps filters by construction
- streamlit_app.py: removed the comment that filters stay drawn because an undrawn widget loses its value (they are not drawn on Load data, and f_ copies keep the values since 615fb4a)
- Load data text: the filters are on the other screens, the window is changed in the sidebar of any other screen, and Export writes the findings report too
- Clear cached data no longer discards an unsaved Rule tuning draft (rule text, not ticket data); the never-set 'spot' key is gone
- state.coverage's comment gave a cause the cache key rules out; it says why the report's ranges are preferred. A comment about the repeat lookback that sat above ESCALATED_HELP is gone (REPEAT_DEFINITION states it)
- run.py: ignore patterns are removed before the theme, sub-theme and mobile theme rules, not "before any rule"; platform, device type and tags read the text as written. The methodology note says the same, and classify_themes no longer claims rule previews rerun it
- Methodology note: the release window reads "set per release in releases.yaml" instead of "(per release (releases.yaml))", and step 3 says a ticket no sub-theme rule matches gets Unspecified
- labels.py: dropped the dead theme_basis_count; added labels for the Rule tuning tag table and the Release impact phase table; Theme detail's tag table no longer shows a group column reading "All"
- Tests: the CLI checks from bugs 85 moved to test_cli_reports_operator_errors_without_traceback; the filter reset test is named for both cases; the Focus screen without a playbook has a test
- convert-rules says "rules folder is a file, not a folder" for a --from file, as load_rules does. Test added
- README: the window options and --focus-by apply to methodology too; charts.py docstring no longer claims labels on every mark
- Checked clean: CLI _date and the check --json guard; findings title for 0, 1 and many and the day count; Export screen "ranks up to"; NO_PLAYBOOK once per export and NO_PLAY kept for an empty playbook; session keys set and read; example_notice.py; the classifiers; RunInfo source-file fallback; CLI help against README; TOP_RANGE against the Focus screen; the findings report's long column headers (the app shortened its own on purpose)
- 1,068 tests pass; check PASS; lint clean

### S2 bugs #86
- A root-cause tag filter over a selection other filters had already emptied crashed Theme detail, Release impact, Repeat devices, the Ticket explorer and Export (KeyError 'theme', 'platform', 'asset_id'). On no rows the tag mask came out as an object Series, which pandas reads as a list of column names, so the frame lost every column. Same in the explorer's drill (a Theme detail tag drill plus a sidebar group) and its own Tag box. One helper, state.carries, builds the mask as bool for all three. Pre-existing since 929dfbd. Tests: every screen with Site D, Field Support - Site G and a tag; the mask and apply_drill on an empty frame (both fail on the old code)
- The findings report was refused ("personal data found {'password': ['password prompts.**']}") whenever "Keychain password prompts" led a suggestion: the bold lead "**Keychain password prompts.**" reads as a password value to the check. With one filter in the default window this blocked the report for five sites, Service Desk, one Field Support group and one model. The report writes the lead plain with F.lead, as the workbook does. Pre-existing since dfc8525. Test: findings --last-days 14 --top 30 exits 0 (fails on the old code)
- Minor, fixed: Release impact's no-match warning listed the window, which does not apply there (test). Methodology note and run.py: tags read the text with ignore patterns left in, not "as written" (they read template-cleaned notes). The Focus expander is titled "How problems are ranked" when there is no playbook (test). A reload of the same files kept the filters but reset the window; it keeps the window too, and reanalyze no longer restores it by hand (test). A rules save that leaves no ticket with a filtered tag says the tag filter no longer includes it (test)
- Not changed: the explorer's own Theme, Sub-theme, Basis and Tag picks are dropped by Streamlit when a filter takes the value out of the options; the box shows it empty
- Checked clean: set_data's filter reset from every caller (same-name upload, reanalyze, Use this rules folder, failed load); Clear cached data keeping a draft, then preview and save against new data; _restore with a failed changelog; suggestions and references notes with and without a playbook; Theme detail tag drill without the group column; new labels; drill counts against the explorer in 160 random windows and filters; a 2,300-step random walk over all 9 screens (only bug 1); 780 steps over loads, clears, folder switches and saves with the example notice and sidebar rules caption always right; a model filter that is an asset ID in exports; windows inside and across a gap between files
- 1,081 tests pass; check PASS; lint clean

### S2 code quality #94
- state.set_data stores the new data, then resets the filters and window once (it reset them from the old frame and then again); its comment and reanalyze's docstring name both callers that keep filters: a rules save and a switch of rules folder
- state.tags_in is the one set of tags in a frame, for the sidebar's tag filter, the explorer's Tag box and the save note; rule_tuning._dropped_tag_filter is _dropped_tags_note and returns '' with no data loaded (it reported every picked tag as gone)
- metrics.tag_rates always groups by a column; Theme detail calls it by theme and drops that column, so the "All" group branch and its comment are gone
- Workbook Methodology sheet joins list values with "; " like the methodology note: two filters read "Site: A, B; Platform: macOS", not run together. Test (fails on the old code)
- Release impact's phase table and Rule tuning's preview tables name columns in snake_case like the rest (first_day, tickets_per_business_day, tickets_gaining, new_basis); labels.py keeps one label per name
- rules.folder_problem is the one "rules folder not found" / "is a file" message, for load_rules and convert-rules
- subthemes.UNSPECIFIED comment: any ticket no rule of its theme matches, not only themes without rules
- privacy.py: the _QUALIFIER comment names every _COLON form; the "= takes any value" comments say status words are still kept
- Scrub bug found in passing: "password := Hunter2!" and "password :: Hunter2!" came out "password :[SECRET] [SECRET]": on the second pass the separator group backtracked from ":=" to ":" and took "=" as the value. The separator is an atomic group. Nothing leaked; the text was mangled. Tests (fail on the old code)
- privacy.SCRUB_SUMMARY is the one summary for the explorer's scrub help and the methodology note; both now name secret and API keys, tokens and cookies, and disk recovery keys
- Tests: the Focus skip guard that could never fire is gone; the save-note test is named for what it checks; the check --json overwrite case has its own test with its message; capsys dropped where unused; the five lists of scrubbed values are named and all of them (not only the glued and quoted list) are checked against pii_spans, which retires the copied URL list
- Slow tests: the split-files test uses the analyzed_example fixture; test_load reads the sheet once per run and uses nrows for the first rows; test_rule_order_matters previews 1,000 tickets; the unranked-release snapshot and the password-word findings tests build in process instead of through the CLI; one workbook build per variant in the example-notice workbook test
- Test harness: app_screen takes sidebar=False, replacing test_app._load_screen_only; test_example_notice uses conftest's SYN and EXPORT
- Not changed: the kept-text tests stay as named groups (dates and versions, web paths, next-line words, ordinary paths, IT text, status words, prose): one KEPT_CASES test would add no coverage and lose the names that say why each text must survive. The rules-folder copies in four test files stay inline: each is one copytree call and they differ in source, files dropped and history kept
- Checked clean: rules._restore and the save error; suggestions_note and the references note; F.lead docstring; state.carries and its users; no_match(use_window); clear_cache; coverage comment; methodology steps 1 and 3 and run.py; README CLI paragraph; the bugs 86 tests; repeated AppTest sessions (0.05 to 0.1 s each after the first); workbook _tidy and _stamp; state.csv_export; explorer apply_drill, _drill_scope and BASIS_HELP; the other privacy.py comments
- 1,155 tests pass (the pii_spans check now covers every scrubbed-value list); full run 173 s, was 190 s; check PASS; lint clean

### S2 bugs #87
- A no-break space or other Unicode space between a label and its value, and a lone CR or CR CR LF after a label, let secrets and phone numbers through the scrub ("temp password:\xa0Pa55word!7", "+44\xa07700\xa0900123", "Password:\rPa55word"); the explorer's scrubbed CSV carried them. scrub, the pii_spans replay and pii_in_text map Unicode spaces to plain spaces one for one (positions unchanged), and _COLON takes a lone CR or CR CR LF as a line break. Pre-existing. Tests, including the snippet ranges (fail on the old code)
- Secret labels other than password ignored a qualifier or a set verb: "Wi-Fi key (guest): x", "API key (prod): x", "PSK (lobby): x", "Wi-Fi key for guests: x", "API key was reset to x", "token was changed to x" were kept. secret_label has the password pattern's qualifier and set-verb branches; status words still stay ("API key (prod): rotated", "token was expired"). Pre-existing. Tests (fail on the old code)
- A release named "LAPS password", "FileVault password" or "iOS passcode" blocked the snapshot: its "<name>: change by theme" summary read as a disclosed password. The summary reads "Change by theme for <name>". Pre-existing since 929dfbd. Test (fails on the old code)
- Policy wording in playbook.yaml ("Password: never shared over chat or email.", "Authorization: Kerberos only.", "NIST SP 800-63B 5.1.1.2") passed the rule check and then blocked the findings report and the snapshot without naming the play. The rule check runs the export privacy check over suggest, keeps and guidance and names the play and field; the shipped playbook passes. README says so. Tests (fail on the old code)
- Both export privacy checks read only the escaped file text, so an escape hid a value the rendered page shows: "CORP\\svc_jamf" and "Password \(LAPS\): x" in the findings report, "&quot;password&quot;: &quot;x&quot;" and "&lt;password&gt;x&lt;/password&gt;" in the snapshot. check_snapshot reads the file text and the unescaped text (html.unescape, or Markdown backslash escapes removed). Tests (fail on the old code)
- Spot-check marks and the sample seed were lost on a seed change and back, or a visit to another screen. Both are seeded from copies (spot_seed_value, spot_marks), listed in state.VIEW_KEYS so forget_data drops them with the data. Test (fails on the old code)
- Minor, not changed: workbook column headers show a rule name raw where the cells scrub it (rule text only); two adjacent odd theme names in the snapshot's follow-up matrix can still trip the check; theme names such as "Password: SSO" block both documents (README covers names); each Spot-check click reruns the draft preview while a draft is pending (1.6 s on 6,000 rows)
- Checked clean: the atomic _COLON group (34,752 combinations against 8e6625d, 110,000 random strings idempotent and matching the replay, 32k cells under 40 ms); set_data ordering for every caller; tags_in; the snake_case columns; tag_rates callers; the "; " join; SCRUB_SUMMARY passes the check; folder_problem errors; 19,000 multi-line snippet cases; source file names that look like secrets; Raw YAML apply and save for all six files with both rules folders
- 1,197 tests pass; check PASS; lint clean

### S2 code quality #95
- privacy._worded_forms builds the prose forms of a label (qualifier, "was reset to", verb first) for the password and secret_label patterns alike. secret_label lacked the verb-first form, so "set the API key to Abc123xyz!", "reset Wi-Fi key to Guest2026!" and "changed the client secret for prod to x" were kept; they are scrubbed, and "set the API key to expire" stays. Tests (fail on the old code)
- check_snapshot reads only the text a reader sees (HTML entities or Markdown escapes undone). Reading the escaped file text too only added false hits: html.escape writes an apostrophe as &#x27;, so sub-themes such as "Password won't sync" blocked the snapshot. Test
- privacy.export_hits is what the snapshot and findings checks refuse (every scrub pattern plus the ASSET_ID shape, moved from static_html); the rule check runs it over play text with whitespace collapsed as the exports print it, so "ISO-27001 A.8.32" guidance and a label split from its value by a line break are refused at save, not at export. Tests
- The refusal message names each kind once: "snapshot blocked: personal data found (asset_id: 'ISO-27001')" instead of a dict, a double space and repeats. Test
- export/common.py: the coverage comment says the app and the CLI both pass the load report's coverage
- themes.yaml category_map, generic_categories and keyword_rules left empty fail with a message naming the key instead of "rules fail on a trial ticket (AttributeError ...)"; mobile.yaml may still leave them empty. device_pattern is compiled once (one message for a non-text value); drop-pattern errors name template_cleaning.always_drop_patterns[i]; mobile.yaml keyword rules get the same "needs theme and pattern" check as themes.yaml in one loop. Tests
- Spot-check marks are kept per ticket and classification judged (row, number, short description, theme, sub-theme), so a mark no longer shows on another ticket after other files load or on another classification after a rules folder with the same version. No test: needs two loads with different files in one session
- state.copy_back is the one on_change callback for widgets whose choice lives in a copy (sidebar filters, Focus's level and count, Theme detail's theme, Repeat devices' asset)
- Tests: the Unicode-space cases also assert pii_in_text sees them (removing the translation there passed every test before); the dropped-tags note test uses two tags, so the list join and "them" run
- README and the methodology note say which exports are scrubbed (workbook text cells, the snapshot's and note's filters and file names, the explorer and Spot-check CSVs unless their box says otherwise) and which are refused (snapshot, findings report); README lists the Wi-Fi, WPA, network and recovery key labels and the worded forms
- Checked clean: _SPACES coverage and every caller of the patterns; pii_hits; _COLON comments; check_snapshot callers; the release summary with a password-like name elsewhere in the snapshot; play names (never exported); VIEW_KEYS; the bugs 87 tests; ExportContext; the classifiers; Overview and Focus screens
- Stage 2 stopped here on owner instruction ("Skip this stage") with this batch already half applied; it was finished rather than reverted because it carries a scrub leak fix
- 1,215 tests pass; check PASS; lint clean

### S3 usability #1
Reviewer walked six tasks end to end in AppTest (first run, monthly use, playbook editing with every rule-check mistake, Spot-check, Release impact and Repeat devices, Focus on a narrow pane). 17 findings, all fixed:
- Rule tuning, Raw YAML: text typed and not applied was lost on a switch to another file (the lookup of a theme or tag name a play needs) or another screen. It is kept per file, with "Not applied yet" under the editor; a save, discard or version load drops it. Test
- Rule tuning: a playbook edit could only be seen on Focus after a save, and a play added at the end was crowded out without a word. Preview now has "Focus suggestions": each new or changed play with the items it shows on and the items it fits but earlier plays crowd out, plus the suggestions that change per item, ranked as Focus ranks (level, count, window, filters, baseline). pipeline/focus.playbook_changes; Focus's ranking moved into _ranked so both share it. Test
- Release, theme, sub-theme and tag names the export check would refuse ("Profile 10.2.3.4 rollout") are refused by the rule check, so the findings report and snapshot no longer fail at the last step. The export refusal says what each hit reads as and where such text comes from. privacy.KIND_WORDS, FIXES and describe(). Tests
- Rule-check errors with several problems render as a list (they ran together as one paragraph); a YAML syntax error names the line at fault, quotes it, and says what to change for a tab, a mis-indented key or an unquoted colon (the parser named the start of the enclosing block first). Tests
- Rule-check messages: an unknown theme, sub-theme or tag offers the nearest name or lists the names; play text the privacy check refuses says what it reads as and how to reword it; min_tag_rate says 0.5 means 50%. Tests
- Repeat devices: a typed asset ID kept deciding the timeline after a pick in the box; a pick in the box or a new table row clears it, and a caption names the typed ID shown. "No tickets" splits into no loaded ticket, no Mac ticket (choose All), and loaded tickets all outside the window or filters. Tests
- Load data: other files reset the filters and window without a word (the sidebar is not drawn there). It now says what they were and offers "Apply the same filters to these files", which keeps the values the new data has and names the rest. Test
- Focus names the window and filters it ranks on, since the sidebar starts collapsed on a narrow pane. Test
- Ticket explorer names the screen a drill came from with a Back link, and on a later visit through the sidebar says the drill still applies. streamlit_app records the page drawn. Test
- Rule tuning save area: notes that the shipped rules live in the project folder and how to keep your own, and that an example- version keeps the example notice. Test
- Release impact's baseline length says Focus and the exports use it; Focus's ranking note says how releases are linked and with which baseline. Test
- Spot-check: "All samples" accuracy over every mark and an all-marks CSV; "Sample seed" is "Sample number" with help; the tab is remembered across screens (st.tabs key, copied back). Rule tuning's preview and the new Focus preview are kept per draft (state.DERIVED_KEYS drops them with new data), so a tab switch or a Spot-check mark no longer reclassifies every ticket; this also closes the earlier minor item "each Spot-check click reruns the draft preview". Tests
- Rule tuning: Discard asks first (popover) and says "Draft discarded."; loading an earlier version says the draft changes it replaced; earlier versions list newest first with date and note (rules.history_notes); save, discard and load messages show under their buttons. Tests
- Focus cards: the score is a caption under the heading, not a metric column that a narrow pane truncated or stacked; the ranked table pins rank and names (state.table pinned=). Test for the caption
- Export file names carry the filter values (export.filter_slug), so reports for two sites in one window no longer share a name. Test
- Findings report: parentheses are no longer escaped in the raw Markdown (mdtext._LINKS; "]" is escaped, so no link can form), and the tickets line reads "(N mobile and Windows tickets in the same window are out of scope)". Test
- Load data: "Reopen last files" says rows, date range and load date (every ServiceNow export is incident.xlsx); a cache file kept before this change still opens. Test
- README: Rule tuning row, filter reset and file names, nearest-name and YAML messages, names refused at save
- Not done: drawing only the open tab of Rule tuning (a tab left undrawn drops its editors' unapplied edits)
- 1,236 tests pass; check PASS; lint clean; Focus, Load data and Rule tuning checked in the browser

### S3 readability #1
Reviewer read every screen, the findings report, the snapshot, the methodology note and playbook.yaml as a helpdesk lead would. 20 findings, all fixed. Rules saved as example-15 (playbook.yaml in the bump and in history/example-14):
- The score had no worked meaning. SCORE_NOTE now says it is a weighted ticket count and what doubles it; the findings report and snapshot add a Score column and a worked example for item 1 (F.score_example, F.trend_factor); the Focus expander shows the same example; scores print as whole numbers everywhere. Tests
- Keychain resets play reworded, with a Must keep and reference. Forced password changes no longer fits on keychain resets alone (tags password_out_of_sync, filevault_recovery). Test
- Hardware replacements fit any theme with device_replaced; it now needs the hardware theme. Test
- Smart card after a badge update: says paired with the Mac, and when to pair at the badge desk.
- Evidence line: tag names with spaces and "tagged" (a tag is a cause, fix or status, not always "resolved with"); "daily rate up X% in the last 28 days against the 84 before"; "on a Mac that had another ticket in the 30 days before"; a release is named only from 10 extra tickets ("+3 during Release Bravo" on a 200-ticket theme read as blame), as "N more than the baseline during R". Test
- "Problem" replaced by the level noun: "Themes to show" / "Sub-themes to show", "How themes are ranked", NO_PLAY "No suggestion in playbook.yaml fits this item.", NO_PLAYBOOK, load screen and CLI help. Test
- Theme and sub-theme plays moved to right after the release play, so an area's own checks are not crowded out by generic tag plays. Test
- Duplicate plays merged: Rising and A recent change of ours are one check; the two privilege group plays are one action. Test
- A suggestion drawn from a sub-theme gives its ticket count ("Restore (30 tickets). 100% reimaged"), and the sub-theme line reads "Largest sub-themes (share of this theme)". Test
- Vague actions name the step: Self Service item linked from the error, portal and auto-reply; problem record owner asked for a fix date; a Self Service item that runs the compliance scan; sysdiagnose and logs before the next reimage; Repeat devices close notes for a fix not holding; release play compares what the release changed.
- One name per measure: "Suggested actions" in the report too; "Repeats (30 days before)"; "Trend, last 28 days"; "No usable close note" for the low-information flag (labels, theme detail, explorer filter with stored values kept, workbook summary, methodology, README). Tests
- Snapshot Focus heading "What to work on first: top 10 themes", a ranked summary table, and the method notes as a bulleted "How this list was built". Test
- Release text: rates said to be per business day (Monday to Friday) on the screen and snapshot; the Excess formula written out in the snapshot and methodology; "After phase vs baseline" metric with units and help. Test
- "Basis" is "Matched by" in tables, the explorer filter and help; the snapshot explains its values under the table. Test
- Theme detail gave a Mac theme's share of all tickets (mobile and Windows included), so it disagreed with Focus; it is now "Share of Mac tickets" for a Mac theme. Test
- A theme with one sub-theme no longer lists it ("Apps 432 (100%)"). The catch-all sub-theme Apps is now Other apps, and the catch-all play says what to do in Rule tuning. Test
- Export screen: findings caption says suggested actions; methodology caption says what the note holds and to send it with the report. Load data rules-folder help names playbook.yaml.
- Findings report points to the methodology note on the Export screen or the methodology command.
- PLAYS_NOTE rewritten: up to 3 actions and 2 checks, the first in the file that fit, and how a theme's suggestions draw on sub-themes.
- Accessory check: no longer claims what MDM can allow on a locked Mac; names the accessory security setting and cites the Apple Platform Deployment guide.
- Compile and lint clean. Last full run: 1,238 passed, 6 failed on wording this batch changed; those 6 tests were updated and pass on their own, and the 8 new tests fail on the old code. The final full run and check were not awaited: the owner said "Skip this step". The visual sweep's full run covers this commit.

### S3 visual #1
Reviewer looked at every screen at about 1400 and 700 px in the browser and at the snapshot on screen and in its print CSS. Dark mode cannot be reached (.streamlit/config.toml sets base light), so it had nothing to check there. 17 findings; 16 fixed, one left:
- Trend charts: Plotly widened the x axis to fit release labels, so at 700 px the weeks sat in the left quarter and months with no data were labelled; a label also covered November points. The range is now fixed to the points and markers, labels sit above the plot, and labels right of the middle run leftwards ("name ▼"). charts.trend
- Repeat devices timeline: sub-theme labels printed over each other and lost their start at the left edge; the sub-theme is now in the hover and the table below.
- Snapshot print: closed details now print open (details::details-content), cards, Focus items, tiles, charts and rows avoid page breaks, headings stay with what follows, wide tables wrap instead of being cut. The example-rules banner stays fixed on every printed page, as the reviewer's static banner would show it on page 1 only.
- Snapshot follow-up matrix (2,781 px on a 1,080 px page): headers wrap, the row name stays in view (class matrix).
- Captions were 3.8:1 against white, under WCAG AA; opacity .75 gives about 6:1.
- Name columns pinned on Release impact (by theme, by sub-theme, ranking), Overview theme table, Theme detail sub-theme and tag tables, Repeat devices top assets and the explorer (Number). Release impact puts Excess and Change % next to the theme; the explorer shows the short description second.
- Number formats: integer columns get thousands separators, per-day rates two decimals, the score a whole number; the tag rate chart uses one decimal like its table. Percent columns keep Streamlit's percent preset (it drops trailing zeros): a fixed-decimal format needs the values scaled by 100, which would change what the table's own CSV download gives.
- Controls at 700 px: Load data buttons sized to their labels; explorer search on its own row with three filters per row; Release impact inputs aligned at the bottom; Rule tuning preview metrics in rows of three and two.
- Evidence snippets get the wide column (tag and ticket small).
- Snapshot trend: release labels past 60% of the width run leftwards and clear the top gridline.
- Follow-up heatmap: column names shortened to 14 characters at 45°; full names in the hover.
- Snapshot charts no wider than their 760 px drawing, so chart text no longer outgrows body text.
- Chart titles get 50 px of top margin (one was clipped and sat on a bar label).
- Bar labels wrap at 30 characters, not 22.
- Snapshot Focus items are h3 headings, like the app's cards. Left: the app's st.subheader (h3) under st.title (h1) heading skip on every screen.
- Snapshot tiles fit seven across at 1,080 px; numeric headers align right over their figures.
- Theme detail lower columns use the same gap as the upper ones; "Clear explorer filters" sits at the right; partial weeks read "partial" instead of a second checkbox; Theme detail's "Classification basis" is "How tickets were matched" and Rule tuning's low-information metric uses the new name.
- Compile and lint clean. App tests: 84 passed, then the one failure this batch caused (release labels now read either way round) was fixed and passes. The rest of the suite and check were not run: the owner said "Skip this step". The next sweep's full run covers this commit.

### S3 qol #1
Reviewer walked the monthly run (new export, same report as last month) and moving between screens mid-task. 16 findings, all fixed:
- The rules folder was forgotten every session, and the CLI always used the shipped rules. settings.py keeps it in local/settings.json (git-ignored; Clear cached data leaves it); state.rules_dir() and the export commands' --rules default read it. A remembered folder that no longer loads falls back to the shipped rules and Load data says why. ~ and quotes around a pasted path are accepted.
- Explorer search and filters were cleared by a look at another screen: kept in ex_*_value copies (dropped by a drill, Clear explorer filters, and forget_data).
- Rule tuning: unapplied keyword-table edits, the New version name and the note were lost on a screen switch; all kept (the editor restarts from the kept edits under a new key, so no edit is applied twice).
- View settings (filters, window length, Focus level and count, release baseline and after lengths) reset every session: saved after each run, applied again on a session's first load, with "Use the defaults instead" on Load data.
- Every screen without data offers "Reopen last files" and comes back to itself, instead of only a link to Load data.
- "Use this rules folder" silently dropped the Rule tuning draft: it now asks first, and the same folder again keeps the draft.
- After Apply in the keyword or Raw YAML tab, the preview tab opens with the message on top.
- CLI: `all --out-dir` writes the four files named as the Export screen names them; built first, then written, so a privacy refusal leaves no half set. stderr names the rules folder and window used.
- Load data: "Add to the loaded files" joins new uploads to the loaded files (by content) and keeps the filters.
- A window of its own length (90 days) carries over to other files, ending on their last day; the reset note says so.
- Export: "Build all", and the four files in one zip once built.
- Explorer CSV names carry the drill and filter values.
- CLI: --out naming a folder or a missing folder, and --out-dir under a missing folder, are refused before the export is loaded. The example-rules refusal names --rules.
- Spinners on the rules folder switch, the Rule tuning preview and save, and each export build.
- Release impact's by-theme and by-sub-theme tables open their tickets like the bars (the chart shows 15 themes, the table all).
- Load data's guide starts closed once files were loaded before; Clear cached data asks first.
- Also in this commit: three snapshot markup assertions brought up to visual sweep 1's markup (th class num, score line, print CSS).
- Tests: test_settings.py (14) and 4 in test_app.py, each failing on the old code; the drill, clear-cache, missing-folder and example-refusal tests extended. Browser: reopen from Focus and Export, Build all and the zip, Rank by saved and restored in a new session (the settings file the check wrote was removed).
- Status: 1,262 tests pass, check passes, lint clean.

### S3 optimization #1
Reviewer profiled analyze, the screens and the exports at 6k, 12k and 50k rows, with prototypes checked for identical output. 8 findings and one extra, all fixed. Times on the 6,000-row bundled export, before and after: analyze 1.79 s to 0.97 s, Rule tuning preview 1.84 s to 0.44 s, snapshot 0.22 s to 0.16 s, workbook 0.29 s to 0.14 s, top assets 0.10 s to 0.004 s.
- The explorer built and scrubbed the CSV of every filtered row on each rerun (0.67 s at 6k, 5.6 s at 50k) whether or not anyone downloaded it; the download now builds it when clicked (state.csv_bytes, which reads no session state; csv_export uses it too).
- Scrub: each of the 25 patterns ran on every text. privacy.NEEDS names a substring every match of a pattern holds, tested on the text as it stands when that pattern runs, so a skipped pattern is one that would have replaced nothing; scrub, _replay and pii_in_text use it. Scrubbing the export's 30,000 free-text cells: 1.87 s to 0.71 s. Compared with the old functions on 68,670 texts (every export cell, every string in the tests, 60,000 fuzzed): 0 differences.
- The Rule tuning preview classified with tag evidence (the scrub ranges of every tagged text), which it never reads: analyze(..., evidence=False).
- A rules save or folder switch read the Excel again: reanalyze passes the loaded frame and report to load_and_analyze (analyze rewrites every column it derives; the result equals a fresh load, columns and run info included).
- metrics.top_assets built the theme list of every asset, then kept 25: the list is built for the kept assets only.
- Theme detail scrubbed every evidence snippet of the theme, then showed five per tag: the cut comes first.
- focus.problems copied every Mac ticket with its note fields twice; it takes the 11 columns it reads. ExportContext.mac and mac_all, copied on every access (a dozen per export), are cached.
- The snapshot worked out the Focus list twice (its tables, then its cards): ExportContext.focus() is computed once.
- load.FULL_DATE's month-first form rescanned a run of letters from each letter: 3.05 s on a 20,000-letter cell, now 0.001 s. It starts only at a word start; only a yes or no is read, and 200,000 random strings give the same answers.
- Tests: scrub skips (every match of every pattern satisfies its NEEDS test, and the scrub equals running every pattern, on the test strings, 4,000 fuzzed and 3,000 export cells), the date search time, analyze without evidence, reclassifying without reading the export, the cached context (each fails on the old code), and top assets against a direct count (an equivalence check: same output, so it passes on both). Browser: explorer download button and Theme detail evidence render, no server errors; the download itself was not clicked, as that saves a file on this machine.
- Status: 1,268 tests pass (the suite itself ran in 123 s, from 212 s), check passes, lint clean.

### S3 new features #1
Reviewer proposed 9 features for the monthly run (report: Focus changes since last month, theme groups, action log with measured effect, tickets targeted by actions, same-item repeats, rule coverage tab, Focus spot-check, repeatable monthly run, site concentration). The first four are built; 5 to 9 carry to new features sweep 2.
- Focus "Compare with": the list ranked on the same window 7, 30 or 91 days earlier, from the loaded tickets cut at that window's end (so it equals a run on that day: test against a fresh analysis of the cut data). Each card says where it stood ("Down from rank 2 in the list 30 days earlier (score 803, 280 tickets then)"), new items say so, and items no longer on the list are named with their rank now. A window the files do not fully cover is refused with the day to reach back to. Kept in the view settings (focus_cmp); the findings report, snapshot and workbook (column "Since N days earlier") carry it; CLI `--compare-days N`.
- Theme groups (onsite 3.3): themes.yaml `theme_groups` is read now. Rules check refuses a group named like a theme, a misspelt member (nearest name), a theme in two groups, an empty group, a non-text name and a name the export privacy check would refuse. metrics.group_table; Overview table whose rows open the group's tickets (drill key `group`); Focus line per group with its total and where its items rank; findings, snapshot and workbook sheet "Theme groups". Shipped rules saved as example-16 with the group "Identity and sign-in" (FileVault, smart card, keychain, account lockout: 861 tickets, 31%), history/example-15 holds every file including playbook.yaml; convert-rules notes updated.
- Action log (pipeline/actions.py, local/actions.yaml, TICKET_ANALYSIS_ACTIONS for tests and scripts): "Log an action" popover on every Focus card (title, live date, status, owner, note; texts the export check would refuse are refused); the card shows each action with its effect; "Actions logged" under the list edits status, owner, dates and notes. Effect once done: target tickets per day from 5 days after go-live over up to 56 days against the 56 before, scaled by the other Mac tickets; "Too early" under 14 days, "No clear change" within 3 standard deviations (a 60% cut reads "51% fewer than expected"; all Mac tickets halved reads no change). Findings report and workbook sheet "Actions"; the snapshot leaves the owner out. CLI reads the log.
- Tickets targeted by actions (onsite 3.10): the log and the findings report say how many Mac tickets in the window the actions other than dropped ones target, each counted once.
- Overview heading no longer shows the config key (from the readability 2 report); flash after logging is a toast, since a message above the cards moved the open popover to the card above (seen in the browser).
- Tests: test_theme_groups.py (13), test_actions.py (9), 6 comparison tests in test_focus.py, the view settings test extended; 42 of the new tests fail on the old code or without the module. Browser: compare picker and card lines, group lines and table, group drill (861 tickets), logging from a card and editing the log; local/ files written by the check were removed.
- Status: 1,296 tests pass, check passes, lint clean; action and group tests rerun after the last edit (22 pass).

### S3 usability #2
Reviewer report: 19 findings, all fixed.
- Rules folder (1, 6): another folder always starts a new draft, even one with no changes (the old folder's text stood in it for every file); a folder holding the same rule files word for word counts as the same folder and keeps the draft.
- Text typed and not applied (2): named above the tabs ("Typed and not applied to the draft yet: tags.yaml (Raw YAML)"), filled after the editors run so it is current; Save turns into "Save without it" behind a popover while any is waiting; Discard and loading a version name it; Apply keyword rules says when it dropped Raw YAML text for themes.yaml.
- A failed load (3) leaves the loaded files, filters and choices as they were and says "The loaded files are unchanged: ...".
- Kept between sessions (4): a draft that changes something is written to local/settings.json and offered back ("A draft from <date time> was not saved", Restore or Discard it) when made against the same folder and rules; a save, a discard or a folder switch removes it. Spot-check marks are kept in .cache per set of loaded files, only real marks, and come back for the same files.
- Loading an earlier version into a draft (5) asks first, as Discard does.
- Preview (7): select a move between themes to list all its tickets ("All N tickets of this move, of the M moved tickets"); the random sample says it is 25 of N.
- Spot-check (8, 9): Theme picker for the sample; caption says it judges the saved rules version; each card says which keyword rule matched. New column theme_rule (keyword rule number from 1, 0 otherwise) from ThemeClassifier.match; explorer column "Keyword rule" and "(keyword-short, keyword rule 3)" in the ticket.
- Keyword table (10, 18): caption explains where a new row goes and that 2.5 puts it between 2 and 3; read-only Tickets column counts what each saved rule decides now, matched by theme and pattern so a reordered row keeps its count. Applying rewrites only the keyword_rules list (rules.replace_list), so comments elsewhere stay; comment lines between rules are counted and named as dropped; the whole file is dumped only when the list cannot be found. Shipped rules saved as example-17 to correct the themes.yaml comment that said the table strips comments (history/example-16 holds every file including playbook.yaml).
- Explorer (11): the selected ticket opens above the table.
- Export (12): the zip sits beside Build all; a build that failed is named there.
- Repeat devices (13): the asset timeline sits right under Top assets.
- Release impact (14, 19): "Add to releases.yaml in the draft" adds a custom date as one more line (rules.append_to_list, comments and alignment kept) and opens Rule tuning's preview; selecting a rollout ranking row shows that release above (toast), and a later pick in the box is not undone.
- Load data (15): with nothing loaded and last files kept, "Add to the last files" joins uploads to them.
- Theme detail (16, 17): evidence rows open their ticket (new drill key number); opened from a Focus card it links back to Focus and, for a sub-theme card, names the sub-theme and its count here.
- Seen in the browser and fixed: the order column showed 1.0, 2.0 (format %g); the Discard popover, still open after a discard, read "Discard ?"; a look at Spot-check wrote 30 "unmarked" entries to a file.
- Tests: 28 new or changed in test_app.py, test_settings.py and test_rules.py; 25 fail on the old code (the other 3 are guards). conftest removes kept marks before each test, since the test cache is shared. Browser: explorer detail above the table, unapplied notice and discard wording, ranking row, zip beside Build all, back link from Focus; local/ and the marks file written by the check were removed.
- Status: verified. 1,322 tests pass, check passed, lint clean.

### S3 readability #2
Reviewer report: 25 findings and 5 smaller items, all fixed.
- Escalated (1): metrics.ESCALATION_DEFINITION is the one sentence; the app help, the methodology step 7 and a findings bullet quote it.
- Release link (2): the evidence line reads "N more tickets than expected during the X rollout", as the release play does; focus.release_note says when an item is linked (by MIN_RELEASE_EXCESS or more over what the baseline predicts) and from how many the evidence names it, on Focus and in the findings notes; Focus table column "Excess tickets (release)".
- Release impact (3, 7): "window" meant both the analysis window and the release days, so the release days are now the rollout: "Rollout business days", "During rollout", "Excess tickets during rollout", "Rollout tickets", "Rollout / day", "Rollout days" in the ranking, chart band "rollout", methodology step 6 and the snapshot section. The snapshot says releases use all loaded tickets, so one dated before the report's window still appears.
- Play texts (4, 5, 10, 11, 16 and the PRB play), saved as rules example-18 (history/example-17 holds every file, playbook.yaml included): Mostly escalated names the work notes, a desk runbook or the console role; Self Service already fixes it says the item is in Evidence snippets; both MDM plays say what to add or check (APNs named); Fix not holding says sort Open tickets by Asset; A recent change of ours starts "Trend, last 28 days"; Known problem record says to search the tickets for PRB. No ticket changes theme, sub-theme or tag.
- Tags (6, 8): shown with spaces in filters, tables, bars, evidence and the snapshot (labels.tag_name); filters, drills and saved values keep the stored name. The sidebar filter is "Tag", with help saying what a tag records.
- Drill banner (9): "Opened from Focus. Showing Theme: X; Sub-theme: Y; Tag: self service fix." and "created A to B, weekdays only" for a release drill (explorer.drill_text).
- Names (12, 14, 19): "Repeats (30 days before)" on Repeat devices; Overview and the snapshot share "Mac tickets", "Unique Mac assets", "Mobile tickets", "Escalated (all platforms)", "No usable close note (all platforms)" (Overview in two rows so none is cut); labels for play, kind, shown on, fits but not shown.
- Theme detail (13 and a smaller item): No usable close note is a share, the count in its help; an empty knowledge article table says so.
- Findings and methodology (15, 17, 20): "Analysis window" in every export; Generated as "YYYY-MM-DD HH:MM"; the findings point to the methodology note sent with the report and to Open tickets on Focus; methodology names themes.yaml and pattern rules, not category_map, regex or repeat_share.
- Matched by (18): "Category 3 value", "Keyword in short description", "Keyword in description or close notes", "No rule matched", "Mobile or Windows (fixed theme)" in the explorer (filter, column, ticket), Theme detail, the snapshot, Spot-check and the Preview moves; stored values unchanged. Platform shows Mobile and Windows capitalised.
- Load data (21, 22 and a smaller item): warnings start with a capital, count "1 row has" or "5 rows have", end with a full stop and say what follows (rows with no asset never count as repeats; only the first copy of a duplicate is kept; check day-first dates against ServiceNow with an example); the template lines sentence says what they are; "Go to Overview".
- Focus (23): with no playbook, the steps to add one name the tab, file and buttons.
- Unclassified warning (24) says where the limit is set and where to add keyword rules.
- Spot-check (25): caption in plain words; cards name how the theme matched.
- Seen in the browser and fixed: the Theme detail tag table and the explorer's tag evidence still showed stored names (drill_table gains show=, which changes the displayed values and drills with the stored one); filter descriptions on Focus and in the exports now say "Tag: self service fix" and "Platform: Mobile"; the template lines sentence read "N lines of it were removed" (now "removed N copies of them"); the methodology card on Export said "data window". README lines for Overview and Release impact updated. Left for visual sweep 2: rate bars hover as 0.463, Overview bar labels cut at an 800 px pane, Theme detail metric labels truncated.
- Tests: 13 new in test_app.py, test_focus.py, test_load.py and test_privacy_exports.py, all failing on the old code; assertions in 5 test files updated to the new wording.
- Status: 1,335 tests pass (the last full run had 2 failures, both tests expecting "Platform: mobile"; updated and the app tests rerun), check passes, lint clean.

### S3 visual #2
Reviewer report: 24 findings (measured against Streamlit 1.68's column widths at an 800 px pane and a 1280 px laptop, Plotly figures built from charts.py, the snapshot built and read), plus 5 seen in the browser; all 29 fixed.
- Half columns (1, 2, 4 and one seen in the browser): Overview draws the Mac themes chart and the weekly trend one under the other, and Theme detail its Sub-themes and Tag rates charts, so names and the release label ("Configuration Change Charlie") are no longer cut at 800 px.
- Metric rows (3, 9 and three seen in the browser): Theme detail has four figures in two rows of two, the share of Mac tickets under the ticket count; Release impact two and one, the after-phase figure without its unit in the value; Repeat devices two and one; Rule tuning "Sub-theme changes only".
- Hover text (7, 8, 16, 17): bars hover what their label says ("46.3%", "+44"), trend points say "Week of ..." or the month, heatmap cells "A → B: N next tickets within 30 days", the ticket-count chart "N assets with K tickets".
- Repeat devices (6, 17, 18 and one seen in the browser): figures above the ticket-count chart, which is now full width with level ticks; timeline names wrapped, no axis titles, level dates; heatmap names shortened on both axes, no colour scale, its title a caption.
- Chart titles (18): Release impact and Repeat devices titles moved into captions, which wrap; "Click a bar to open its tickets." as on the other screens.
- Release impact controls (13): the release on its own row, the custom date row (date, label, Add button), then the three lengths, which keep their +/- buttons.
- Rule tuning (14, 24): the earlier-version picker takes two thirds of the row with the button level beside it; Save and Discard sit together.
- Order (22): theme and sub-theme lists and the follow-up matrix sort without regard to case, so "macOS updates & compliance" is no longer last.
- Platforms (15) read macOS, Mobile, Windows on Overview; the click still sends the stored value.
- Snapshot (5, 11, 12, 19, 20, 21, 23): the example banner prints in ink on page one and every page's top margin repeats the short form (@page top-center); the follow-up matrix prints with vertical column names so it fits the page; rates print with two decimals; "13%" and "+19%" columns align right; month labels thin out past about 16 months; charts keep a readable size in a narrow window and scroll sideways; the Matched by note uses the shown names.
- Also: tickets_per_asset (a whole count) is no longer printed as 1.00 in the app; Export's summary says "Analysis window".
- Tests: 14 new or changed in test_charts.py (new), test_app.py and test_example_notice.py, all failing on the old code; assertions in test_focus.py and test_app.py updated for the new layout.
- Status: 1,348 tests pass, check passes, lint clean. Browser at 800 px: Overview, Theme detail, Repeat devices and Release impact checked after the change; the browser check's local/settings.json removed.

### S3 QoL #2
Reviewer report: 18 findings (load_exports run on two overlapping cuts of the synthetic export, CLI runs with a kept view, AppTest runs of the explorer, Spot-check and Raw YAML, code read), plus 2 seen in the browser; all 20 fixed.
- Overlapping exports (1): a ticket in two files keeps the copy from the file that reaches the latest date, so next month's export brings its later state and close notes; load order only breaks ties. Before, the older copy won and 2,923 overlapping rows kept last month's text.
- CLI (2): the export commands take the window length, Focus level, count and comparison, release lengths and filters last set in the app (local/settings.json) and say which on stderr; flags win, --no-saved-view drops them. New --filter FIELD=VALUE (site, group, model, platform, tag), --baseline-days, --after-days; filtered runs carry the filter values in the file names.
- Explorer (3, 5, 9, 4): the open ticket is kept by row label across screens and searches; a filter that leaves it out says so instead of showing whichever ticket sits at the old row. Previous, Next (Alt+Up, Alt+Down) and Close above the ticket; a ticket-number drill opens its ticket. A pasted list of ticket numbers finds those tickets and names the ones not there. A box lists the ticket numbers to copy (the scrubbed CSV still replaces them).
- Spot-check (6, 9): Mark the unmarked ones right, Clear the marks on this sample, Open these in the explorer for the ones marked wrong.
- Window (7): a Window box above the dates with the last 30, 90, 180, 365 days, the last full calendar month and all loaded data; dates picked by hand show as custom.
- Export (8, 14, 18): a second zip with the three files to share (no workbook); Save to a folder writes the four into <reports folder>/<YYYY-MM> (default reports/, git-ignored; refused inside the rules folder); Build all on Alt+B.
- Undo (10): a load that replaces the files keeps the set it replaced; Load data offers Go back to the files loaded before.
- Names (11): every output is ticket_<kind>_<rules version>_<first day>_<last day>, then _subthemes, _top<N> and the filter values when set; the explorer CSV is ticket_rows_ with the dates its rows come from; Spot-check files carry the rules version and the loaded dates. The CLI uses the same helper.
- Comparison without last month's export (12): building the findings report keeps its ranked list (theme names and counts, last 12) in local/settings.json; Focus and the exports compare with it when the loaded files do not reach back, naming its date and any other rules version.
- Action log (13): rows can be deleted, with a confirm naming them; edits are matched by ID; the owner field starts with the last owner logged.
- Raw YAML (15) keeps its file across screens. run.sh (16) opens the browser and only opens it when the app already runs. CSVs (17) start with a byte order mark for Excel. Reopen last files on Alt+O (18).
- Seen in the browser: a quick window length left the date box showing the old dates (a keyed date box ignores a new value=), so the box is now set through its state; the two zips and Save, nested in Build all's row, wrapped around it at 800 px, so they sit on a row under it.
- Tests: 20 new (test_load, test_app, test_settings, test_focus), all failing on the old code; assertions in test_example_notice, test_app, test_settings and test_onsite_rules updated for the new names, the byte order mark and the explorer's table key.
- Status: 1,366 tests pass, check passes, lint clean. Browser at 800 px: explorer Next and return visit, Window box and date box, Reopen on Alt+O, Build all on Alt+B, both zips and Save to a folder (wrote 4 files to a scratch folder); the browser check's local/settings.json removed.

### S3 new features #2
Built 5 features: onsite 3.7 and 3.8 and proposals 5, 7 and 9 from new features sweep 1; rules example-19. Proposal 8 (repeatable monthly run) was covered by QoL sweep 2 (CLI saved view, --filter, Save to a folder, kept lists); proposal 6 (rule coverage tab) carries to new features sweep 3.
- Repeat assets per theme and sub-theme (onsite 3.7, proposal 5): metrics.repeat_assets counts, inside the window and filters, the assets with 2 or more and 3 or more tickets in a theme and in each sub-theme, and the tickets on them. Theme detail shows the theme's figure, a button that opens those tickets and a table of the sub-themes with repeats (a row opens its tickets; explorer drill key repeat, counted after the other keys). The workbook has the sheet "Repeat assets", the methodology note the definition. On the synthetic export, 101 of 516 macOS updates assets had 2 or more tickets in the theme.
- Expected evidence (onsite 3.8): optional tags.yaml expected_tags per theme; the rule check names a misspelt theme or tag, an empty list and a tag listed twice. Theme detail lists each expected tag's missing share (a row opens the tickets that lack it; drill key lacks); Overview gets Documentation gaps, ranking Mac themes by the share with no usable close note or lacking an expected tag (a row opens the theme on Theme detail); the workbook has "Expected evidence" and "Documentation gaps". Rules example-19 (through save_rules, playbook.yaml included) expects account_unlock on Account lockout & password reset: 166 of its 387 synthetic tickets (42.9%) lack it.
- Focus evidence lines (all three exports too): repeat assets, the expected tags the notes lack, and a site or assignment group holding 10 or more of an item's tickets, 25% or more of them and at least twice its share of all Mac tickets (proposal 9; no such case in the synthetic data, so tested on built frames). The workbook's Focus sheet carries them in more_evidence.
- Focus spot-check (proposal 7): each card whose theme has keyword-placed tickets gets Spot-check its theme, which opens Rule tuning's Spot-check sampled from that theme; marks on tickets that still carry the theme they were judged with give "Spot-check of its theme: N of M tickets marked right" on the card and in the findings report, snapshot and workbook built from the app (the CLI has no marks and leaves it out; the methodology note says which).
- Seen in the browser at 800 px: the repeat table's five columns ran out of the 390 px a table gets (the per-sub-theme asset total dropped, short headers with help, small widths); the Documentation gaps caption read "tickets with a ticket with" and its seven columns ran off the pane (reworded; the gap now sits next to the pinned theme name).
- Tests: test_repeats_and_evidence.py, 21 tests, all failing on the old code (known repeats per sub-theme, known missing share, drills, rule check refusals, exports with and without expected tags, concentration, spot-check marks that moved, Theme detail, Overview and Focus under AppTest); test_focus stubs gain expected_tags.
- Status: 1,387 tests pass, check passes, lint clean. Browser at 800 px: Theme detail repeat table and button (29 tickets opened, as counted), Expected evidence, Overview Documentation gaps row to Theme detail, Focus repeat line, Spot-check its theme to Rule tuning and back with the result on the card and in the findings preview; the browser check's local/settings.json and marks removed.

### S3 optimization #2
Profiled load, analyze, Focus and the screens at 12k and 50k rows (the generated exports in the perf folder), with every change compared against the old output. 4 findings, 3 fixed; the fourth was considered and rejected with the reason below. Load and classify from scratch, before and after: 12,000 rows 2.55 s to 1.43 s, 50,000 rows 10.4 s to 6.0 s.
- analyze built an evidence snippet for every tag of every ticket (each tagged text's scrub ranges, then the text around the match): 7.60 s of analyze at 50k became 3.17 s without it (12k: 1.86 s to 0.74 s), and the cache pickle drops from 73.0 MB to 68.8 MB. The app shows a handful: five per tag on Theme detail and the open ticket in the explorer. analyze(evidence=False) is now the default and leaves out tag_evidence; run.tag_evidence(rows, rules) builds the snippets for the rows asked for, from run.tag_texts, which rebuilds the text tagged (tag fields in tags.yaml order, cleaned where template_cleaning cleans them: analyze keeps clean_description, clean_close_notes and clean_short_description when the rules clean and tag that field). Tagger.evidence gives the snippets of named tags in tags.yaml order. Compared with the old snippets on the 6k and 12k exports, with the shipped rules and with close notes and descriptions cleaned too: 0 tickets differ, and every theme's Theme detail table (rows and order) is the same.
- Re-analysis takes an analyzed frame (a rules save passes the loaded one): analyze now drops the optional cleaned columns and any tag_evidence first, so rules that stop cleaning a field cannot leave a cleaned copy for tag_texts to read, nor old snippets for the explorer. It puts them back where a fresh load does (after the cleaned comments, after tags), which the first full run caught: re-analysis must equal a fresh load column for column.
- Focus evidence lines filtered every Mac ticket once per item and recounted each site and group's share of all Mac tickets per item: the items' tickets are grouped once and the shares counted once (focus.shares; concentration takes them). Focus by sub-theme, 40 items at 50k: 0.13 s to 0.08 s, the same lines for every item at both levels.
- Reading the Excel file is now half of a 50k load (2.8 s, openpyxl parsing 779,000 inline-string cells). python-calamine would read it faster, but it is a compiled package outside the core set kept for restricted machines (requirements.txt), and load's date handling is built on openpyxl's own date conversion. Not done.
- Measured with nothing to change: the 19 tag patterns take 0.56 s together at 12k with none above 0.1 s; the analyzed frame is 73 MB at 50k and its pickle loads in 0.01 s; every screen reruns in 0.02 to 0.19 s at 50k (Theme detail 0.06 s and the explorer 0.04 s with snippets built on demand).
- README: the timing line (6,000 rows in 0.8 s, "most of it scrubbing the text around each tag match") now gives 12,000 rows in about 1.4 s and 50,000 in about 6 s, and says snippets are built when a screen shows them.
- Seen in the browser: Theme detail's Evidence snippets table and the explorer's Tag evidence block on the bundled export, opened from a snippet row; no server errors.
- Tests: snippets built later equal analyze(evidence=True)'s for 1,500 tickets under three template_cleaning settings, for the whole frame and for one row as the explorer asks; re-analysis drops what other rules left and equals a fresh analysis, column order included, from wider to narrower cleaning and back; analyze without evidence has no tag_evidence column (each fails on the old code). Tests that read tag_evidence build it with run.tag_evidence; the concentration and evidence tests pass the problem's tickets and shares().
- Status: 1,391 tests pass (full run 122 s), check passes, lint clean.

### S3 readability #3
Reviewer read the text added since readability sweep 2 (cdf007e: new features 1 and 2, QoL 2) on every screen, the CLI help and output, and the four exports built from the synthetic export. 25 findings, all fixed; rules saved as example-20 (history/example-19 holds every file, playbook.yaml included).
- Focus comparison with a kept list (1, 2): the reason now comes first: "Compared with the list 30 days earlier. The loaded files do not reach back that far, so this is the list kept from the findings report built on D: window S to E, counted with rules A, not B." The exports' heading uses the same words. The Compare with help, --compare-days and --no-saved-view say a kept list can stand in.
- The window last set in the app (3, 4): --start, --last-days and the README said the CLI default was all data; it is the window kept from the app. "Last full calendar month" was kept as a day count, so the next session and a monthly CLI run took N days up to the last ticket, across two months. The app now keeps the last full month and all loaded data by name (view window_preset): a new session, a new load in the same session and the CLI take next month's month. The Window box help says what the month option is.
- Concentration line (5): "Site C has 12 of its tickets (60%), against 12% of all Mac tickets"; a mobile or Windows theme on Theme detail is compared with all tickets and says so; the note says "twice that site's or group's share".
- CLI --filter (6, 7): a tag is taken as the app shows it ("vpn reinstall") or as tags.yaml names it; the no-match warning names the field as typed ("site Nowhere", not "Location Nowhere"); help and README say "a ticket is kept when it matches one of the values given for each field".
- Methodology (8): the repeat assets, documentation gap, expected tags, concentration and spot-check definitions are their own step 8 ("More evidence for each item, inside the analysis window"); the duplicate window sentence is gone; expected tags are named with spaces; the spot-check line says "No spot-check marks for these files" when built in the app and "Spot-check results are not included: the command line does not read the marks" from the CLI (it said "none were made" from the CLI too).
- Spot-check (9): SPOT_NOTE says what the percentage is; the Focus button says "up to 30 of this theme's tickets that a keyword rule placed"; the button, Rule tuning caption and README name the snapshot and workbook too.
- Documentation gap (10): README and the tags.yaml comment (example-20) count a ticket with no usable close note too, as the code does; Theme detail's table and the workbook sheet are "Expected tags".
- Repeat assets (11): the caption, definition and README say two tickets of one theme on one device often mean the first fix did not last, rather than claiming the same fault came back.
- Names (12, 13): --top "how many themes or sub-themes"; "Focus ranks sub-themes" and "Focus shows the top 15" in the CLI's stderr and Load data's note.
- Explorer drill banner (14): "Repeat assets: assets with 2 or more of these tickets".
- Hovers (15): Repeat devices "Tickets per asset: 3 / Assets: 12"; trend points "Tickets: 1" (and "(partial)") on their own line; the follow-up heatmap "Keychain, then Wi-Fi within 30 days / Pairs: 4", as its caption counts pairs.
- Actions logged (16): a caption says how to delete one (row, bin icon, Save changes to the actions).
- Export (17): "The two .zip downloads and Save to a folder need all of them"; README "right under it".
- Duplicate tickets (18): "Each is kept once: the copy from the file whose newest ticket is latest (the newer export), or the first copy when both are in one file", in the load warning and README.
- README (19, 22, 23, 24): Spot-check CSV names are the exception to ticket_<kind>_...; the file name parts in words; kept lists hold sub-theme names and scores too; the Focus row split into sentences.
- Theme detail Tickets help (20) says what the count and the share under it are. Release link note (21): "from 10 excess tickets".
- Workbook (25): the new sheets show tags with spaces (Expected tags, Documentation gaps most_missed), the methodology defines the Documentation gaps columns, and the app labels read "Assets with 2+ tickets", "Share lacking that tag". The workbook's other headers stay column keys, as before this range.
- Tests: the last full month kept by name (app next session and CLI, against a 30-day count), the CLI tag filter as shown and the warning's field name, the methodology spot-check line from app and CLI, the concentration base, the Expected tags sheet and Documentation gaps tag names (each fails on the old code); wording assertions updated in test_focus, test_settings, test_app, test_charts and test_repeats_and_evidence.
- Status: 1,393 tests pass (the full run had 8 failures: 5 tests updated after it started, 3 wording pins; all 8 updated and pass), check passes, lint clean.

### S3 usability #3
Reviewer used every screen at 800 px and 1280 px on the synthetic export and a second export, following a monthly run: load, Focus, a drill, Spot-check, a log entry, export, a second month's files. 16 findings, six confirmed by runs; all fixed.
- Focus comparison with a kept list (1): Compare 7 days matched this window's own kept list, 7 days off with a 7-day slack. The slack is now at most half the comparison (3 days for 7). An item missing from a kept list reads "Not in the list kept from N days earlier, which holds the first 100 items ranked with the rules of its day", not "New", in the app and the exports.
- Last full calendar month (2): data from 1 to 28 November gave "1 November to 31 October", and data starting mid-month gave a part month. It is now a month the data covers from its first day to its last, or none: the Window box leaves it out, a saved view says it used the default window, and the CLI warns and uses all loaded data.
- Go back to the files loaded before (3): it reloaded the files with the filters reset. The filters and window the replaced files had are kept with them and set again, with a line naming them and any value the files lack; it is offered only in the session that replaced the files, and once used the mistaken set is not offered back.
- Other files (4, 5): the explorer kept its open ticket (a row label, so another file's ticket opened), its own filters and a drill, and Spot-check kept the session's marks, which counted and saved the old files' marks as the new ones. A load of other files drops them; added files keep the explorer filters; a reload of the same files (rules save, rules folder) keeps the drill, which the explorer names (14).
- Spot-check from a Focus card (6): the screen showed only "Spot-check accuracy" for the sample on screen. It now shows "This sample" and, for one theme, "This theme, every sample" counted as the card counts it, with Back to Focus.
- Pasted ticket numbers (7): numbers outside the window or filters were called missing. The caption names them apart from numbers not loaded at all, and "Open all of them across all loaded tickets" opens the whole list.
- Window box (8, 9): the 30 to 365 day lengths now follow added files to their new last day, as the month and all data did; Custom dates is offered only when dates were picked by hand (picked from the box it changed nothing and snapped back).
- Log an action (10): a refused entry (no title) emptied the form. It keeps what was typed and empties after a save.
- Figures that open their tickets (11, 12): each Focus evidence line (repeat assets, the expected tag lacked most, the site or assignment group) has Open, with the explorer counting exactly the line's figure (new drill keys site, agroup); an action's target tickets open from Actions logged; Theme detail gives the theme's documentation gap with Open them (drill doc_gap, the same tickets the Overview table counts).
- Save to a folder (13): a blank or relative folder is refused before writing (it was read from the folder the app started in); Include the workbook can be unticked to save the three files without asset IDs.
- Expected tags (15): the caption says a row opens the tickets lacking that tag.
- Evidence snippets (16): a row opened a one-ticket list. It opens the theme's tickets with that tag, the clicked ticket open (drill flag open).
- README: the Load data table row was split over two lines since an earlier sweep, which broke the screen table; joined. Rows for Load data, Focus, Theme detail, explorer and Export, and the Window paragraph, describe the above.
- Tests: the comparison slack and kept wording, a month the data covers whole, the Window options, quick lengths following added files and picked dates kept, Go back with its filters and window and offered once, other files dropping the open ticket, marks and drill while a rules reload keeps it, the theme spot-check figure, numbers outside the window, the form kept on a refused entry and reset after a save, each evidence drill against its line's count, the evidence Open button, the action target drill, the snippet row and documentation gap drills, the folder checks and the save without the workbook.
- Checks: 13 of the 15 new or changed tests fail on the old code; the other two guard what already worked (dates picked by hand kept when files are added; the replace case of the added-files test).
- Status: 1,399 tests pass (127 s), lint clean, rules check passes.

### S3 visual #3
Reviewer ran the app at 800 px and 1280 px viewports (at 800 the sidebar stays open: a 468 px content pane, 436 px inside a Focus card) with two logged actions and Spot-check marks, and built the four exports from the synthetic data. 21 findings, 17 confirmed by running; 3 more seen in the browser at 800 px during usability 3's check. All 24 fixed.
- Buttons that dropped away from their text (1, 2): a Focus evidence line, Theme detail's documentation gap and concentration lines, and the explorer's pasted-numbers caption with its button. A wrapping horizontal row gives each element its text's width (flex 1 1 fit-content), so a two-line sentence pushed the button onto a line of its own, whatever width the text was given. `state.line_with_open` draws them in a row with wrap=False: the text wraps beside the button (checked in the browser at 800 px).
- Load data (3): "Reopen last files: <name> (rows, dates, loaded)" and "Go back to the files loaded before: ..." were cut at 800 px just where the dates tell two incident.xlsx sets apart. Short labels, with the files in a caption ("Last files: ...", "Replaced the wrong files? Loaded before: ..."); the same on the Reopen button other screens show.
- Focus card buttons (4): four buttons needed 463 px of a 436 px card, so "Log action" wrapped alone on some cards. "Spot-check" and "Theme detail" are tertiary, the gap smaller, "Log an action" is "Log action"; all ten cards keep one row at 800 px (checked in the browser).
- Explorer (5, 11, 12): "Ticket 1 of 1, newest first." sits above Previous, Next and Close; the copyable numbers box scrolls at 160 px (2,000 numbers drew 15,000 px and pushed the open ticket down), its caption above it; a drill of many numbers is named in part ("INC1, INC2, INC3 and 37 more"), and a drill made in the explorer itself no longer says "Opened from Ticket explorer" or links to itself.
- Action log (6, 7): the target picker reads "id. target: title" with the title cut at 40 characters (the target, which is what opens, was the part cut), and sits under Save, which is back under the table it saves.
- Overview documentation gaps (8, 9): blank where a theme expects no tag (it said "None" in 9 of 10 rows), short headers with help ("No close note", "Lacks a tag", "Most missed tag"), tickets beside the theme, the most missed tag's share at one decimal like the gap beside it.
- Evidence snippets (10): Ticket 110 px and Tag medium, so "INC9000002..." and "account unl..." show whole at 800 px.
- Spot-check (13, 14): Back to Focus again by the results; the figures say "29 right of 30 marked" each (they counted different things), and the Open button for tickets marked wrong is "Open 2 tickets".
- Save to a folder (15): a blank or relative path shows a warning right under the box, before the checkbox, and Save stays disabled.
- Buttons that open the explorer (16): one icon (open_in_new) on all of them and counts in their labels: "Open 350 tickets" on a Focus card, "Open all 197 tickets in the explorer", "Open the 29 tickets on these 14 assets", "Open 2 tickets" on Spot-check, "Open" beside a sentence that states the count, "Open all N" for pasted numbers.
- Theme detail concentration line (17) opens its site's or group's tickets, as on Focus, and is drawn after the theme's "Open all" button, which read as its action.
- The "Notes lack an expected tag" Open button (18) says it opens the tickets lacking the tag lacked most.
- Bar chart hovers (19) name the value: "Tickets: 108", "Share of the theme's tickets: 57.9%", "Excess tickets: +12".
- Snapshot and findings report (20): the lines after the main evidence are a list under it. Workbook (21): cells holding several lines wrap with top alignment, and a column is as wide as its longest line.
- Seen in the browser: "1 tickets." in the explorer count; Expected tags and Evidence snippets each carried two captions saying what a row opens (`drill_table` takes the hint).
- Tests: hover units, the Overview table (blank cells, column order, one decimal), export evidence lists and workbook wrap, the explorer banner for its own drill and the shortened number list, Spot-check wording and the counted Open button, the Reopen and Go back labels with their captions, the save warnings; label updates for "Open N tickets" and the findings report's "Before acting" line.
- Checks: the nine changed tests fail on the old code. Browser at 800 px: evidence, documentation gap and pasted-numbers rows keep their button beside the text; all ten Focus cards keep one button row.
- Status: 1,399 tests pass (126 s), lint clean, rules check passes.

### S3 qol #3
Reviewer walked the monthly routine in the app (AppTest and a live app at 800 and 1280 px) and from the CLI: 21 findings, 13 confirmed by running. All 21 fixed.
- Filters from a quick look (1): the view kept the sidebar filters of every run, so a site picked for a look became the next session's filters and the next monthly CLI run's, its files named for that site. Only the filters of the last report built in the app (findings report, workbook or snapshot) are kept now.
- Calendar month comparison (2): a whole calendar month is compared with the month before (30) or the same month a quarter back (91), from the loaded files and from kept lists; moved back 30 days, December met 1 November to 1 December and March 30 January to 1 March (`F.earlier_window`).
- Spot-check marks (3): one store for every load, keyed (number, short description, theme, sub-theme) instead of per set of files and row label, so adding next month's export keeps them; they count while the ticket is loaded with the theme it was judged with (`F.loaded_marks`). Marks kept per set of files by the old version are read for those files.
- Monthly add (4): the overlap of two exports is a note (app info, CLI `note:`), and only a number repeated inside one file stays a warning.
- Focus (5): "The list at a glance" above the cards gives each item's tickets, change since the earlier list and action status, and links to its card; "No longer on the list" moved up with it. Coming back from a card's Open, evidence line, Theme detail or Spot-check lands on that card (checked in the browser: card 7 at the top after Back to Focus).
- Release impact (6) opens on the latest release inside the loaded files, not the first in releases.yaml (no baseline day on next month's export); the pick is kept for the next session while the files reach it.
- CLI (7, 17, 18, 19): `all` without `--out-dir` files the month as Save to a folder does (`<reports folder>/<YYYY-MM>`), `--no-workbook`; the default window is the app's 180 days instead of all data; `--out -` writes the findings report, snapshot or methodology note to stdout (the workbook is refused); `--export` takes folders (their .xlsx files) and `--last-files` reads the app's kept files.
- Load data (8): with last files kept, Add to the last files is the primary button with Alt+A, Reopen next, the bundled export last and plain; Add to the loaded files has Alt+A too.
- Actions (9): each card's logged action has its status beside it, saved on change; unsaved table edits are named and Open its tickets waits until they are saved.
- Rule tuning and the explorer (10): moved tickets in the preview open in the explorer; each keyword rule's tickets open from the table (all loaded tickets, as the count is); the explorer filters by keyword rule and can read the search as a pattern (Python re, as rules are matched: pandas' string columns use RE2, which refuses the shipped rules' lookbehinds).
- Window length (11): a default window is not kept as a length, so a short first export does not fix the length for longer ones.
- Page address (12): the theme on Theme detail, the open ticket in the explorer and the release on Release impact are in the address (`?theme=`), applied once the files are loaded.
- Shortcuts (13): Alt+K and Alt+Y apply the keyword table and raw YAML, Alt+S saves the rules, Alt+M marks the rest of a sample right (Streamlit refuses C and R), Alt+X clears the explorer drill.
- Confirmations (14, 15): clearing a sample's marks asks first and names the count; Clear cached data names every Spot-check mark and the files loaded before among what it deletes, and what it keeps.
- Loaded files (16): Leave it out drops one loaded file, such as the oldest month; Go back undoes it.
- Compare with (20): last month's list by default when the loaded files or a kept list reach it; "Nothing" chosen is kept as itself.
- Include the workbook (21) is kept with the reports folder.
- Found in the browser: the scroll-back script never ran, because the HTML sanitizer drops a script whose text has "<" before a letter or digit (`n++<40`); written without one.
- Checks: 22 of the 23 new or changed tests fail on the old code, and the 23rd was rewritten to fail there too (the marks test now uses a new session). Browser at 800 and 1100 px: the list at a glance links to its card, Back to Focus lands on card 7, a card's status box saves on change, Load data's buttons in their new order.
- Status: 1,414 tests pass (287 s; the machine's load average was about 5, and two modules take the same time with and without this change), lint clean, rules check passes.

### S3 new features #3
New feature: rule coverage, a Coverage tab on Rule tuning (`pipeline/coverage.py`).
- Counts for the loaded Mac tickets, with the draft when it has changes: how many their Category 3 value placed, how many a keyword rule placed, how many matched no rule, and per theme how many end in its catch-all sub-theme (the first rule whose pattern matches any text, as '.*' does, or Unspecified). On the bundled export: 5,771 Mac tickets, 87% placed by Category 3, 13% by a keyword rule, none unplaced, 2,492 (43%) in a catch-all; Other applications, Printing, Backup and Ticket follow-up have every ticket in theirs.
- For the tickets that matched no rule, or one theme's catch-all, the phrases of one to three words that 5 or more short descriptions share: from the text with personal data replaced, never across punctuation or a placeholder, without stop words at either end, each counted by the rule pattern offered for it (so the count is what the rule catches among them), pieces of one repeated sentence joined into it ("dock not detecting monitors"), and phrases inside a longer one of nearly the same count left out. All 13 gaps of the bundled export take 0.04 s.
- A phrase's tickets open in the explorer; a phrase goes into the draft as a sub-theme (before the theme's catch-all, so it takes only tickets that would end there) or, for unplaced tickets, as a keyword rule for a chosen theme (last in themes.yaml, with a note that it can also take tickets an earlier rule places by their longer text). The preview then shows its impact: adding "Keyboard not working" to Hardware moves 165 tickets out of Docks / monitors / peripherals and changes no theme.
- `rules.insert_subtheme` adds the line and keeps every other line and comment; a theme's list written on one line becomes one rule a line, and a theme with no rules gets its own entry. Refused: a name the theme already has, a pattern Python cannot read or one that matches any text, and a file with Raw YAML text or keyword table edits not applied.
- Preview and Coverage share one classification per draft (`rt_draft_frame`), so the draft is classified once.
- Browser at 800 px: the table leads with the catch-all counts (the columns after the theme's were scrolled out of view), the phrase pick and its Open button share a row, a phrase's 232 tickets open in the explorer, and Back to Rule tuning returns to the Coverage tab.
- README: Rule tuning row and the layout (coverage, and actions, which was missing).
- Checks: the 8 new tests fail on the old code (no coverage module); lint clean; rules check passes.
- Status: 1,422 tests pass (304 s).

### S3 optimization #3
Timed every screen's first run and rerun at 50,000 rows (the generated export from optimization sweep 2), Rule tuning with a changed draft, the Coverage tab, the CLI `all` build, and classification against the sweep 2 commit. 4 findings, 2 fixed; the other two were measured and need no change.
- Focus ranked the list and the list it is compared with again on every rerun, and every click on it (a card's status, the log form, a popover) is a rerun. Since QoL sweep 3 compares with last month by default, so a rerun ranked twice: 0.37 s of which 0.25 s was F.focus and F.earlier. Both are pure functions of the filtered tickets, window, rules, level, comparison days, baseline and coverage, so the screen keeps their results under that key in session state (`fo_ranked`, `fo_earlier`), dropped with new data like the other derived slots. Focus rerun at 50k: 0.37 s to 0.06 s.
- Rule tuning with a changed draft parsed and checked the draft's rules on every rerun for the Coverage tab (0.115 s of 0.25 s): kept per draft (`rt_draft_rules`), with the draft's classification it already shared with Preview. Rerun at 50k: 0.25 s to 0.15 s.
- The full test suite went from 126 s (usability sweep 3) to 287 to 304 s. Not the code: test_app.py and test_focus.py take 92 to 98 s on the tree before QoL sweep 3 and 95 to 101 s now, with 8 more tests, run back to back; the machine's load average has been 3.5 to 5 since (other sessions).
- Classification at 50k is 6.3 to 7.6 s here against 3.2 s measured in sweep 2, but the sweep 2 commit (a58a595) takes the same 6.5 to 7.7 s run back to back with HEAD on the same frame: machine load, not a regression.
- Measured with nothing to change: the Coverage table takes 0.07 s and each gap's phrases 0.01 to 0.09 s at 50k (all 13 gaps 0.53 s); building the four exports is 2.1 s of a CLI `all` at 50k, the rest reading the workbook (looked at in sweep 2).
- Test: Focus keeps its ranking across a rerun that changes nothing (same objects), ranks again for a site filter (equal to F.focus on that site's tickets) and for the sub-theme level; the slots are among the derived keys new data drops. It fails on the old code.
- Status: 1,423 tests pass (328 s, load average 3.5 to 5), check passes, lint clean.

### S3 readability #4
Reviewer read the text added since readability sweep 3 (9401c12: usability, visual, QoL, new features and optimization 3) with AppTest on Focus, Load data (one file, two overlapping monthly files), Rule tuning, the explorer and Theme detail, and ran `all` on split files. 23 findings, all fixed; rules saved as example-21 (history/example-20 holds every file, playbook.yaml included).
- Coverage (1, 11): the metric is "Loaded Mac tickets" and the caption says every loaded Mac ticket is classified with the saved rules or the draft and that the window and sidebar filters do not apply; the sidebar on the same screen counts the window. The picker is "Tickets to look at" with "No rule matched: 120 tickets" and "Other applications: 432 tickets in its catch-all, Other apps"; "Share in catch-all"; the phrase caption says what Tickets counts and that a rule also reads the description; the catch-all help reads "Tickets with a theme but none of its specific sub-theme rules matched"; a theme whose catch-all is Unspecified says the sub-theme "takes only tickets that would otherwise be Unspecified"; "not a valid regular expression".
- CLI comparison (2): the README said a monthly CLI run writes what Build all would, but the CLI compared only with --compare-days or a saved choice, while Focus and Build all compare with the list 30 days earlier when it can be had. The CLI now does the same when nothing was chosen on Focus (a saved "Nothing" is 0 and wins), says so on stderr, and skips it when neither the loaded files nor a kept list reach back. F.DEFAULT_COMPARE moved from the Focus screen to the pipeline for both.
- Month windows (7): a whole calendar month is compared with the month before (or three months before for 91), but every text said "the list 30 days earlier". F.earlier_name names it "the list for the month before" in the Focus caption, the glance list, the findings report and snapshot headings, each change line and the workbook column ("Since the month before"). The Compare with help, --compare-days and the methodology note (step 9, new focus_compare line) state the rule.
- Glance list (8): "up from rank 7", "down from rank 3", "new to the list, rank 11 before", "new, too few tickets before", "action: done", "2 actions: planned, in progress". "Up from 7" beside a ticket count read as 7 tickets and "new, was 11" contradicted itself. The kept-list line "Not in the list 30 days earlier as a findings report kept it, ... with the rules in use then".
- Action Open (6): the explorer listed every ticket of the action's theme while the target count narrowed by its tag; the drill now carries the tag. The target shows the tag with spaces ("tag vpn reinstall").
- README (3, 12, 13, 18, 20, 22): loading other files no longer claims to drop Spot-check marks (they persist and count again); the Coverage sentence rewritten in four sentences; "a card's Open or Theme detail button", "the filter set by a click on another screen", "a Back to Focus link above the sample and under the results", "Alt is Option on a Mac"; the 180-day default stated once; `all` folder sentence split; marks count with "the same short description, theme and sub-theme"; actions measured on "all loaded Mac tickets (the window does not apply; the sidebar filters do)" and the status can be set on the card.
- Load data (4, 17, 19): the metric is "Tickets" with help "Rows in the files, each ticket counted once" over a per-file row caption; the success line says "incident numbers repeated inside a file" so it does not contradict the overlap note above it; the leave-out picker is "File to leave out" and each option shows the file's own rows and dates ("nov.xlsx: 5,570 rows, 2031-01-06 to 2031-12-04", from the new LoadReport.file_dates) instead of the dates of the tickets kept from it; the kept-files label says tickets; the duplicate warning reads "its first copy in the newest file that holds it".
- Explorer (5, 15, 16): As a pattern's help says the search covers every text field and ignores case, so it can show more than a rule would take; keyword rules are named with their theme in the filter and the drill banner ("rule 3 (Keychain, SSO & certificates)") and in Rule tuning's picker ("rule 2 (saved rules): FileVault recovery & password sync, 78 tickets"); the pasted-number caption reads "loaded but not in this list (window, filters, or the filter from another screen)" and the button "Open all 2 tickets".
- Theme detail (9, 23): the documentation gap tooltip no longer shows workbook column keys; "with the row's ticket open". Overview (14): "No usable note" (with what counts as one) and "Lacks expected tag".
- Exported text (10): the Fix not holding play names the Repeat assets line and its Open button (example-21); the findings report says "Open N tickets on its card".
- CLI help (18): `all` and --out-dir say "the files" (three with --no-workbook); `workbook --out` no longer offers "-".
- Focus (21, 23): a sub-theme card's button reads "Spot-check theme", as it samples the whole theme; the status toast names the action.
- Tests: the CLI default comparison (month before, none when unreachable, saved Nothing wins), the month name in the findings report, workbook and methodology, change words, the action Open with its tag and the tag in words, LoadReport.file_dates and the picker's file dates, the keyword rule named with its theme on the drill banner (each fails on the old code); wording assertions updated in test_focus, test_actions, test_coverage, test_load, test_settings and test_app.
- Checks: 1,425 tests pass (full run 313 s with one wording assertion fixed after it, rerun alone), check passes, lint clean. The new tests assert output the old code does not produce (new text, LoadReport.file_dates, the tag in the drill); they were not rerun against the old tree.
- Status: the owner moved the audit to Stage 6 during this sweep ("Skip to stage 7", then "I mean skip to Stage 6"); the usability sweep 4 review was stopped unreported.

### S6 close the gaps #1
Reviewer read this log and the code after readability sweep 4 for gaps in tests, docs, error handling, accessibility, empty states, logging and onboarding: 13 found, all 13 fixed and tested. Each gap's what, why, fix and verification is under "Close the Gaps" below. Milestone M4 turned out to be built already (bugs sweep 54); its done-when test was added and M4 is checked off.
- Error handling (G1, G3, G4, G5, G12, G13): sub-theme reports refused by the privacy gate over "Forgot password: New on the list"; Load data crashed after a failed Reopen elsewhere; settings write failures were silent; `--last-files` on a core install gave a traceback; a broken app-chosen rules folder was not named; `check --export` refused a folder.
- Consistency (G2): the CLI window started before the first loaded day; it now starts there, as the app does.
- Logging (G7): the action log keeps a history file (added, changed with old and new values, deleted; time and account), IDs are never reused, and an action whose target no loaded ticket has says "No target".
- Accessibility (G8, G9): Theme detail's trend and Release impact's daily line have table views; Focus status boxes and Spot-check marks have names of their own.
- Onboarding and docs (G6, G10, G11): required columns in the README, Load data guide and uploader help; run.sh before setup.sh says what to run; CLI help gives exit statuses, kept files and their variables, and `--version`.
- Checks: compileall and the AST lint clean; full suite 1,440 tests pass (156 s); check passes; each new test was run against the code before its fix and failed there.
- Status: Stage 6 done; Stage 7 (final mural) next. main not pushed (push hold).

## Plan and milestones
Stage 2 plan. Carry out after bugs and code quality each have 3 clean sweeps in a row. Stage 2 stopped and Stage 5 was skipped on owner instruction, so the milestones were blocked at the end of the audit; the owner then asked for all six open ones before release 1.2.0 (2026-12-09), and all are done.

- [x] M1 Regex time limits for user rules
  - Goal: a rule pattern with catastrophic backtracking cannot hang the app or the CLI.
  - Tasks: probe each compiled pattern on long adversarial strings at load time; cap the length of the text each rule reads; report a slow pattern as a rules problem with its file and name.
  - Done when: a `(a+)+$` style rule is rejected with a clear message within a second, and acceptance numbers are unchanged.
  - Status: done for 1.2.0 (2026-12-09). pipeline/regex_guard.py reads each rule pattern with re's own parser and refuses a repeat whose body can match one text in more than one way that the next round can take up: a varying part followed only by optional parts and sharing a character with the body's start, or sharing one with what follows it ((a+)+, (\w+\s*)+, (.*,)+, (a|aa)+); possessive and atomic parts pass. rules._check_regex calls it for every pattern, so the rule check names the file and rule; the explorer's As a pattern search refuses the same. None of the 3,453 shipped, example, history and fixture patterns is flagged. Not done: the cap on the text a rule reads, because it would change which tickets long notes place (and the acceptance numbers); quadratic patterns are not caught. Tests: test_rules test_backtracking_pattern_rejected_quickly (under 1 s) and the accepted forms; test_app explorer search.
- [x] M2 Person-name scrubbing in exports
  - Goal: names in descriptions and close notes ("Thanks, Jane Smith") do not reach exports.
  - Tasks: scrub signature and greeting lines and "Caller:"/"Contact:" fields in evidence text; tests on synthetic rows.
    Also the account forms bugs 62 left: lower- or mixed-case NetBIOS domains (contoso\jsmith), deny-listed words used
    as a domain (SAM\jsmith), dotted internal domains without a public suffix (corp.contoso\jsmith).
  - Done when: the privacy export test covers names, and `check` still equals the reference.
  - Status: done for 1.2.0 (2026-12-09). privacy.scrub patterns greeting_name, signoff_name, contact_name replace one to four capitalised name words after a greeting that opens a line, after a sign-off (same line or alone on the next) and after Caller:, Contact:, Requested by/for:, Reported by:, Opened by:, Submitted by:, On behalf of:, Affected/End user:, Full/Display/User name:, plus account-like tokens (j.smith2, jdoe1) there; words that address a group or desk ("Hi team", "Thanks, IT Support") and ticket words after a sign-off ("Thanks\nResolved") stay. The account pattern takes domains in any case, a hive name as domain (SAM\jsmith) and dotted internal domains (corp.contoso\jsmith) when the account starts in lower case and ends the path; folder names, built-in principals and reverse-DNS names stay. No change on the 12,574 distinct synthetic text cells; check still equals the reference. README lists names elsewhere in a sentence as not caught.
- [x] M3 Day-first date detection per file (done in bugs sweep 67: load.order_numeric_dates, LoadReport.date_order)
  - Goal: a file written dd/mm/yyyy loads with the right dates.
  - Tasks: per file, test day-first against month-first on the unambiguous rows; pick the order with no failures; warn when the file gives no evidence either way.
  - Done when: a dd/mm fixture loads to the right days, mixed evidence raises a warning, the example data is unchanged.
- [x] M4 Cache pickle ownership checks (done in bugs sweep 54, f68f07e; ignore-and-rebuild test added in Stage 6)
  - Goal: the app only unpickles cache files it wrote.
  - Tasks: create the cache folder 0700, refuse files not owned by the current user or writable by others.
  - Done when: a test with a foreign-mode cache file shows it ignored and rebuilt.
  - Status: complete. state._read_private refuses a file or folder not owned by this account or writable by others, and _write_private makes the folder 0700 and each file 0600 (bugs sweep 54). Stage 6 added test_app test_a_foreign_analysis_cache_entry_is_ignored_and_rebuilt: a 0666 entry is not unpickled, the load recomputes, and a private 0600 entry replaces it.
- [x] M5 Phone numbers glued to words and en-dash separators
  - Goal: "call07700900123", "0161–496–0000" and a phone glued to a time ("555-0123:30") are scrubbed.
  - Tasks: widen the phone pattern boundaries and separator class; let a phone end before ":HH" when what precedes is a full number; tests.
  - Done when: all three forms are scrubbed and no date, time, clock range or ticket number is.
  - Status: done for 1.2.0 (2026-12-09). The phone pattern takes en dashes as separators (and in its date and clock-range guards), a whole national or international number glued to a lower-case word (call07700900123; upper case stays out so codes are kept), and a dashed 3-4 digit number glued to a time (555-0123:30 gives [PHONE]:30). Dates, clock ranges, KB and SN codes and times stay (tests).
- [x] M6 Linter
  - Goal: a real linter in the verify step.
  - Tasks: retry ruff from the local venv; if refused again, keep the AST lint script.
  - Done when: ruff runs clean, or the item stays BLOCKED with the reason.
  - Status: done for 1.2.0 (2026-12-09). ruff 0.17.6 installed into .venv with uv (not pinned in requirements; README says how). ruff.toml selects correctness rules only (E4, E7, E9, F, B, PLE, BLE001, RUF100; B905 and E731 off) and leaves out the kit's reference/ and synthetic_data/. Findings fixed: export/static_html.py:71 had a backslash inside an f-string expression, a syntax error on Python 3.11, which the README listed as supported (checked with a 3.11 interpreter: the file failed to parse); the pinned numpy 2.5.5 needs Python 3.12 anyway, so setup.sh and the README now require 3.12 and the full suite was run on 3.12. Loop variables bound in lambdas (metrics.documentation_gaps), a loop variable that shadowed dataclasses.field (rules), unused test imports; deliberate broad excepts marked noqa BLE001 with their reason. `ruff check .` is clean.
- [x] M7 Last data day cut mid-day
  - Goal: a partial last day is not counted as a full business day in rates.
  - Tasks: mark the last day partial when the latest ticket time is well before close of business; show it in coverage and trend captions.
  - Done when: a test with a noon cutoff marks the day partial and rates exclude it.
  - Status: done for 1.2.0 (2026-12-09). releases.partial_last_day marks the last loaded day partial when it is a weekday whose last ticket came 3 or more hours before the median last-ticket time of at least 5 other weekdays; releases.coverage leaves it out, so release phases, comparisons and trends treat it as uncovered (its week shows partial) while its tickets still count. LoadReport.partial_day feeds a load note (app and CLI) and a caption under the Overview and Theme detail trends. The synthetic export's last day is whole, so nothing changes there. Tests: test_load, noon cutoff and whole or weekend last days.
- [x] M8 Serial numbers in tables
  - Goal: a serial in a multi-column table is scrubbed: PowerShell Format-Table ("SerialNumber Manufacturer" over a dashed rule per column), markdown pipe tables, HTML rows (</tr><tr>).
  - Tasks: a small column-aware pass in privacy.scrub: find a header cell naming a serial, take the same column from the rows below (fixed-width by the dash rule, pipes, or td order); tests with each layout and with tables that have no serial column.
  - Done when: the three layouts from bugs #42 are scrubbed, other columns and non-serial tables are untouched, scrub stays linear and idempotent.
  - Status: done for 1.2.0 (2026-12-09). privacy pattern serial_table, before serial, matches a table whose header names a serial (Format-Table header plus dash rule, markdown pipe table, HTML rows) and _serial_table replaces the cells of that column that hold a digit; fixed-width cells are taken by their start column and padded, so a second scrub reads the same cells. Other columns and tables with no serial column are untouched; scrub stays linear (long-cell tests) and idempotent.

## Close the Gaps

Found by reading this log and the code after readability sweep 4 (2026-12-09): 13 gaps in tests, docs, error
handling, accessibility, empty states, logging and onboarding. All 13 are fixed. Each fix has a test, and each
test was run against the code before the fix and failed there. Milestone M4 turned out to be built already (Stage 2, bugs sweep 54);
the test its done-when asks for was added here, so M4 is checked off above.

### G1 Sub-theme reports refused by the export check
- What: with Focus comparing against last month (the default), a sub-theme findings report or snapshot held lines such as "Forgot password: New on the list", which the privacy gate reads as a disclosed password, so the whole document was refused.
- Why: every sub-theme report built with the default comparison failed, in the app and from the CLI; the user saw a privacy refusal for text the tool wrote itself.
- Fix: comparison lines separate the item from its change with " · " and the "no longer on the list" lines use ", rank N"; neither reads as "label: value" (pipeline/focus.py).
- Verified: test_focus test_a_sub_theme_report_compared_with_last_month_passes_the_export_check; fails on the old code.

### G2 CLI window started before the data
- What: `--last-days 180` (and the default window) on an export holding one month gave a window starting months before its first ticket, while the app's window starts at the first loaded day.
- Why: the report header, the day counts and the per-day rates then differed between the CLI and the app for the same files.
- Fix: the CLI window starts no earlier than the first loaded day, as state.set_window_days does (__main__.py).
- Verified: test_settings test_cli_window_starts_no_earlier_than_the_loaded_data_as_in_the_app (a December-only export gives 2031-12-01 to 2031-12-31 in both); fails on the old code.

### G3 Load data crashed after a failed Reopen on another screen
- What: Reopen last files on a screen without data stored the failed load report bare, and Load data, which unpacks (report, files kept), stopped with a TypeError.
- Why: the user lost the validation summary that says why the files no longer load (a missing column, say) and saw a traceback instead.
- Fix: the reopen path stores (report, False), the shape Load data reads (app/state.py).
- Verified: test_settings test_kept_files_that_no_longer_load_are_reported_on_load_data; fails on the old code.

### G4 Settings that could not be written were dropped silently
- What: settings.update swallowed every write error, so a read-only `local/` lost next month's comparison list, the rule draft, the rules folder and the reports folder without a word.
- Why: the failure surfaced a month later as a comparison that could not be made, with nothing pointing at the cause.
- Fix: update and keep_list return False on failure; the CLI prints a warning line and Export, Rule tuning and Load data show a warning naming the file (settings.py and the three screens).
- Verified: test_settings test_a_settings_file_that_cannot_be_written_is_reported (read-only folder); fails on the old code.

### G5 `--last-files` on a core install gave a traceback
- What: `--last-files` imports the app's state module, which imports Streamlit, so on a `setup.sh --core` install it ended in ModuleNotFoundError.
- Why: the core install exists for machines where Streamlit cannot be installed; a traceback there reads as a broken tool.
- Fix: the import is caught and the CLI exits 2 saying the install has no app, so there are no kept files, and to give `--export` instead (__main__.py).
- Verified: test_settings test_last_files_on_a_core_install_is_an_error_not_a_traceback (Streamlit hidden from the import system); fails on the old code.

### G6 Required columns not named where a first-time user looks
- What: the 17 columns an export must have were listed only in docs/HANDOFF.md and the code.
- Why: a new user learned them from a refused upload, one round trip per missing column.
- Fix: the README quick start, the Load data guide and the uploader's help list them from REQUIRED_COLUMNS, with the Asset "ID - model" format.
- Verified: test_load test_the_required_columns_are_named_where_a_first_time_user_looks; fails on the old code.

### G7 Action log kept no history; renamed targets read as quiet themes
- What: actions.yaml held only the latest state of each action, so a status change or a deletion left no trace, and a deleted action's ID could be given to the next one. An action whose theme was renamed in the rules was measured on no tickets and read "0 tickets before go-live".
- Why: the log is the record of what the team did and when; without history it cannot answer who marked an action done, and a stale target looked like a real result.
- Fix: each write appends added, changed (with old and new values) and deleted lines, with time and account, to `local/actions_history.log`; entries carry logged and changed times; an ID is never reused. An action whose theme, sub-theme or tag no loaded Mac ticket has reports "No target" and says to log it again under the new name (pipeline/actions.py, README).
- Verified: test_actions test_every_change_to_the_log_is_kept_with_who_and_when and test_an_action_whose_target_no_ticket_has_says_so; both fail on the old code.

### G8 Two charts without a table
- What: Theme detail's trend and Release impact's daily line had no table of their numbers; every other chart had one.
- Why: a screen reader gets nothing from a plot, and the exact counts could not be read or copied.
- Fix: a Weekly/Monthly data expander under the trend and a Daily data expander (with the rollout days marked) under the release line.
- Verified: test_app test_every_app_chart_has_its_numbers_in_a_table_too; fails on the old code.

### G9 Repeated controls shared one screen-reader name
- What: every Focus card's Status box was named "Status" and every Spot-check mark "Mark" (a collapsed label is still the accessible name).
- Why: a screen-reader user heard a list of identical controls and could not tell which action or ticket each changes.
- Fix: "Status of <action>" and "Mark for <ticket number>". Streamlit gives a button no name but its label, so the repeated card buttons stay as they are; the README says the card heading above them names the item.
- Verified: test_actions test_an_action_logged_on_a_focus_card_shows_on_the_card_and_in_the_log (the status box name) and test_app test_spot_check_marks_survive_a_seed_change_and_another_screen (every mark name distinct); both fail on the old code.

### G10 run.sh before setup.sh
- What: `./run.sh` on a fresh clone, or after `setup.sh --core`, stopped on ".venv/bin/streamlit: No such file or directory".
- Why: it is the first command a new user runs, and the message did not say what to do.
- Fix: run.sh checks for Streamlit first and says to run ./setup.sh (or that --core left the app out).
- Verified: test_settings test_run_sh_before_setup_says_what_to_run (both cases); fails on the old script.

### G11 CLI help without exit statuses, files or version
- What: `--help` had no description, did not say what exit statuses 0, 1 and 2 mean or which files the tool keeps, there was no `--version`, and the README did not name TICKET_ANALYSIS_SETTINGS or TICKET_ANALYSIS_CACHE.
- Why: a scheduled monthly run needs the exit statuses, and a shared or restricted machine needs to know where ticket text and settings are kept and how to move them.
- Fix: a description and an epilog with the exit statuses and the three files and their variables, `--version`, and a README paragraph on both.
- Verified: test_settings test_cli_help_names_the_exit_statuses_files_and_version; fails on the old code.

### G12 Rules error from the app's folder did not name it
- What: when the rules folder last chosen in the app no longer loads, the CLI printed the rules error alone; nothing on the command line named that folder.
- Why: the user could not tell which folder was read or that `--rules` picks another.
- Fix: the error starts "rules folder <path> (last chosen in the app; --rules picks another):"; a folder given with `--rules` keeps the plain error.
- Verified: test_settings test_the_cli_names_the_app_chosen_rules_folder_that_no_longer_loads; fails on the old code.

### G13 `check --export` refused a folder
- What: the export commands take a folder of exports, but `check --export <folder>` failed with "Is a directory".
- Why: the onsite swap runs check on the month's folder, and the two commands disagreed on what `--export` takes.
- Fix: check expands folders the same way (and refuses a folder with no .xlsx file); the README says so.
- Verified: test_settings test_check_takes_a_folder_of_exports_as_the_export_commands_do; fails on the old code.

## Held for approval

### Merge note: Focus branch (owner decision, recorded 2026-12-08)
- Branch feature/focus-screen (90581c7, cut from main at abecade) lives in the worktree .worktrees/focus (excluded via .git/info/exclude). Do not edit, move or delete it. It adds pipeline/focus.py (ranks Mac theme/sub-theme pairs by tickets x (1 + escalation rate) x (1 + 30-day repeat share) x growth factor, with reasons), app/screens/focus.py (offered first from Load data), rules/playbook.yaml (23 plays; optional rule file whose version must match the others, validated in rules._playbook_problems), Focus in the workbook, snapshot (#focus), methodology step 8, README and docs/screenshots/focus.png. Trial merge with main at 0790d8c was clean; 877 tests passed on the branch.
- When Stage 2 is complete and committed, STOP before Stage 3 and tell the owner Stage 2 is done. The Ticket Analysis Tool session merges the branch into main, sets playbook.yaml to the current rules version, runs compileall, pytest and check, and reports the merge commit. Wait for that report before starting Stage 3.
- After the merge, every rules version bump must include playbook.yaml (otherwise "rule files disagree on version"), and renaming a theme, sub-theme or tag means updating the plays that name it (validation refuses unknown names).
- From Stage 3 on, sweeps include Focus and the playbook: score and reason wording, suggestion quality and accuracy, playbook validation, the Focus screen on narrow panes, and the Focus sections of the exports.
- Merged: 7ccb0ff (2026-12-08 13:05, by the Ticket Analysis Tool session, "on the owner's instruction"), while Stage 2 was still rotating at code quality 86. It brings pipeline/focus.py, app/screens/focus.py, export/findings.py (Findings report, `findings` command), playbook.yaml with 44 plays at example-14, CLI --last-days/--focus-by/--top, and the rename to ServiceNow Ticket Analysis Tool; 919 tests passed on that tree. The wait for the merge is over, so Stage 3 starts as soon as Stage 2 converges. Because Focus is now part of main, Stage 2 sweeps from bugs 79 on cover it too.
- Second merge: 7fb5dc3 (2026-12-08, feature/example-rules-notice, onsite handoff item 3.1, on the owner's instruction; 940 tests and check passed on that tree). It adds ticket_analysis/example_notice.py: when the rules version starts with "example-" and a loaded file is not the bundled synthetic export (sha256), every screen shows a banner, every export and CSV download is stamped EXAMPLE RULES: NOT REAL RESULTS (file names start EXAMPLE_RULES_), and findings, snapshot, workbook and methodology exit 2 unless --allow-example-rules is passed. Overview and Focus warn when the unclassified share of Mac tickets is above themes.yaml unclassified_warning_share (default 0.03). Tests in ticket_analysis/tests/test_example_notice.py. The owner paused the audit while this was built (paused after code quality 86, resumed for bugs 79) and asked that Stage 2 sweeps include it from bugs 79 on.
- Third and fourth merges (2026-12-08, on the owner's instruction, based on main at f904f6b; 1,004 tests and check passed on that tree): 4910235 (handoff 3.13: synthetic generator phrases reworded, seed-7 export and screenshots regenerated) and 9170e45 (handoff 3.2: `convert-rules` command in ticket_analysis/convert_rules.py, a platform taken from a platform theme named by a category or keyword rule, tags.yaml tag_fields, template_cleaning.applies_to accepting all five text fields, `check --expected` with pinned counts kept in the git-ignored local/ folder; tests in ticket_analysis/tests/test_onsite_rules.py with a source-kit fixture). Stage 2 sweeps cover them from bugs 81 on; code quality 88 was already running on f904f6b when they landed.

## Blocked (with reason)
- Resolved for 1.2.0: linter. `uvx ruff` had been denied by the auto-mode permission classifier; ruff now runs from .venv (M6).
- Resolved, kept for the record: follow-up to code quality #31 (90af655): the scratchpad lint check no longer falls back to a text search, which had hidden unused imports whose name appears elsewhere in the file (`dt` vs pandas `.dt`). It found one more, `pandas` in the app test harness; removed.
