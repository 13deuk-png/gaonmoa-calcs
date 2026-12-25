"""gaonmoa.com live site check (stdlib only, no secrets).

Checks, against the live site:
  1. every URL in sitemap.xml answers 200
  2. internal links found on those pages point at live URLs
  3. each page has <title> and a self canonical on gaonmoa.com
  4. warnings only: missing meta description, missing JSON-LD, h1 count != 1
  5. new/removed sitemap URLs versus a committed baseline file
  6. /go/ links: our site answers 302 to the address listed in
     tools/go_links.txt. Outside 404/410 is an error; an outside bot block
     (401/403/429/503) is recorded as "unchecked", never worked around.

Usage:
  python tools/site_check.py [--base https://gaonmoa.com] \
      [--baseline reports/sitemap-baseline.txt] [--out reports/latest.json] \
      [--md-out reports/summary.md] [--max-urls N]

Exit code: 0 = ok, 1 = errors found (warnings and new URLs alone do not fail).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

HOST = "gaonmoa.com"
UA = "gaonmoa-site-check/1.0 (+github-actions public repo)"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
GO_PREFIX = f"https://{HOST}/go/"
GO_LINKS = Path(__file__).resolve().parent / "go_links.txt"
BLOCKED_CODES = (401, 403, 429, 503)
# Outside hosts that drop/timeout GitHub runner IPs (verified to work from a
# normal network). Only a network-level failure (HTTP 0) is softened for them.
BOT_BLOCKING_HOSTS = ("happycampus.com",)


def fetch(url: str, timeout: float = 20.0):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


def fetch_retry(url: str):
    code, body = fetch(url)
    if code != 200:
        time.sleep(2)
        code, body = fetch(url)
    return code, body


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_redirect(url: str, timeout: float = 20.0):
    """Return (status, Location) without following the redirect."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=timeout) as r:
            return r.status, ""
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location") or ""
    except Exception:
        return 0, ""


def load_go_links(path: Path = GO_LINKS) -> dict:
    """{our /go/ URL: expected outside URL} from "path url" lines."""
    table = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and not line.startswith("#"):
            table[f"https://{HOST}{parts[0]}"] = parts[1]
    return table


def check_go_link(url: str, expected):
    """Return (state, message); state is "ok", "error" or "unchecked"."""
    if not expected:
        return "error", "/go/ link is not listed in tools/go_links.txt"
    code, location = fetch_redirect(url)
    if code != 302:
        time.sleep(2)
        code, location = fetch_redirect(url)
    if code != 302:
        return "error", f"HTTP {code} (expected 302)"
    if location != expected:
        return "error", f"302 to unexpected address {location}"
    code, _ = fetch(location)
    if code in BLOCKED_CODES:
        return "unchecked", f"outside site blocked automated access: HTTP {code} {location}"
    if not 200 <= code < 300:
        for _ in range(2):
            time.sleep(3)
            code, _ = fetch(location)
            if 200 <= code < 300 or code in BLOCKED_CODES:
                break
    if 200 <= code < 300:
        return "ok", ""
    if code in BLOCKED_CODES:
        return "unchecked", f"outside site blocked automated access: HTTP {code} {location}"
    host = urlparse(location).netloc.lower()
    if code == 0 and any(host == h or host.endswith("." + h) for h in BOT_BLOCKING_HOSTS):
        return "unchecked", f"outside site unreachable from runner (HTTP 0, known bot-blocking host): {location}"
    return "error", f"outside HTTP {code} {location}"


def parse_sitemap(body: bytes, base: str):
    """Return (urls, lastmod_by_url). Handles urlset and sitemapindex."""
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return [], {}
    urls, lastmod = [], {}
    for loc in root.findall(".//sm:loc", NS):
        text = (loc.text or "").strip()
        if not text:
            continue
        if text.endswith(".xml"):
            _, sub = fetch_retry(text)
            sub_urls, sub_lastmod = parse_sitemap(sub, base)
            urls.extend(sub_urls)
            lastmod.update(sub_lastmod)
        else:
            urls.append(text)
    for url_el in root.findall(".//sm:url", NS):
        loc = url_el.find("sm:loc", NS)
        lm = url_el.find("sm:lastmod", NS)
        if loc is not None and loc.text and lm is not None and lm.text:
            lastmod[loc.text.strip()] = lm.text.strip()
    return urls, lastmod


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self.meta_desc = False
        self.canonical = ""
        self.has_jsonld = False
        self.h1 = 0
        self.links = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "meta" and (a.get("name") or "").lower() == "description" and a.get("content"):
            self.meta_desc = True
        elif tag == "link" and (a.get("rel") or "").lower() == "canonical" and a.get("href"):
            self.canonical = a["href"].strip()
        elif tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self.has_jsonld = True
        elif tag == "h1":
            self.h1 += 1
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"].strip())

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def parse_page(body: bytes) -> PageParser:
    p = PageParser()
    try:
        p.feed(body.decode("utf-8", "replace"))
    except Exception:
        pass
    return p


def normalize_internal(href: str, page_url: str):
    """Return absolute gaonmoa.com URL for an internal href, else None."""
    if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
        return None
    absolute = urljoin(page_url, href)
    parsed = urlparse(absolute)
    if parsed.netloc not in (HOST, "www." + HOST):
        return None
    path = re.sub(r"/index\.html$", "/", parsed.path or "/")
    path = re.sub(r"\.html$", "", path)
    return f"https://{HOST}{path}"


def check_page(url: str):
    code, body = fetch_retry(url)
    result = {"url": url, "status": code, "errors": [], "warnings": [], "links": []}
    if code != 200:
        result["errors"].append(f"HTTP {code}")
        return result
    if url.endswith(".xml") or url.endswith(".txt"):
        return result
    page = parse_page(body)
    if not page.title.strip():
        result["errors"].append("missing <title>")
    if not page.canonical:
        result["errors"].append("missing canonical")
    elif urlparse(page.canonical).netloc not in (HOST, "www." + HOST):
        result["errors"].append(f"canonical host is not {HOST}: {page.canonical}")
    if not page.meta_desc:
        result["warnings"].append("missing meta description")
    if not page.has_jsonld:
        result["warnings"].append("missing JSON-LD schema")
    if page.h1 != 1:
        result["warnings"].append(f"h1 count = {page.h1}")
    seen = set()
    for href in page.links:
        internal = normalize_internal(href, url)
        if internal and internal not in seen:
            seen.add(internal)
            result["links"].append(internal)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default=f"https://{HOST}")
    ap.add_argument("--sitemap-url", default=f"https://{HOST}/sitemap.xml")
    ap.add_argument("--baseline", default="reports/sitemap-baseline.txt")
    ap.add_argument("--out", default="reports/latest.json")
    ap.add_argument("--md-out", default="reports/summary.md")
    ap.add_argument("--max-urls", type=int, default=0, help="0 = all")
    ap.add_argument("--write-baseline", action="store_true",
                    help="overwrite baseline with current sitemap (manual maintenance)")
    args = ap.parse_args(argv)

    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    code, body = fetch_retry(args.sitemap_url)
    if code != 200:
        print(f"sitemap fetch failed: HTTP {code} {args.sitemap_url}", file=sys.stderr)
        return 1
    urls, lastmod = parse_sitemap(body, args.base)
    urls = sorted(dict.fromkeys(urls))
    full_sitemap_set = set(urls)
    if args.max_urls:
        urls = urls[: args.max_urls]

    with ThreadPoolExecutor(max_workers=8) as ex:
        pages = list(ex.map(check_page, urls))

    errors = [{"url": p["url"], "error": e} for p in pages for e in p["errors"]]
    warnings = [{"url": p["url"], "warning": w} for p in pages for w in p["warnings"]]

    # Internal-link targets that are not in the sitemap get one extra probe.
    sitemap_set = set(urls)
    extra = sorted({link for p in pages for link in p["links"]} - sitemap_set)
    broken_extra, unchecked = [], []
    go_table = load_go_links()
    for link in (u for u in extra if u.startswith(GO_PREFIX)):
        state, message = check_go_link(link, go_table.get(link))
        if state == "error":
            broken_extra.append({"url": link, "error": message})
        elif state == "unchecked":
            unchecked.append({"url": link, "reason": message})
    others = [u for u in extra if not u.startswith(GO_PREFIX)]
    if others:
        with ThreadPoolExecutor(max_workers=8) as ex:
            for link, (extra_code, _) in zip(others, ex.map(fetch_retry, others)):
                if extra_code != 200:
                    broken_extra.append({"url": link, "error": f"HTTP {extra_code} (linked, not in sitemap)"})
    errors.extend(broken_extra)

    baseline_path = Path(args.baseline)
    baseline = set()
    if baseline_path.exists():
        baseline = {ln.strip() for ln in baseline_path.read_text(encoding="utf-8").splitlines() if ln.strip()}
    new_urls = sorted(full_sitemap_set - baseline) if baseline else []
    removed_urls = sorted(baseline - full_sitemap_set) if baseline else []

    if args.write_baseline:
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text("\n".join(sorted(full_sitemap_set)) + "\n", encoding="utf-8")
        print(f"baseline written: {baseline_path} ({len(full_sitemap_set)} urls)")

    report = {
        "checked_at": started,
        "base": args.base,
        "sitemap_url_count": len(urls),
        "pages_ok": sum(1 for p in pages if p["status"] == 200),
        "errors": errors,
        "warnings": warnings,
        "unchecked": unchecked,
        "extra_linked_not_in_sitemap": extra,
        "new_urls": new_urls,
        "removed_urls": removed_urls,
        "recent_lastmod": {u: lastmod[u] for u in sorted(lastmod)[:200] if u in sitemap_set},
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    md = [
        "# gaonmoa.com site check",
        "",
        f"- checked_at: {started}",
        f"- sitemap URLs: {len(urls)} / HTTP 200: {report['pages_ok']}",
        f"- errors: {len(errors)} / warnings: {len(warnings)} / unchecked: {len(unchecked)}",
        f"- new sitemap URLs vs baseline: {len(new_urls)} / removed: {len(removed_urls)}",
        "",
    ]
    if errors:
        md.append("## Errors\n")
        md += [f"- {e['url']} — {e['error']}" for e in errors[:50]]
        md.append("")
    if unchecked:
        md.append("## Unchecked (확인 못 함)\n")
        md += [f"- {u['url']} — {u['reason']}" for u in unchecked]
        md.append("")
    if warnings:
        md.append("## Warnings (first 50)\n")
        md += [f"- {w['url']} — {w['warning']}" for w in warnings[:50]]
        md.append("")
    if new_urls:
        md.append("## New URLs (IndexNow candidates)\n")
        md += [f"- {u}" for u in new_urls[:100]]
        md.append("")
    if Path(args.md_out).name:
        md_path = Path(args.md_out)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text("\n".join(md), encoding="utf-8")

    print("\n".join(md))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
