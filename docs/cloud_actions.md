# Cloud scheduled checks (this repo is PUBLIC — Actions are free)

This repository (`13deuk-png/gaonmoa-calcs`) is public, so GitHub Actions
standard runners are free and unlimited here. Scheduled work that only
needs the live site (`gaonmoa.com`) therefore lives here instead of in the
private `buzz` repository (private Free plan ≈ 2,000 Linux minutes/month).

| Workflow | Schedule | What it does | Secrets |
|---|---|---|---|
| `daily-site-check.yml` | daily 09:17 KST + manual | sitemap 200 check, internal links, title/canonical, JSON-LD & meta warnings, new/removed URL diff vs `reports/sitemap-baseline.txt`; IndexNow-submits changed URLs; artifact + step summary; one deduplicated Issue on errors/new pages | `INDEXNOW_KEY` optional (see below) |
| `weekly-rank-check.yml` | Mondays 10:23 KST + manual | Best-effort public SERP snapshot (Bing/DDG) for `tools/keywords.txt`: found position / not found / blocked, plus a `site:` estimate. Report only, never fails the run | none |
| `cloud-browser.yml` (render job) | daily 09:37 KST + manual | Headless-Chromium render of every `reports/sitemap-baseline.txt` page via `tools/cloud_browser_check.py`: HTTP/title, h1, console errors, navigation timings, text-hash diff vs `reports/render-baseline.json`; viewport screenshots for `tools/cloud_key_pages.txt`; public feed monitor (`tools/cloud_feeds.txt` vs `reports/feed-baseline.json`); best-effort Lighthouse performance on `/`, `/loan`, `/bmi`. Artifact (14d) + summary; deduplicated Issue on HTTP/title errors | none |
| `cloud-browser.yml` (serp job) | Mondays 11:47 KST + manual | Rendered public SERP (Bing → DDG fallback): top-20 results, gaonmoa.com position, blocked/not-found. Best effort, exit 0 | none |

## /go/ links

The daily check only asks whether our site answers each `/go/` link with a
302 to the address in `tools/go_links.txt` (update that file in a PR when a
link is added or changed). An outside 404/410 is an error. An outside bot
block (401/403/429/503) is recorded as unchecked (확인 못 함), not an error,
and is never worked around.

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

## Cloud browser checks (Playwright)

`cloud-browser.yml` moves the browser work off the local PC entirely:
headless Chromium runs on GitHub's runners, so local RAM/CPU load is 0.
Hard rules baked into `tools/cloud_browser_check.py`:

- **Public pages only.** The script rejects non-https URLs, login/auth
  paths, and account hosts (`assert_allowed_url`); render mode only
  visits `gaonmoa.com`. Personal-account logins, cookies, and passwords
  are never used in the cloud — logged-in work stays on the local browser.
- **No CAPTCHA solving or bypass.** Blocked SERP/pages are reported as
  `blocked` and left alone.
- **No secrets.** The jobs need none; nothing secret is printed.

Baselines are committed reviews, refreshed by PR after a reviewed deploy:

```bash
python3 tools/cloud_browser_check.py --mode render --write-baseline   # reports/render-baseline.json
python3 tools/cloud_browser_check.py --mode feeds --write-baseline    # reports/feed-baseline.json
```

Screenshot note: PNG pixels differ between machines (fonts), so the
committed regression signal is the normalized text/title/h1 hash above;
screenshots are evidence in the 14-day artifact, and their recorded
size/dimensions catch blank-render failures.

## Local run

```bash
python3 tools/site_check.py --max-urls 5
python3 tools/indexnow_submit.py --dry-run --from-report reports/latest.json
python3 tools/rank_check.py --limit 2
python3 tools/cloud_browser_check.py --mode render --limit 5 --channel chrome
python3 tools/cloud_browser_check.py --mode serp --limit 2 --channel chrome
python3 tools/cloud_browser_check.py --mode feeds
```
