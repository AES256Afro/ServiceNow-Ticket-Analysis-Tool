# ServiceNow Ticket Analysis Tool

Local tool that reads helpdesk incident exports (ServiceNow `.xlsx`) from a Mac fleet (with a small mobile
slice), finds the top 5 to 10 themes in the last 180 days, and proposes ways to address each one: a fix, the
security requirement the fix must keep, the public guidance behind it, and settings of our own that may be
producing the tickets. Classification and proposals are rules-based and live in versioned YAML; a Streamlit
app on `127.0.0.1` explores the results, and a static HTML snapshot shares aggregates without any ticket text.

Not affiliated with or endorsed by ServiceNow. The tool only reads files exported from it.

Built from the offsite kit spec in [docs/HANDOFF.md](docs/HANDOFF.md). All data in this repository is
synthetic (fictional year 2031). Real ticket exports never go in this repository.

## Quick start

```bash
./setup.sh                                  # .venv in the project folder, pinned packages
.venv/bin/python -m ticket_analysis check   # acceptance check against synthetic ground truth
./run.sh                                    # app at http://127.0.0.1:8501, opened in the browser
```

The first time, Load data asks for your organization's rules folder (see "Rules setup" below). Then drop one or
more `.xlsx` exports on the same screen.
An export is the first sheet of a ServiceNow incident list, one row per incident, with these 17 columns (add
them to the list view before exporting; other columns are ignored): Asset, Number, Created, Location, Short
description, Description, State, State reason, Additional comments, Work notes, Category, Category 3,
Assignment Group, Close notes, Time to first escalation, Reassignment count, Reopen count. Asset holds the
asset ID and the model, as `MAC-000123 - Standard Laptop (macOS)`.

### Rules setup

The tool shows no example data unless asked. Until your organization's rules are in use, Load data shows only
**Set up your rules**: paste the path of the rules folder and click **Use these rules**. A folder in this tool's
schema is used where it is; a folder in the onsite tool's schema (a `themes` list in `themes.yaml`) is converted
into `local/rules/` (git-ignored), with `CONVERSION_NOTES.md` beside it. The choice is remembered on this machine,
in `local/settings.json`, and the CLI commands use the same rules. Example rules (a version starting with
`example-`) are refused here. The command-line equivalent is
`python -m ticket_analysis convert-rules --from <onsite rules folder>`; see "Onsite swap".

**Demo mode**, at the bottom of Load data, is off unless turned on there. On, it offers **Load the bundled
synthetic export** and lets the shipped example rules run (see "Example rules are not results"); it is
remembered on this machine. Turned off, the demo's data and the example rules are dropped and the bundled
export is no longer offered among the last files. `TICKET_ANALYSIS_DEMO=1` turns it on where no choice was
saved (the tests and `scripts/screenshots.py` use it).
`run.sh` opens the app in the browser once it answers; when it is already running, it only opens it. With
arguments (another port, say) it starts Streamlit as given and opens nothing.

Requires Python 3.12 or newer (the pinned numpy 2.5 needs it; tested on 3.12, 3.13 and 3.14). Where Streamlit cannot be installed,
`./setup.sh --core` installs only pandas, openpyxl and pyyaml; the check, findings report, workbook and
static snapshot still work. For an offline install, put wheel files in `./wheels` before running `setup.sh`.

## Command line

```bash
python -m ticket_analysis check [--export a.xlsx b.xlsx] [--rules rules_example] [--json out.json]
python -m ticket_analysis check --export export.xlsx --rules my_rules --expected local/expected.yaml
python -m ticket_analysis convert-rules --from onsite_rules [--to local/rules] [--version org-1] [--overwrite]
python -m ticket_analysis findings    --export export.xlsx --out findings.md --last-days 180 [--top 10] [--focus-by theme]
python -m ticket_analysis snapshot    --export export.xlsx --out snapshot.html [--start 2031-07-01 --end 2031-12-31]
python -m ticket_analysis workbook    --export export.xlsx --out tables.xlsx
python -m ticket_analysis methodology --export export.xlsx --out methodology.md
python -m ticket_analysis all         --export export.xlsx --out-dir reports/2031-12 --last-days 180 [--compare-days 30]
python -m ticket_analysis all         --last-files --export exports/december/ [--no-workbook]
python -m ticket_analysis findings    --last-files --out - | less
python -m ticket_analysis all         --export export.xlsx --out-dir reports/site-a --filter site="Site A" --filter tag=vpn_reinstall
```

`all` writes the files into one folder, made if missing. Without `--out-dir` the folder is named for the month
the window ends in (such as `reports/2031-12`), inside the reports folder Save to a folder uses. `--no-workbook`
leaves out the workbook, which lists asset IDs. The files are named as the Export screen names them:
`ticket_<findings|workbook|snapshot|methodology>_<rules version>_<start>_<end>`, then `_subthemes` when Focus
ranks sub-themes, `_top<N>` when it lists other than 10, and the filter values when there are any. The export commands use the rules
folder last chosen in the app (kept in `local/settings.json`) unless `--rules` names another, and say on stderr
which rules and window they used. An output that cannot be written is refused before the export is loaded.
`--export` takes files or folders (each folder's `.xlsx` files), in `check` too; `--last-files` adds the files the app loaded
last, so `--last-files --export december.xlsx` is the app's Add to the last files. `--out -` writes the findings
report, snapshot or methodology note to standard output. Warnings go to stderr as `warning:` lines; the overlap
of two monthly exports, which is expected, is a `note:` line.

The export commands also take what was last set in the app and kept in `local/settings.json`: the window (its
length when it is not the default 180 days, or the last full calendar month or all loaded data by name, so next
month's run takes next month), the Focus level, count and comparison, the release baseline and after lengths, and
the sidebar filters of the last report built in the app (a filter set for a look is not kept), so a monthly CLI
run writes what Build all would. When no comparison was chosen on Focus, they compare with the list 30 days
earlier (the month before, for a whole month) if the loaded files or a kept list reach it, as Focus does. They
say on stderr which of those they applied; a flag given on the
command line wins, and `--no-saved-view` ignores them all and the kept lists below (the last 180 days, theme,
top 10, no filters). `--filter FIELD=VALUE` (FIELD: site, group, model, platform or tag, the tag as the app shows it or as
`tags.yaml` names it) replaces the kept filters; repeat it, and a ticket is kept when it matches one of the
values given for each field. `--baseline-days` and `--after-days` set the release lengths.

`findings` writes the report this tool exists for: the top themes, the evidence for each, suggested actions
with what each must keep and its reference, and settings of our own to check. The window is the one last set
in the app (the last 180 days with `--no-saved-view`, as in the app) unless `--start`/`--end` or `--last-days N` (the N days up
to `--end`, or up to the last ticket) set it. `--focus-by subtheme` ranks sub-themes instead of themes, and
`--top` sets how many items are listed. All three options also apply to `snapshot` and `workbook`, and
the window and `--focus-by` to `methodology`. `--compare-days 30` adds where each item stood in the list ranked
on the same window 30 days earlier, and the items no longer on it (Focus offers 7, 30 and 91 days). A window that
is one whole calendar month is compared with the month before (30) or the month three months before (91). The
earlier list comes from the loaded files when they cover its window (for last month's list of a 180-day window,
an export that reaches 210 days back). When they do not, the list kept from a findings report built on that
window (within a week, same level and filters) stands in: building `findings` or `all`, or the findings report on
Export, keeps the ranked list (theme and sub-theme names, ticket counts and scores) in `local/settings.json`, the last 12 of them. Lists
built with example rules on real data are not kept.

Exit status: 0 when the command did its work, 1 when `check` ran and a threshold or a pinned count failed, 2
when the command could not run (a bad option, an unreadable export or rules folder, nothing to analyse).
`--version` prints the tool's version. Three environment variables move what the tool keeps on this machine:
`TICKET_ANALYSIS_SETTINGS` (default `local/settings.json`: the app's last view, rules folder, reports folder,
kept lists and rule draft), `TICKET_ANALYSIS_ACTIONS` (default `local/actions.yaml`, the action log, with its
history beside it) and `TICKET_ANALYSIS_CACHE` (default `.cache/`: cached runs with full ticket text, the last
files and the Spot-check marks, in a folder only this account can read). `TICKET_ANALYSIS_RULES` moves the
organization's rules folder (default `local/rules/`).

`check` exits 0 when every threshold in HANDOFF section 10 passes. With `rules_example/` its output
matches `reference/reference_results.json` exactly. `--out` and `--json` replace an existing file,
but never one of the command's inputs (an export, the truth or expected file), and they never write
into the rules folder, which every load reads.

Given a file of pinned counts as `--expected`, `check` compares the run with those counts instead and lists
every difference; see "Onsite swap". `convert-rules` is described there too.

## Screens

| Screen | What it does |
|---|---|
| Load data | Asks once for the rules folder (see "Rules setup"); Demo mode at the bottom. Validates columns, duplicates, rows without an asset; blocks analysis and names any missing column. Several files at once, each row keeps its source file. Numeric text dates (05/01/2031, 05.01.2031, 5-1-2031) are read in one order per file: day first when a first field is above 12, month first when a second field is; otherwise dotted files day first and the rest month first, with a warning that the order was a guess, and a warning when a file mixes both. Default window: last 180 days. **Add to the loaded files** (Alt+A) joins next month's export to this month's and keeps the filters; in a new session, **Add to the last files** (Alt+A) joins it to the files kept from last time. **Leave it out** drops one loaded file, such as the oldest month, and Go back undoes it. A ticket in two files keeps the copy from the file whose newest ticket is latest (the newer export, with the later close notes), said in a note; a number repeated inside one file is a warning, and its first copy is kept. An export pulled mid-day leaves its last day partial: when the last day is a weekday whose last ticket came 3 or more hours before a usual weekday's last ticket, a note names it, and per-day rates, release phases and comparisons leave the day out (its tickets still count in totals, lists and trends, where its week shows as partly covered). Files that fail validation leave the loaded files as they were, and **Go back to the files loaded before** undoes a load that replaced them, with the filters and window they had (offered in the session that replaced them). Other files close the explorer's open ticket and clear its own filters and any filter set by a click on another screen (a reload of the same files after a rules save keeps that one). Spot-check marks stay in their store and count again on any loaded ticket with the classification they judged. The rules folder chosen here is remembered for the next session; a copy of the current folder, word for word, keeps the Rule tuning draft. |
| Focus | The Mac themes (or sub-themes) to work on first, ranked by a weighted ticket score (escalations, 30-day repeats and recent growth count more). **The list at a glance** above the cards gives each item's tickets, change since the earlier list and action status, and links to its card; coming back from a card's Open or Theme detail button lands on that card. Compared with last month's list by default when the loaded files or a kept list reach it. Each card says why the item ranks there. Then, each when there is one: the assets with 2 or more of its tickets (often a first fix that did not last); the expected tags its notes lack; a site or assignment group with 10 or more of its tickets, 25% or more of them and at least twice that site's or group's share of all Mac tickets; its theme's spot-check result. Each of those lines but the last has an **Open** button for the tickets it counts. Then up to three suggested actions with the security requirement each must keep and its reference, and up to two settings of our own to check, all from `playbook.yaml`. Buttons open its tickets and theme, and **Spot-check** opens Rule tuning's Spot-check on it, which shows the theme's result as the card counts it, with a Back to Focus link above the sample and under the results (on a sub-theme's card the button reads **Spot-check theme**: the sample is drawn from the whole theme). **Compare with** shows where each item stood in the list 7, 30 or 91 days earlier and names the items no longer on it, from the loaded files or from the list a findings report kept; the exports carry the same. Theme groups say how many tickets each group holds and where its items rank. **Log action** records what was done about an item (the owner field starts with the last owner logged); the card then says whether its tickets fell after the action went live, and a logged action can be deleted under "Actions logged", where an action's target tickets (its tag too, when it names one) open too. An action's status can also be set on its card, where it saves at once. A refused entry keeps what was typed. Opened from Load data after loading. |
| Overview | Tickets, Mac tickets, unique Mac assets, mobile tickets by device, escalated share (all platforms); ranked themes and theme group totals; weekly trend with release markers; **Documentation gaps** ranks the Mac themes by the share of tickets with no usable close note or lacking an expected tag (a row opens the theme on Theme detail). Bars, points and table rows open the explorer. |
| Theme detail | Sub-themes, **repeat assets** (assets with 2 or more and 3 or more tickets in the theme and in each sub-theme, inside the window; the button and the rows open those tickets), tag rates, **expected tags** (the share of tickets lacking each tag `expected_tags` names; a row opens them) with the theme's documentation gap and a button for its tickets, knowledge articles cited, escalation and 30-day repeat share, a site or group the theme is concentrated in (the line opens those tickets), trend, evidence snippets around each tag match (a row opens the theme's tickets with that tag, its ticket open). Opened from a Focus card, it names the card's sub-theme and links back to Focus. |
| Release impact | Pick a release from `releases.yaml` (it opens on the latest one inside the loaded files; the pick is kept for the next session) or enter a date; adjustable baseline, rollout and after lengths; before/during/after table; change by theme and sub-theme; rollout ranking by excess tickets (a row shows that release). **Add to releases.yaml in the draft** keeps a custom date as a release, for Focus and the exports too once the rules are saved. |
| Repeat devices | Tickets-per-asset distribution, top assets with the timeline of the selected one right below, which theme follows which within 30 days (pick a pair to list its tickets). Asset IDs are matched without regard to case; filler such as Unknown, TBD or - counts as no asset. |
| Ticket explorer | Search and filter, by keyword rule too; **As a pattern** reads the search as a regular expression; it searches every text field, work notes included, and ignores case, so it can show more tickets than a keyword rule with the same pattern would take (Preview impact and save shows those); a pasted list of ticket numbers finds those tickets, names the ones outside the window or filters and the ones not loaded, and opens all of them across the loaded files. Shows platform, theme, sub-theme, how the theme matched (Matched by) and which keyword rule decided it, tags; full text of a selected row above the table, with **Previous** and **Next** (Alt+Up, Alt+Down); the open ticket stays open while other screens are visited. The ticket numbers of the list can be copied from a box. CSV export scrubbed by default. |
| Rule tuning | Edit keyword rules in a table (with the tickets each rule decides now) or any file as raw YAML, preview how many tickets move and between which themes (a move lists all its tickets, which open in the explorer), the tickets each keyword rule decides (**Open**), and for a playbook edit which Focus items each new play shows on, then save as a new version or load an earlier one into the draft. Applying the table rewrites only the `keyword_rules` list, so the file's comments stay. Text typed and not applied is named above the tabs, and Save asks before dropping it. A draft not saved comes back in the next session (kept in `local/`). Spot-check mode for accuracy on real data, over one sample or every sample marked, for all themes or one; mark the wrong ones, then **Mark the unmarked ones right**; the ones marked wrong open in the explorer; marks are kept in `.cache` and count whenever the ticket is loaded with the same short description, theme and sub-theme it was judged with, next month's export included, and each theme's result shows on its Focus card and in the findings report, snapshot and workbook built in the app. **Coverage** shows where the rules give no specific answer, for every loaded Mac ticket classified with the draft (window and filters not applied): how many Category 3 placed, how many a keyword rule placed, how many matched no rule, and per theme how many end in its catch-all sub-theme (the `'.*'` rule, or Unspecified). For one of those groups it lists the one- to three-word phrases that 5 or more short descriptions share (personal data replaced). A phrase opens its tickets and can be added to the draft as a keyword rule (last in `themes.yaml`) or a sub-theme (before the catch-all); the file's comments stay. |
| Export | Findings report (the Focus list as a document), workbook of every table, static HTML snapshot, methodology note; **Build all** (Alt+B) builds them and offers the four in one zip right under it (internal: the workbook lists asset IDs), the three to share in another zip, and **Save to a folder**, which writes the four, or the three without the workbook, into `<reports folder>/<YYYY-MM>` (default `reports/` in the project, git-ignored; the folder chosen is kept; a blank or relative path is refused). It names the output that failed. The Focus list in the findings report, workbook and snapshot uses the level and count set on the Focus screen. |

Keyboard shortcuts: Alt+A adds this month's export, Alt+O reopens the last files, Alt+B builds every export, Alt+K and Alt+Y apply the keyword table and raw YAML to the draft, Alt+S saves the rules, Alt+M marks a Spot-check sample's unmarked tickets right, Alt+Up and Alt+Down step through the explorer's tickets and Alt+X clears the filter set by a click on another screen. Alt is Option on a Mac. With a screen reader: every chart has its numbers in a table below it (the
expanders named Weekly data, Daily data and so on), and the Status boxes on Focus and the marks on Spot-check
are named after their action or ticket. Buttons repeated on each Focus card (Open, Spot-check, Log action) read
the same: Streamlit gives a button no name other than its label, so the card's heading just above says which
item it acts on. The page address carries the theme on Theme detail, the open ticket in the explorer and the release on Release impact (`?theme=Backup`), so a refresh or a link sent to a colleague opens the same one once the files are loaded.

The sidebar filters (window, site, assignment group, model, platform, tag) apply to every screen except Rule
tuning, whose previews, spot-checks and coverage counts use all loaded tickets (its Focus suggestions preview ranks as Focus does,
with the filters). Loading other files resets the filters; a window of a length of its own (90 days, say) keeps
that length and ends on the last day of the new files. Load data says so and can apply the same filters to the new
files. The **Window** box above the dates sets the last 30, 90, 180 or 365 days, the last full calendar month (a
month the data covers from its first day to its last; not offered when there is none) or all loaded data; each of
them follows files added to the loaded ones, and the last full month and all loaded data are kept as themselves for
other files. Dates picked by hand stay as picked when files are added.
Every download except the Spot-check CSVs (`spot_check_<rules version>_seed<N>_...`) is named
`ticket_<kind>_<rules version>_<first day>_<last day>` plus what narrowed it (the explorer's CSV is
`ticket_rows_...`); CSVs start with a byte order mark so Excel reads them as UTF-8. The
explorer's search, filters and open ticket, Rule tuning's unapplied keyword edits, version name and note, and its
Raw YAML file stay while other screens are open.
Release impact ignores the analysis window, because baselines reach back before it.

### Screenshots

All from the bundled synthetic export.

| | |
|---|---|
| ![Focus](docs/screenshots/focus.png) Focus | ![Overview](docs/screenshots/overview.png) Overview |
| ![Theme detail](docs/screenshots/theme-detail.png) Theme detail | ![Load data](docs/screenshots/load-data.png) Load data |
| ![Release impact](docs/screenshots/release-impact.png) Release impact | ![Repeat devices](docs/screenshots/repeat-devices.png) Repeat devices |
| ![Ticket explorer](docs/screenshots/ticket-explorer.png) Ticket explorer | ![Rule tuning](docs/screenshots/rule-tuning.png) Rule tuning |

Regenerate them with `.venv/bin/python scripts/screenshots.py` (needs Google Chrome; it starts its own
server and drives headless Chrome).

## Rules

Which rules a run uses, when none is named with `--rules`: the folder last chosen in the app (Load data), else
the organization's rules in `local/rules/` once they have been converted there, else the shipped example rules
below, which the app uses only in Demo mode and the CLI only on the bundled synthetic export (see "Example rules
are not results").

`ticket_analysis/rules/` holds the shipped example rule set: `themes.yaml`, `subthemes.yaml`, `tags.yaml`,
`releases.yaml`, `mobile.yaml` and `playbook.yaml`. All files share one `version` string, recorded in every run and export.
`rules_example/` is the kit's original set (version `example-1`), kept unchanged for the acceptance check.

Order of evaluation:
1. Platform (mobile model, mobile category or the "Type of Device" description line; then Windows; else macOS).
2. Optional `ignore_patterns` in `themes.yaml`: text they match is removed from the short description,
   description and close notes before steps 3, 4 and the mobile rules read them. The active rules remove email addresses and empty
   "Email:" contact labels, which otherwise match the email keyword of the Microsoft 365 rules.
3. Theme for macOS: specific `Category 3` from `category_map`, then ordered `keyword_rules` on the short
   description, then on description plus close notes. How each ticket matched is kept per ticket (Matched by).
4. Sub-theme: ordered per-theme rules on short description plus the first 400 characters of the description.
5. By default, template cleaning of work notes and comments, then tags over close notes plus cleaned notes.
   Both lists are settings: `template_cleaning.applies_to` in `themes.yaml` names the fields cleaned before
   tagging and `tag_fields` in `tags.yaml` the fields the tag rules read, each from Short description,
   Description, Close notes, Work notes and Additional comments. Cleaning changes only what the tag rules read.
6. Close notes that say nothing ("Resolved.") with no tag are reported as "No usable close note", not guessed. The flag
   reads the close note as written, cleaned or not.

A category or keyword rule that names the mobile or Windows platform theme moves its tickets to that platform, so
they leave the Mac counts.

Python's regex engine has no time limit, so the rule check refuses a pattern whose repeated group can match one text
in many ways, such as `(a+)+$` or `(\w+\s*)+$`: on a long note it fails to match, it can run for minutes. The
message names the pattern and says what to change (a possessive `a++` or atomic `(?>...)` inner part). A repeated
list of fixed words where no word is the start of another, such as `(a |the |them |new )*`, matches one way and is
accepted; the same word twice in such a list (`(the |the )*`) is refused. The explorer's "As a pattern" search
applies the same check. A pattern that is only slow, not exponential, is not
caught.

Optional `theme_groups` in `themes.yaml` names sets of themes to count together, for example the four themes a
sign-in problem lands in. It changes no ticket's theme. Overview gives each group's totals (select a row to open
its tickets), Focus says how many Mac tickets each group holds and where its items rank, and the findings report,
the snapshot and the workbook (sheet "Theme groups") carry the same. A theme belongs to one group at most, and a
group may not share a theme's name; the rule check names a misspelt member.

Optional `expected_tags` in `tags.yaml` names, per theme, the tags its notes should carry; the shipped rules
expect `account_unlock` on Account lockout tickets. A ticket that lacks one, or has no usable close note, is a
documentation gap; a missing expected tag is a fact the notes should record but do not, which the
low-information flag misses because the close note is not empty. Theme detail lists each expected tag's missing share, Overview ranks the themes
under Documentation gaps, Focus items say which expected tag their notes lack, and the workbook has the sheets
"Expected tags" and "Documentation gaps". The rule check names a misspelt theme or tag.

Theme, sub-theme and tag names must be text and not blank. The rule check refuses the theme names `month`,
`partial` and `from` and the tag name `theme`: the workbook sheets that have a column per theme or tag use them
for their own columns.

Mobile tickets keep the out-of-scope platform theme in `theme` and get a `mobile_theme` (enrollment,
compliance, mail and chat apps, sign-in and MFA) from `mobile.yaml`.

### Actions and their effect

**Log action** on a Focus card records what was done (title, the day it went live, status, owner, note) in
`local/actions.yaml` on this machine (git ignores `local/`; `TICKET_ANALYSIS_ACTIONS` names another file).
Each change (an action added, a field changed, an action deleted) is appended with the time and the account to
`local/actions_history.log` beside it, and an ID is never given out twice. An action whose theme, sub-theme or
tag no loaded Mac ticket has (renamed in the rules, say) says so instead of being measured on no tickets.
The card then shows the action, and "Actions logged" under the list holds every action, where status, owner,
dates and notes can be changed, with how many Mac tickets in the window the actions target. Once an action's
status is done, its effect is measured on all loaded Mac tickets (the window does not apply; the sidebar filters do): the target's tickets per
day from 5 days after go-live, over up to 56 days, against the 56 days before, scaled by how the other Mac
tickets moved. "Too early" means fewer than 14 loaded days follow; a difference within three standard deviations
of the expected count reads "No clear change". The findings report and the workbook (sheet "Actions") carry the
log; the snapshot leaves the owner out. Titles, owners and notes that the export privacy check would refuse are
refused when logged.

### Focus and the playbook

Focus ranks every Mac theme with at least 5 tickets in the analysis window, or every theme / sub-theme pair
when ranking by sub-theme:

```
score = tickets × (1 + escalation rate) × (1 + repeat share) × trend factor
```

The repeat share is the share of tickets on a Mac that had another ticket in the 30 days before. The trend
factor compares tickets per covered day in the last 28 days with the 84 days before, capped to 0.75 to 1.5,
and is 1 when the earlier period has fewer than 10 tickets. The score is shown as a whole number, and the
findings report and snapshot work out the top item's score as an example. A release whose rollout window
falls in the analysis window and added 3 or more tickets to the group is linked to it (the release columns);
the evidence line names it from 10. The excess is measured against the baseline set on Release impact (20
business days unless changed there), as in the exports.
On the synthetic export the top 10 themes hold 86% of Mac tickets in the window; the top 10 sub-themes hold 40%.

`playbook.yaml` holds the suggestions. A play is one of two kinds:

- `action` (the default): a fix. `keeps` states the security requirement the fix must not weaken, shown as
  "Must keep", and `guidance` names the publication and control behind it.
- `check`: a setting or process of our own that may be producing the tickets, such as forced password
  changes, a long compliance check-in interval or admin tasks that need a ticket. It is a question to answer,
  not a finding.

Each play has a `when` (theme, sub-theme, a tag at a minimum share, or minimum escalation, repeat, reopen,
low-information, growth, release excess or model lift) and a `suggest` text with placeholders such as
`{tag_rate}` and `{release}`. An item shows the first three actions and the first two checks it matches, in
file order, so the shipped file puts the release play first, then the plays for one theme or sub-theme, then
the tag plays and last the plays that fit any item. A theme is also tested through its three largest sub-themes, where a repeated fix is not diluted,
and a suggestion drawn from one is led by its name and ticket count. Validation refuses unknown themes, sub-themes, tags,
conditions, fields and placeholders, so a misspelt name cannot make a play silently never fire. It also
refuses a condition with an empty list of names and a `min_tag_rate` that is not above 0 and at most 1, and
offers the nearest name for a misspelt one. A YAML syntax error names the line and what to change there. Without
`playbook.yaml` items are ranked with no suggestions; Rule tuning's Raw YAML tab offers a starter file.
Loading an earlier rules version that has no playbook into the draft keeps the current one.

The shipped playbook cites public guidance only (NIST SP 800-53, 800-63B, 800-40, 800-219, OMB M-22-09 and
similar), named by publication and control. Confirm the current revision before quoting one. Keep
organization policy and internal playbooks in your own rules folder outside this repository: copy
`ticket_analysis/rules/`, edit its `playbook.yaml`, and point the app (Load data, Rules) or `--rules` at it.

The Focus list is in the findings report, the workbook (sheet Focus, with the extra evidence lines in
`more_evidence`) and the HTML snapshot. Repeat assets per theme and sub-theme are in the workbook sheet
"Repeat assets". A spot-check result is in an item's evidence when its theme was marked on Rule tuning for the
loaded files; the command line has no marks, so its reports leave the line out. The report and
the snapshot are refused if they hold personal data, an incident number or an asset ID; the workbook's text
cells are scrubbed like its other sheets.

Saving from the Rule tuning screen writes the new files in place, moves the previous version to
`rules/history/<version>/`, and appends who, when and why to `rules/changelog.yaml`.

## Example rules are not results

The rules in this repository are examples, and their version starts with `example-`. Run on a real export they
give the right ticket total and a plausible ranking with wrong theme counts. So the app uses them only in Demo
mode (see "Rules setup"): outside it, Load data asks for the organization's rules and refuses a folder of example
rules. In Demo mode, when the active rules version starts with `example-` and any loaded file is not the bundled
synthetic export (compared by file hash, so a renamed copy still counts as bundled):

- every screen shows "Example rules are active. These results do not describe real data." until results come
  from other rules;
- every export is marked `EXAMPLE RULES: NOT REAL RESULTS`: the snapshot in its title, heading and a bar that
  stays on screen and on every printed page; the workbook in its title and in row 1 of every sheet, with each
  table's header moved to row 2; the methodology note and findings report in their titles and text; CSV
  downloads in a first column on every row. Downloaded file names start with `EXAMPLE_RULES_`;
- `findings`, `snapshot`, `workbook` and `methodology` exit with status 2 unless `--allow-example-rules` is
  passed, and then write the marked file.

To clear it, load your organization's rules saved under a version that does not start with `example-`, or
convert them into `local/rules/`, which is used whenever no other folder was chosen.

Overview and Focus also warn when the share of all loaded Mac tickets left unclassified (whatever the window
and filters) is above `unclassified_warning_share`, an optional key in `themes.yaml` (default 0.03). Several times the usual share is
what rules that do not fit the data look like.

## Privacy

- The app binds to `127.0.0.1`, usage statistics are off (`.streamlit/config.toml`), and nothing loads from a CDN.
- No ticket data is sent anywhere. Classification is regex rules on purpose.
- Working data is cached in `.cache/` in the project folder, including a copy of the last loaded files so a browser
  refresh can reopen them (from Load data or from any screen); **Clear cached data** on the Load screen deletes all
  of it.
- `local/settings.json` (git-ignored, kept when the cache is cleared) holds the rules folder last chosen and the
  view settings the exports depend on: filter values (site, group, model, platform and tag names), the window length
  (or the last full calendar month or all loaded data by name),
  the Focus level and count, and the release baseline and after lengths. No ticket data. They are applied again on
  a session's first load, and Load data offers **Use the defaults instead**; the CLI export commands use them too.
  It also holds a Rule tuning draft that was not saved (the rule files' text), until it is saved, discarded or
  restored and dismissed, the reports folder, and the ranked lists of the last 12 findings reports (theme and
  sub-theme names, ticket counts and scores).
- When a load replaces the loaded files, the set it replaced is kept in `.cache/` too, for **Go back to the files
  loaded before**.
- Spot-check marks are kept in `.cache/spot_marks.marks`, one store for every load; they name tickets, so they go with the cache.
- The workbook's text cells, the snapshot's and methodology note's filters and file names, and the explorer and
  Spot-check CSVs unless their box says otherwise pass through `privacy.scrub()`: emails and accounts (user@CORP, CORP\user,
  contoso\user, SAM\user, corp.contoso\user, user names after /user:), phone numbers (also glued to a word,
  "call07700900123", with en-dash separators and glued to a time, "555-0123:30"), ticket numbers, IP and MAC addresses (including Cisco dotted and labelled bare
  forms), URL query strings and fragments, user names and passwords in URLs and in //user:pw@host mounts, token and
  secret parameters, password, passphrase, secret, API key, PSK, Wi-Fi, WPA and network key, recovery key, session
  ID and token values (also as DB_PASSWORD=, "password": "x", <password>, <password value="x"/>, --password,
  'password' => x, table cells, "Password (LAPS):", "API key (prod):", "password for X:", "password reset to x" and
  "set the API key to x"), pass/pw labels (DB_PASS=, PW=), passwords given to curl -u (also
  -uuser:pw), net user, net use, sshpass -p, dscl -passwd, security -w and ConvertTo-SecureString, AWS access key IDs,
  Authorization headers under any scheme, Cookie headers (name=value), BitLocker and FileVault recovery keys, JWTs,
  labelled serial numbers and serial columns in tables (PowerShell Format-Table output, markdown pipe tables, HTML
  rows), the user name in home or profile paths (/Users/name, C:\Users\name, \\server\home\name), and people's
  names after a greeting that opens a line ("Hi Jane,"), after a sign-off ("Thanks,\nJane Smith") and in contact
  fields (Caller:, Contact:, Requested by/for:, Reported by:, Opened by:, User name:).
  Asset IDs are kept in the internal workbook and explorer CSV, and redacted from the snapshot and methodology note.
  The explorer's ticket number box shows the listed tickets' numbers to copy (into a problem record or a
  ServiceNow filter); the scrubbed CSV still replaces them.
- Scrubbing is pattern-based and catches the forms listed above. It does not catch a password with no label or
  command around it, a password on the line after a label with no separator, mysql -pX, PIN and one-time codes,
  passphrases of several words (only the first word goes), or a person's name anywhere else in a sentence ("spoke
  to Jane in Finance"). A free-text export can still hold those, which is why the snapshot carries aggregates only.
- The snapshot holds aggregates only. `build_snapshot` refuses to write a file in which any scrub pattern above
  matches, or that holds a loaded asset ID, and a test checks it against every free-text value in the export.
  The check covers release, theme and tag names too, so a four-part version in a release name
  ("Jamf agent 10.4.2.1") reads as an IP address; write it as "Jamf agent 10.4.2 build 1" or similar. The rule
  check refuses such a name when the rules are saved or loaded, so it never gets as far as an export. The findings report gets the same check. Both read the text as a reader sees it, with HTML entities
  and Markdown escapes undone, and also refuse the asset ID shape (two to four capitals, a dash, five or more
  digits: "ISO-27001"). Play text in `playbook.yaml` (suggest, keeps, guidance) goes into both documents, so the
  rule check refuses text either check would flag ("Password: never shared over chat"), loaded asset IDs aside,
  and names the play.

## Tests

```bash
.venv/bin/python -m pytest ticket_analysis/tests
```

Lint with ruff (correctness rules only, set in `ruff.toml`; not in the pinned requirements):

```bash
.venv/bin/python -m pip install ruff
.venv/bin/ruff check .
```

(A `.venv` made by uv has no pip: `uv pip install --python .venv/bin/python ruff`.)

Covers the section 10 pipeline checks (exact match with the reference), a regenerated export
(`--seed 11 --rows 12000`, also timed against the 30 s limit), rule order, a missing column, split
files, scrubbing and the snapshot PII test, plus a headless render of every screen.

`test_rule_corpus.py` runs hand-written service-desk titles against the active rules, because the synthetic export
never uses most real keywords. It encodes what the example rules promise and skips itself when the active rules
version does not start with `example`.

Measured on the synthetic data: 12,000 rows load and classify in about 1.4 s, 50,000 in about 6 s (reading the
Excel file is half of it). Evidence snippets are built when a screen shows them (five per tag on Theme detail, the
open ticket in the explorer), not for every ticket on load, where they took more time than the rest of tagging.

## Layout

```
ticket_analysis/
  pipeline/   load, clean, classify, subthemes, tags, metrics, releases, focus, actions, coverage, privacy, rules, run
  rules/      active YAML rule set, history/ of earlier versions, changelog.yaml
  app/        streamlit_app.py, state.py, charts.py, screens/ (one module per screen)
  export/     findings.py, workbook.py, static_html.py, methodology.py, common.py
  tests/
  acceptance.py   scoring against ground truth, comparison with pinned counts
  convert_rules.py   rules from the onsite tool's schema to this one
synthetic_data/  generator, 6,000-row export (seed 7), ground truth, expected results
rules_example/   kit rules, version example-1
reference/       kit reference pipeline and its results
docs/HANDOFF.md  build spec
docs/screenshots/  README images (scripts/screenshots.py regenerates them)
```

## Decisions on the spec's open questions

- Chart library: Plotly in the app (Streamlit bundles plotly.js, so it works offline). The static
  snapshot uses plain inline SVG so it needs no chart library at all.
- Rule storage: YAML plus `changelog.yaml` and a `history/` copy of every superseded version.
- Snapshot target: static HTML, plus the xlsx workbook as a feed for existing report templates.

## Onsite swap

The organization's rules are in the schema of the onsite tool (a `themes` list with keys, a `tags` list,
`subthemes` keyed by theme key, a `platform` mapping), which differs from this tool's in every file. They are
converted, not copied in.

1. Convert them into `local/rules/` (git-ignored), under a version that does not start with `example-` (see
   "Example rules are not results"). The app, `findings`, `snapshot`, `workbook`, `methodology`, `all` and
   `check --expected` use that folder whenever no other was chosen in the app or named with `--rules`:

   ```bash
   python -m ticket_analysis convert-rules --from <onsite rules folder> --version <version>
   ```

   `--to <folder>` writes them elsewhere instead (outside this repository, or under `local/`).

   The command writes `themes.yaml`, `tags.yaml`, `subthemes.yaml` and `releases.yaml` plus
   `CONVERSION_NOTES.md`, which lists what had no place in this schema, where the two pipelines still behave
   differently, and warnings about these rules. It checks the result with this tool's rule check and refuses
   to replace files in `--to` unless `--overwrite` is given, or to write next to a `mobile.yaml` or
   `playbook.yaml` from another rule set, which would not load with them. It does not write through a link, and
   does not convert over a folder holding versions saved from the app (`changelog.yaml`, `history/`), whose
   current version would be lost. It also refuses source rules it would read
   differently from the onsite tool: a theme key, theme name, tag name or sub-theme block given twice, and a
   single value where the onsite schema has a list. Without `--version` the new version is the source
   `themes.yaml` version followed by `-repo`; a source with no version needs `--version`. Only the mobile and Windows themes leave the Mac analysis
   here; another theme marked out of scope stays a Mac theme, and the notes warn about it. Rule files can hold
   wording close to ticket text, so the converted rules stay onsite.
2. Compare a run with the internal reference analysis. Write the reference counts to `local/expected.yaml`
   (`local/` is git-ignored):

   ```yaml
   window: [2031-01-01, 2031-06-29]   # optional: count only tickets created on these days (both included)
   rows: 6000                         # optional: tickets in the window, every platform
   mac_tickets: 5771                  # optional
   theme_counts:                      # Mac tickets per theme
     Backup: 153
   subtheme_counts:                   # optional: Mac tickets per theme and sub-theme
     Backup: {Backup: 153}
   tag_counts:                        # optional: Mac tickets per tag
     no_response: 139
   ```

   ```bash
   python -m ticket_analysis check --export <export.xlsx> --expected local/expected.yaml
   ```

   It prints every count that differs (got and expected) and exits 0 only when none does. Every name on either
   side is compared, so a theme missing from the file counts as expected 0. A blank sub-theme name stands for
   "Unspecified", which is what the onsite tool leaves blank for a theme with no sub-theme rules. The source
   kit's names `rows_in_window` and `mac_in_scope` are read as `rows` and `mac_tickets`; a file that gives both
   names of one total with different values is refused. Keys the command does not compare are listed under
   `not_compared`.
3. Rules in `local/rules/` need no further step. Rules written elsewhere: point the app at them (Load data,
   Rules) or pass `--rules` to the commands. Load real exports from their own location. They stay out of this repository (`.gitignore` blocks `*.xlsx`).
4. Keep `synthetic_data/` and the tests as CI, so CI never needs real data.

The conversion is tested against the source kit's example rules (`ticket_analysis/tests/fixtures/source_kit`):
converted and run on the bundled export, they reproduce the kit's own ticket totals, all 13 theme counts and all
19 tag counts.

## License

MIT. See [LICENSE](LICENSE).
