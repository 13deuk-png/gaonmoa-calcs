"""Best-effort public-SERP check for gaonmoa.com (stdlib only, no secrets).

This is NOT Search Console: it fetches public search result pages
(Bing first, DuckDuckGo HTML as fallback), looks for gaonmoa.com results,
and records position / not-found / blocked. Public SERP HTML changes often
and may rate-limit cloud IPs, so every keyword is reported with an explicit
status and the run never fails by default (--strict makes blocked/error fail).

Usage:
  python tools/rank_check.py [--keywords tools/keywords.txt] \
      [--out reports/rank_latest.json] [--md-out reports/rank_summary.md] \
      [--delay 2] [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

HOST = "gaonmoa.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def fetch(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}"


def is_blocked(status: int, html: str) -> bool:
    if status in (403, 429):
        return True
    lowered = html.lower()
    return any(marker in lowered for marker in ("captcha", "unusual traffic", "verify you are human"))


def parse_bing(html: str):
    """Ordered result URLs from a Bing SERP (best effort)."""
    urls = []
    blocks = re.findall(r'<li class="b_algo".*?</li>', html, flags=re.S)
    for block in blocks:
        m = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"', block)
        if m:
            urls.append(m.group(1))
    if not urls:
        urls = re.findall(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"', html)
    return urls


def parse_ddg(html: str):
    urls = []
    for m in re.finditer(r'class="result__a"[^>]+href="([^"]+)"', html):
        href = m.group(1)
        # DDG wraps targets in /l/?uddg=<url>
        parsed = urllib.parse.urlparse(href)
        qs = urllib.parse.parse_qs(parsed.query)
        urls.append(qs.get("uddg", [href])[0])
    return urls


def host_of(url: str) -> str:
    try:
        return (urllib.parse.urlparse(url).netloc or "").lower().replace("www.", "")
    except Exception:
        return ""


def check_keyword(keyword: str):
    query = urllib.parse.quote(f"site:{HOST} {keyword}")
    status, html = fetch(f"https://www.bing.com/search?q={query}&count=20")
    engine = "bing"
    urls = parse_bing(html) if status == 200 else []
    if status != 200 or not urls:
        ddg_status, ddg_html = fetch(f"https://html.duckduckgo.com/html/?q={query}")
        ddg_urls = parse_ddg(ddg_html) if ddg_status == 200 else []
        if ddg_urls:
            engine, urls, status, html = "duckduckgo", ddg_urls, ddg_status, ddg_html
    if is_blocked(status, html) and not urls:
        return {"keyword": keyword, "engine": engine, "status": "blocked", "http": status}
    if status == 0:
        return {"keyword": keyword, "engine": engine, "status": "error", "http": status}
    positions = [i + 1 for i, u in enumerate(urls) if host_of(u) == HOST]
    return {
        "keyword": keyword,
        "engine": engine,
        "status": "found" if positions else "not_found",
        "http": status,
        "best_position": positions[0] if positions else None,
        "result_hosts_top5": [host_of(u) for u in urls[:5]],
        "gaonmoa_results": [u for u in urls if host_of(u) == HOST][:5],
    }


def site_index_estimate():
    query = urllib.parse.quote(f"site:{HOST}")
    status, html = fetch(f"https://www.bing.com/search?q={query}&count=10")
    if status != 200 or is_blocked(status, html):
        return {"status": "blocked_or_error", "http": status}
    m = re.search(r"About\s+([\d,]+)\s+results", html) or re.search(r"([\d,]+)\s*results", html)
    urls = parse_bing(html)
    return {
        "status": "ok",
        "http": status,
        "reported_count": m.group(1) if m else None,
        "first_page_gaonmoa_results": sum(1 for u in urls if host_of(u) == HOST),
        "note": "public SERP estimate only; use Search Console for authoritative index counts",
    }


def read_keywords(path: str):
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--keywords", default="tools/keywords.txt")
    ap.add_argument("--out", default="reports/rank_latest.json")
    ap.add_argument("--md-out", default="reports/rank_summary.md")
    ap.add_argument("--delay", type=float, default=2.0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--strict", action="store_true", help="exit 1 if any keyword is blocked/error")
    args = ap.parse_args(argv)

    keywords = read_keywords(args.keywords)
    if args.limit:
        keywords = keywords[: args.limit]
    results = []
    for kw in keywords:
        results.append(check_keyword(kw))
        print(f"{results[-1]['status']:9s} {kw}")
        time.sleep(args.delay)

    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "method": "public SERP snapshot (Bing/DDG), best effort; not Search Console",
        "site_index_estimate": site_index_estimate(),
        "results": results,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["# gaonmoa.com public SERP check (best effort)", "",
             f"- checked_at: {report['checked_at']}",
             f"- site index estimate: {report['site_index_estimate']}", ""]
    lines.append("| keyword | status | best position | engine |")
    lines.append("|---|---|---:|---|")
    for r in results:
        lines.append(f"| {r['keyword']} | {r['status']} | {r.get('best_position') or '-'} | {r.get('engine','-')} |")
    Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.md_out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    if args.strict and any(r["status"] in ("blocked", "error") for r in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
