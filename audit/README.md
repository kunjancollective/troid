# The calculator audit

troid's desk sizes a trade in the reader's browser. Once a week, and on every pull request that touches the desk,
an independent model re-derives every figure the desk shows and compares them, case by case, on the page as built.
The audit is not written by the thing it audits: the model reads `firms.json` and first principles, never the desk's
code (`render()` in `web/templates/index.html`, `web/public/desk2.js`, `backtest/regions.py`), and imports nothing of
the desk's or the generators'. (HANDOFF-calculator-audit, 29 Sep 2026.)

| file | what |
|---|---|
| `SPEC.md` | The contract: the handoff's fixes stated precisely enough that the desk and the model could be written by different hands from the same text, and compared. They were. |
| `model.py` | The model: `rules(firm, product)` from `firms.json`, `model(firm, product, inputs)` for every figure. Seeded from the owner-reviewed `calc_audit_seed.py`; the changes the handoff's F1–F7 and D6 require are listed in its docstring. |
| `provenance.py` | Which rules the desk sizes with, the source `firms.json` records for each and the date troid read it: the report's unsourced, pending and stale lists, and the range the desk's "Rules read" line must show. |
| `cases.py` | The seed's 23 edge cases and a named regression for each fix, each pinned to figures worked by hand; the desk's grid (six rows) on every product it offers; 1,000 random cases seeded by the ISO week. |
| `run.py` | Serves the built site, drives the English desk and the right-to-left `/ar` (a draft preview built for the run) in Chromium, compares, runs the data checks, and writes `web/public/audit.json` and `reports/<week>.md`. |
| `reports/` | One report a week, committed with `audit.json` and the home page's line built from it, through a pull request the Sunday run opens (`.github/workflows/audit.yml`). |

## Running it

```bash
python3 audit/cases.py                         # the model against its pinned figures; no browser
python3 audit/run.py --no-write                # this ISO week's audit, printed; nothing written
python3 audit/run.py --week 2026-W40           # a week again, exactly; writes audit.json and reports/2026-W40.md
python3 audit/run.py --no-write --revert all   # diagnosis: the model with the seed's derivations
```

It needs Playwright's Chromium (`/opt/pw-browsers/chromium` where it exists, Playwright's own otherwise) and jinja2 for
the `/ar` preview. It exits 0 when every check passed, 1 on any mismatch, and 2 when it couldn't run: a bad argument,
a pinned figure the model misses, a page with no desk, an `/ar` preview that won't build, a browser that won't start,
any crash. A 2 writes nothing. The workflow counts a run as written only when this week's `audit.json` and report are
both on disk and `audit.json` names the week.

A check is one case on one page (its verdict and every figure it shows: the working table, the readout's six cells
and the line under each, the verdict sentence and line, the binding limit by name, the circuit breakers and their
order, and the notes that carry a figure), plus each data check: the page's inline
`FIRMS` equals `firms.json` for every calc field of every product, and every rule the desk sizes with is cited with its
source in the provenance block, or named in "Source not yet recorded for …", as `firms.json` records it. The report
also lists the rules with no recorded source, the pending rules, and read dates older than 45 days.

Each mismatch is labelled with the handoff items that account for it: the smallest set of items whose earlier
(the seed's) derivation makes the page match. The label helps read a report; it never decides a check. `--revert`
runs the whole audit on those earlier derivations, to show the harness is otherwise clean; it writes nothing.

## Setting up (once, in the repository's settings)

The Sunday run commits to `audit/<week>` and opens a pull request with the workflow's own token. One setting makes
that work; a second would make "a pull request with a failing audit can't merge" hold, and waits (below):

- **Settings > Actions > General > Workflow permissions**: turn on "Allow GitHub Actions to create and approve pull
  requests". It is off by default, and in an organisation the organisation's setting must allow it too. Without it
  `gh pr create` is refused: the week's audit waits on its branch, and the run opens an issue that says the pull
  request wasn't opened (a week with mismatches always did; a week that passed does too since 2026-10-12, after
  2026-W41 passed, waited on its branch, and left the desk's line on W40 with nothing but a red run to say so).
  On 2026-10-12 it was off: W41's run was refused at `gh pr create`.
- **Settings > Rules (or Branches) on `main`**: require the status check `audit` (the workflow's job). Not yet: the
  owner decided on 30 Sep 2026 to leave it optional until after launch. Until then a pull request whose audit failed
  shows a red check but can still be merged. When it is required, shadow.yml, calendar.yml and data.yml (which push
  straight to main) need a bypass.

GitHub holds the checks of a pull request that a workflow opened until someone with write access approves them: on
each week's pull request `tests`, `verify` and `audit` wait, with no jobs, until the owner presses "Approve workflows to
run" in its merge box. That is GitHub's rule for the workflow's own token, not a setting here, and nothing here works
around it: W49, W51 and W52 were merged with none of the three run. The publish job starts one more run of the audit on
the branch, which needs no approval.

A week run again replaces the branch only while it holds nothing but troid-audit's own commits: a commit anyone else
pushed to `audit/<week>` stops the run with an error, and the push is leased on the commit it read, so a branch that
moved meanwhile is refused too.

## Changing the model

A change to the model's derivations needs the owner's review, and a mismatch is never a reason for one. When the desk
and the model disagree, which is wrong is settled against the firm's documents and the handoff, not by editing
whichever is easier. When the desk changes on purpose, the handoff says how first (and `SPEC.md` pins it down), then
the desk and the model follow it separately, and the change is listed in the model's docstring with the item that requires it. A figure worked by
hand goes in `cases.py` as a pin, and `run.py` refuses to drive a page until the model meets every pin.

## On the desk

The build writes the line under the desk from `web/public/audit.json` as built (`backtest/regions.py` `desk_audit`, ISO
date first), so a reader or a crawler without the script sees it, and `web/public/audit.js` brings it up to the latest
`/audit.json`: "Calculators audited 4 Oct 2026 · 1,023 checks passed · report", or "… mismatches found: 2 · report",
linked to the week's report on GitHub. The line is hidden while no `audit.json` holds together, and a file the script
can't read leaves the built line as it is; an old audit shows its date as it is. `audit.json` lists the published pages
it drove under `pages` and a draft driven as a preview (Arabic) by its language under `previews`. "Rules read …" is a separate
claim, on its own line, written at build time from `firms.json`. `web/i18n/site.json` `calc_audit` takes both off the
page. Tests: `python web/test_audit_line.py`; `backtest/verify_claims.py` holds `audit.json` to its report and the
rules line to `firms.json`.

The week's pull request carries the page as well as `audit.json`, so main never holds one week's file and another
week's line. After the audit job has read the desk, never before, the publish job runs
`python3 backtest/site_build.py --audit-line`: the line on the home page as the build writes it, the page's entry in
`sitemap.xml`, and nothing else a build at that hour might change (the status light gone still, a new calendar read).
Until 2026-12-28 the workflow committed `audit.json` and the report alone: merged so, W49, W51 and W52 each left the
page a week behind, and `web/test_audit_line.py` red on every pull request, until the next shadow run built it. If the
home page's text changes on main while a week's pull request waits, the two conflict: run the week again by hand
(Actions > audit > Run workflow, with its week), which rebuilds the branch from main.

The line moves only when a week's pull request is merged. `.github/workflows/audit-age.yml` reads main's `audit.json`
once a day and, past 8 days old, opens an issue ("audit line stale: still on <week> (<date>)") naming the audit pull
requests still open, or saying none is, once for each week the line is stuck on; it closes the issue when a newer week
is on main. 2026-W45 and W46 both passed and opened their pull requests, neither was merged, and the line stayed on W44
for 14 days with no issue, because the publish job opens one only for mismatches or a pull request it couldn't open.
