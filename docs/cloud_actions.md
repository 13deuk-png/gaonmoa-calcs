# Cloud scheduled checks (this repo is PUBLIC — Actions are free)

This repository (`13deuk-png/gaonmoa-calcs`) is public, so GitHub Actions
standard runners are free and unlimited here. Scheduled work that only
needs the live site (`gaonmoa.com`) therefore lives here instead of in the
private `buzz` repository (private Free plan ≈ 2,000 Linux minutes/month).

| Workflow | Schedule | What it does | Secrets |
|---|---|---|---|
| `daily-site-check.yml` | daily 09:17 KST + manual | sitemap 200 check, internal links, title/canonical, JSON-LD & meta warnings, new/removed URL diff vs `reports/sitemap-baseline.txt`; IndexNow-submits changed URLs; artifact + step summary; one deduplicated Issue on errors/new pages | `INDEXNOW_KEY` optional (see below) |
| `weekly-rank-check.yml` | Mondays 10:23 KST + manual | Best-effort public SERP snapshot (Bing/DDG) for `tools/keywords.txt`: found position / not found / blocked, plus a `site:` estimate. Report only, never fails the run | none |

## IndexNow secret (owner / master-claude step)

The IndexNow key file is already live at `https://gaonmoa.com/<key>.txt`
(public by protocol design). To enable submissions, register the same
value once as a repository secret:

`Settings → Secrets and variables → Actions → New repository secret`
→ name `INDEXNOW_KEY`, value = the key file name without `.txt`.

Until then the daily job still runs the site check and reports
"INDEXNOW_KEY secret is not set; skipping" — nothing is posted.
The key value is never printed by the scripts or workflows.

## Baseline maintenance

`reports/sitemap-baseline.txt` is the last reviewed sitemap URL list.
After a site deploy that adds pages, refresh it in a normal PR:

```bash
python3 tools/site_check.py --write-baseline --max-urls 1
```

(Only the baseline file matters from that run; discard the rest.)

## What stays in the private repo

Calculator regression tests and anything needing private files, login
sessions, or local assets stay in `13deuk-png/buzz` (daily 1× ≈ 60–120
of the ≈2,000 private minutes/month). Company documents and personal
secrets never go to either cloud job.

## Local run

```bash
python3 tools/site_check.py --max-urls 5
python3 tools/indexnow_submit.py --dry-run --from-report reports/latest.json
python3 tools/rank_check.py --limit 2
```
