"""Cloud-browser checks for gaonmoa.com (Playwright, public pages only).

Runs in GitHub Actions on the PUBLIC gaonmoa-calcs repo (free standard
runners), so the local PC browser/load is not used. Safety rules:

- Public pages only. Login pages are rejected by assert_allowed_url():
  https only, no login/signin/auth paths, no account hosts. Personal
  account credentials/cookies must never be used with this script;
  logged-in work stays on the local ego browser.
- Captchas are never solved or bypassed. A blocked SERP/page is
  reported as "blocked" and left alone.
- No secrets are read or printed.

Modes:
  render    Visit every URL in reports/sitemap-baseline.txt in headless
            Chromium: status, <title>, h1 count, console/page errors,
            navigation timings, normalized text hash. Key pages (tools/
            cloud_key_pages.txt) also get a viewport screenshot saved
            under reports/cloud-browser/shots/.
  serp      Rendered public SERP snapshot (Bing, DDG fallback) for
            tools/keywords.txt: top results, position of gaonmoa.com,
            blocked/not-found status. Best effort; exit 0 unless --strict.
  feeds     Public RSS/sitemap endpoints from tools/cloud_feeds.txt:
            item titles/links hashed vs reports/feed-baseline.json.
  lighthouse  Fold lighthouse-*.json scores (produced by the workflow's
            Lighthouse step) into the render summary/report.

Usage:
  python3 tools/cloud_browser_check.py --mode render [--limit N]
      [--channel chrome]           # local run against installed Chrome
      [--write-baseline]           # refresh reports/render-baseline.json
  python3 tools/cloud_browser_check.py --mode serp [--limit N] [--strict]
  python3 tools/cloud_browser_check.py --mode feeds [--write-baseline]
  python3 tools/lighthouse... (see --mode lighthouse)

Exit codes: render -> 1 on HTTP/title errors only (console errors and
baseline changes are reported warnings). serp -> 1 only with --strict.
feeds/lighthouse -> 0.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOST = "gaonmoa.com"
UA = "gaonmoa-cloud-browser-check/1.0 (+github-actions public repo)"

BASELINE_URLS = ROOT / "reports" / "sitemap-baseline.txt"
RENDER_BASELINE = ROOT / "reports" / "render-baseline.json"
FEED_BASELINE = ROOT / "reports" / "feed-baseline.json"
KEY_PAGES = ROOT / "tools" / "cloud_key_pages.txt"
FEEDS_FILE = ROOT / "tools" / "cloud_feeds.txt"
KEYWORDS_FILE = ROOT / "tools" / "keywords.txt"
OUT_DIR = ROOT / "reports" / "cloud-browser"

BLOCKED_MARKERS = ("captcha", "verify you are human", "unusual traffic",
                   "are you a robot", "access denied")
LOGIN_HOST_PARTS = ("accounts.", "login.", "member.", "passport.",
                    "nid.", "oauth", "auth.")
LOGIN_PATH_PARTS = ("login", "signin", "sign-in", "join", "auth",
                    "password", "register")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def assert_allowed_url(url: str, allowed_hosts=()) -> str:
    """Reject non-public or login URLs. Returns url unchanged if allowed."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"only https URLs are allowed: {url}")
    host = (parsed.netloc or "").lower()
    if any(part in host for part in LOGIN_HOST_PARTS):
        raise ValueError(f"login/account host rejected: {url}")
    path = parsed.path.lower()
    # Our own public pages have slugs like /password_entropy or
    # /forms/payroll-register, so there only a whole segment counts.
    if host in ("gaonmoa.com", "www.gaonmoa.com"):
        is_login = any(seg in LOGIN_PATH_PARTS for seg in path.split("/"))
    else:
        is_login = any(part in path for part in LOGIN_PATH_PARTS)
    if is_login:
        raise ValueError(f"login/auth path rejected: {url}")
    if allowed_hosts and host not in allowed_hosts:
        raise ValueError(f"host not in allowlist {allowed_hosts}: {url}")
    return url


def load_lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def slugify(path: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", path.strip("/").lower()).strip("-")
    return slug or "home"


def png_dimensions(data: bytes) -> tuple[int, int]:
    """(width, height) from a PNG IHDR chunk, stdlib only."""
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return (0, 0)
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def text_hash(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text or "").strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def is_blocked_text(text: str) -> bool:
    lowered = (text or "").lower()
    return any(marker in lowered for marker in BLOCKED_MARKERS)


def host_of(url: str) -> str:
    return (urllib.parse.urlparse(url).netloc or "").lower().replace("www.", "")


# ---------------------------------------------------------------- feeds --

def parse_feed_items(body: bytes, feed_url: str) -> list[dict]:
    """RSS <item> titles/links, or sitemap <loc> URLs for urlset feeds."""
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return []
    items = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if title or link:
            items.append({"title": title[:200], "link": link})
    if items:
        return items
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    for loc in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc"):
        if loc.text and loc.text.strip():
            items.append({"title": "", "link": loc.text.strip()})
    return items[:500]


def fetch_bytes(url: str, timeout: float = 20.0) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


def run_feeds(write_baseline: bool) -> int:
    feeds = load_lines(FEEDS_FILE)
    baseline = {}
    if FEED_BASELINE.exists() and not write_baseline:
        baseline = json.loads(FEED_BASELINE.read_text(encoding="utf-8"))
    results, changed, fresh = [], [], {}
    for url in feeds:
        try:
            assert_allowed_url(url)
        except ValueError as e:
            results.append({"url": url, "status": "rejected", "error": str(e)})
            continue
        code, body = fetch_bytes(url)
        items = parse_feed_items(body, url) if code == 200 else []
        digest = hashlib.sha256(
            "\n".join(f"{i['title']}|{i['link']}" for i in items).encode()
        ).hexdigest()[:16]
        fresh[url] = {"hash": digest, "count": len(items)}
        old = baseline.get(url)
        state = "new" if old is None else ("same" if old.get("hash") == digest else "changed")
        if state != "same":
            changed.append(f"- {state.upper()} {url} items={len(items)}")
        results.append({"url": url, "http": code, "items": len(items),
                        "hash": digest, "state": state,
                        "sample": items[:5]})
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "feeds_latest.json").write_text(
        json.dumps({"generated_at": now_iso(), "results": results}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    lines = [f"# Public feed monitor — {now_iso()}", "",
             f"Feeds checked: {len(feeds)}; changed/new: {len(changed)}", ""]
    lines += changed or ["- no changes"]
    lines += ["", "Per-feed detail is in feeds_latest.json (artifact)."]
    (OUT_DIR / "feeds_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if write_baseline:
        FEED_BASELINE.write_text(
            json.dumps(fresh, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        print(f"wrote feed baseline ({len(fresh)} feeds)")
    print("\n".join(lines))
    return 0


# --------------------------------------------------------------- render --

def key_page_paths() -> set[str]:
    paths = {"/"}
    for line in load_lines(KEY_PAGES):
        paths.add(line if line.startswith("/") else "/" + line)
    return paths


def run_render(limit: int, write_baseline: bool, channel: str | None, sample: int = 0) -> int:
    from playwright.sync_api import sync_playwright

    urls = [u for u in load_lines(BASELINE_URLS)]
    if sample and sample < len(urls):
        # 하루치 표본: 정렬한 목록을 sample 개씩 나눈 묶음 중 오늘 차례(연중 일수 기준 순환) → 며칠이면 전체를 한 바퀴 돈다.
        srt = sorted(urls)
        groups = [srt[k::max(1, len(srt) // sample)] for k in range(max(1, len(srt) // sample))]
        urls = groups[__import__("datetime").date.today().toordinal() % len(groups)]
    if limit:
        urls = urls[:limit]
    if not urls:
        urls = [f"https://{HOST}/"]
    key_paths = key_page_paths()

    baseline = {}
    if RENDER_BASELINE.exists() and not write_baseline:
        baseline = json.loads(RENDER_BASELINE.read_text(encoding="utf-8"))

    shots_dir = OUT_DIR / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    results, errors, changed = [], [], []
    fresh_baseline = {}

    with sync_playwright() as pw:
        kwargs = {"headless": True, "args": ["--no-sandbox"]}
        if channel:
            kwargs["channel"] = channel
        browser = pw.chromium.launch(**kwargs)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800},
                                    user_agent=UA)
            for url in urls:
                try:
                    assert_allowed_url(url, allowed_hosts=(HOST, "www." + HOST))
                except ValueError as e:
                    errors.append({"url": url, "error": str(e)})
                    continue
                console_errors: list[str] = []

                def on_console(msg, bucket=console_errors):
                    if msg.type != "error":
                        return
                    loc = ""
                    try:
                        loc = (msg.location or {}).get("url") or ""
                    except Exception:
                        loc = ""
                    if "favicon" in (msg.text + loc).lower():
                        return
                    bucket.append((msg.text[:150] + (f" @ {loc}" if loc else ""))[:200])

                def on_pageerror(err, bucket=console_errors):
                    bucket.append(str(err)[:200])

                page.on("console", on_console)
                page.on("pageerror", on_pageerror)
                rec: dict = {"url": url, "console_errors": []}
                try:
                    resp = page.goto(url, wait_until="domcontentloaded",
                                     timeout=30000)
                    page.wait_for_timeout(400)
                    rec["status"] = resp.status if resp else 0
                    rec["title"] = (page.title() or "").strip()[:200]
                    rec["h1"] = page.locator("h1").count()
                    text = ""
                    for sel in ("main", "body"):
                        try:
                            text = page.locator(sel).first.inner_text(timeout=3000)
                            if text.strip():
                                break
                        except Exception:
                            continue
                    rec["text_len"] = len(text.strip())
                    rec["text_hash"] = text_hash(text)
                    try:
                        timing = page.evaluate(
                            """() => { const n = performance.getEntriesByType('navigation')[0];
                            return n ? {domContentLoaded: Math.round(n.domContentLoadedEventEnd),
                            load: Math.round(n.loadEventEnd),
                            responseEnd: Math.round(n.responseEnd)} : {}; }""")
                        rec["timing_ms"] = timing or {}
                    except Exception:
                        rec["timing_ms"] = {}
                    path = urllib.parse.urlparse(url).path or "/"
                    if path in key_paths:
                        shot = shots_dir / f"{slugify(path)}.png"
                        data = page.screenshot(path=str(shot))
                        w, h = png_dimensions(data)
                        rec["screenshot"] = {"file": shot.name, "bytes": len(data),
                                             "width": w, "height": h}
                except Exception as e:
                    rec["status"] = 0
                    rec["error"] = f"{type(e).__name__}: {e}"[:300]
                finally:
                    page.remove_listener("console", on_console)
                    page.remove_listener("pageerror", on_pageerror)
                rec["console_errors"] = console_errors[:10]
                results.append(rec)
                fresh_baseline[url] = {"title": rec.get("title", ""),
                                       "h1": rec.get("h1", 0),
                                       "text_hash": rec.get("text_hash", "")}
                if rec.get("status") != 200:
                    errors.append({"url": url, "error": f"HTTP {rec.get('status')}"})
                elif not rec.get("title"):
                    errors.append({"url": url, "error": "missing <title>"})
                old = baseline.get(url)
                if old and not write_baseline:
                    if old.get("text_hash") != rec.get("text_hash") or old.get("title") != rec.get("title"):
                        changed.append(url)
        finally:
            browser.close()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    report = {"generated_at": now_iso(), "pages": len(results),
              "errors": errors, "changed_vs_baseline": changed,
              "results": results}
    (OUT_DIR / "latest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    console_warn = sum(1 for r in results if r.get("console_errors"))
    lines = [f"# Cloud render check — {now_iso()}", "",
             f"Pages visited: {len(results)} / {len(urls)}",
             f"Errors (HTTP/title): {len(errors)}",
             f"Pages with console errors: {console_warn}",
             f"Changed vs render baseline: {len(changed)}",
             f"Screenshots (key pages): {sum(1 for r in results if r.get('screenshot'))}",
             "", "## Errors"]
    lines += [f"- {e['url']} — {e['error']}" for e in errors[:30]] or ["- none"]
    lines += ["", "## Changed vs baseline (warning only; refresh baseline via PR)"]
    lines += [f"- {u}" for u in changed[:30]] or ["- none"]
    lines += ["", "Detail: latest.json; screenshots in shots/ (artifact)."]
    (OUT_DIR / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    detail = [f"- ERROR {e['url']} — {e['error']}" for e in errors[:20]]
    detail += ["- Refresh reports/render-baseline.json in a PR after a reviewed deploy."] if changed else []
    (OUT_DIR / "issue_detail.md").write_text("\n".join(detail), encoding="utf-8")
    if write_baseline:
        RENDER_BASELINE.write_text(
            json.dumps(fresh_baseline, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        print(f"wrote render baseline ({len(fresh_baseline)} pages)")
    print("\n".join(lines))
    return 1 if errors else 0


# ----------------------------------------------------------------- serp --

def parse_serp_results(raw: list[dict]) -> list[dict]:
    out, seen = [], set()
    for item in raw:
        url = (item.get("url") or "").strip()
        if url and url not in seen:
            seen.add(url)
            out.append({"url": url, "title": (item.get("title") or "").strip()[:200]})
    return out[:20]


def serp_position(results: list[dict]) -> int | None:
    for i, r in enumerate(results, 1):
        if host_of(r["url"]) == HOST:
            return i
    return None


def run_serp(limit: int, strict: bool, channel: str | None) -> int:
    from playwright.sync_api import sync_playwright

    keywords = load_lines(KEYWORDS_FILE)
    if limit:
        keywords = keywords[:limit]
    rows = []
    with sync_playwright() as pw:
        kwargs = {"headless": True, "args": ["--no-sandbox"]}
        if channel:
            kwargs["channel"] = channel
        browser = pw.chromium.launch(**kwargs)
        try:
            page = browser.new_page(user_agent=UA, locale="ko-KR")
            for kw in keywords:
                query = urllib.parse.quote(f"site:{HOST} {kw}")
                row: dict = {"keyword": kw, "engine": "bing", "results": []}
                try:
                    resp = page.goto(f"https://www.bing.com/search?q={query}&count=20",
                                     wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(1200)
                    text = page.locator("body").first.inner_text(timeout=5000)
                    raw = page.evaluate(
                        """() => Array.from(document.querySelectorAll('li.b_algo h2 a, #b_results h2 a'))
                        .map(a => ({url: a.href, title: a.innerText || ''}))""")
                    results = parse_serp_results(raw)
                    if (resp and resp.status in (403, 429)) or (is_blocked_text(text) and not results):
                        row.update(status="blocked", http=resp.status if resp else 0)
                    elif results:
                        row.update(status="ok", http=resp.status if resp else 0,
                                   results=results, position=serp_position(results))
                    else:
                        # DDG HTML fallback (public page, no bypass)
                        resp2 = page.goto(f"https://html.duckduckgo.com/html/?q={query}",
                                          wait_until="domcontentloaded", timeout=30000)
                        page.wait_for_timeout(800)
                        text2 = page.locator("body").first.inner_text(timeout=5000)
                        raw2 = page.evaluate(
                            """() => Array.from(document.querySelectorAll('a.result__a'))
                            .map(a => ({url: a.href, title: a.innerText || ''}))""")
                        results2 = parse_serp_results(raw2)
                        row["engine"] = "duckduckgo"
                        if is_blocked_text(text2) and not results2:
                            row.update(status="blocked", http=resp2.status if resp2 else 0)
                        elif results2:
                            row.update(status="ok", http=resp2.status if resp2 else 0,
                                       results=results2, position=serp_position(results2))
                        else:
                            row.update(status="not_found", http=resp2.status if resp2 else 0)
                except Exception as e:
                    row.update(status="error", error=f"{type(e).__name__}: {e}"[:200])
                rows.append(row)
                time.sleep(1.5)  # be gentle with public search endpoints
        finally:
            browser.close()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ok = [r for r in rows if r.get("status") == "ok"]
    blocked = [r for r in rows if r.get("status") == "blocked"]
    lines = [f"# Rendered public SERP check (best effort) — {now_iso()}", "",
             f"Keywords: {len(rows)}; ok: {len(ok)}; blocked: {len(blocked)}",
             "This is a public-page snapshot, not Search Console. Blocked "
             "results are reported, never bypassed.", ""]
    for r in rows:
        pos = r.get("position")
        lines.append(f"- [{r.get('status')}] {r['keyword']} "
                     f"({r.get('engine')}) position={pos if pos else '-'}")
    (OUT_DIR / "serp_latest.json").write_text(
        json.dumps({"generated_at": now_iso(), "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (OUT_DIR / "serp_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    if strict and any(r.get("status") in ("blocked", "error") for r in rows):
        return 1
    return 0


# ------------------------------------------------------------ lighthouse --

def run_lighthouse(dirpath: Path) -> int:
    scores = []
    for path in sorted(dirpath.glob("lighthouse-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        cats = data.get("categories") or {}
        perf = (cats.get("performance") or {}).get("score")
        audits = data.get("audits") or {}
        def val(key):
            d = audits.get(key) or {}
            v = d.get("numericValue")
            return round(v) if isinstance(v, (int, float)) else None
        scores.append({"file": path.name,
                       "url": (data.get("finalUrl") or data.get("requestedUrl") or ""),
                       "performance": round(perf * 100) if isinstance(perf, (int, float)) else None,
                       "lcp_ms": val("largest-contentful-paint"),
                       "cls": (audits.get("cumulative-layout-shift") or {}).get("numericValue")})
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    section = ["", "## Lighthouse (performance)", ""]
    section += [f"- {s['url'] or s['file']}: performance={s['performance']} "
                f"LCP={s['lcp_ms']}ms CLS={s['cls']}" for s in scores] or ["- no lighthouse report produced"]
    summary = OUT_DIR / "summary.md"
    if summary.exists():
        summary.write_text(summary.read_text(encoding="utf-8").rstrip() + "\n"
                           + "\n".join(section) + "\n", encoding="utf-8")
    latest = OUT_DIR / "latest.json"
    if latest.exists():
        try:
            report = json.loads(latest.read_text(encoding="utf-8"))
            report["lighthouse"] = scores
            latest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    print("\n".join(section))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mode", choices=["render", "serp", "feeds", "lighthouse"],
                    default="render")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--sample", type=int, default=0,
                    help="render: visit only ~N rotating pages today (full sweep: omit; used on weekdays to cut load on the site)")
    ap.add_argument("--strict", action="store_true",
                    help="serp: fail on blocked/error rows")
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--channel", default=None,
                    help="Playwright browser channel (e.g. chrome for local runs)")
    ap.add_argument("--lighthouse-dir", default=str(OUT_DIR))
    args = ap.parse_args()
    if args.mode == "render":
        return run_render(args.limit, args.write_baseline, args.channel, args.sample)
    if args.mode == "serp":
        return run_serp(args.limit, args.strict, args.channel)
    if args.mode == "feeds":
        return run_feeds(args.write_baseline)
    return run_lighthouse(Path(args.lighthouse_dir))


if __name__ == "__main__":
    sys.exit(main())
