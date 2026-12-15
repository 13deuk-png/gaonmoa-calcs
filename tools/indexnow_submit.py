"""Submit changed gaonmoa.com URLs to IndexNow (stdlib only).

The IndexNow key is read ONLY from the INDEXNOW_KEY environment variable
(in GitHub Actions: the repository secret of the same name). It is never
printed. The key file must already be live at
https://gaonmoa.com/<key>.txt (it is public by protocol design); this
script verifies that before posting, and posts nothing if the secret is
missing or does not match the live key file.

Usage:
  python tools/indexnow_submit.py --dry-run --from-report reports/latest.json
  python tools/indexnow_submit.py --from-report reports/latest.json   # new URLs only
  python tools/indexnow_submit.py --all                               # whole sitemap
  python tools/indexnow_submit.py --url https://gaonmoa.com/salary

Exit codes: 0 ok / skipped-nothing-to-do, 2 key missing or mismatch, 1 HTTP failure.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

HOST = "gaonmoa.com"
BASE = f"https://{HOST}"
ENDPOINT = "https://api.indexnow.org/indexnow"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
UA = "gaonmoa-indexnow/1.0 (+github-actions public repo)"
BATCH = 500


def normalize(url: str):
    u = (url or "").strip()
    if not u:
        return None
    if u.startswith("/"):
        u = BASE + u
    p = urlparse(u)
    if p.netloc not in (HOST, "www." + HOST):
        return None
    path = re.sub(r"/index\.html$", "/", p.path or "/")
    path = re.sub(r"\.html$", "", path)
    return f"https://{HOST}{path}"


def dedupe(urls):
    out, seen = [], set()
    for u in urls:
        n = normalize(u)
        if n and n not in seen:
            seen.add(n)
            out.append(n)
    return out


def sitemap_urls(sitemap_url: str):
    req = urllib.request.Request(sitemap_url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
    root = ET.fromstring(body)
    return [(el.text or "").strip() for el in root.findall(".//sm:loc", NS) if el.text]


def collect(args):
    raw = []
    if args.from_report:
        report = json.loads(Path(args.from_report).read_text(encoding="utf-8"))
        raw += report.get("new_urls", [])
    if args.urls_file:
        raw += [ln.strip() for ln in Path(args.urls_file).read_text(encoding="utf-8").splitlines()
                if ln.strip() and not ln.strip().startswith("#")]
    raw += args.url or []
    if args.all:
        raw += sitemap_urls(args.sitemap_url)
    return dedupe(raw)


def key_is_live(key: str) -> bool:
    loc = f"{BASE}/{key}.txt"
    try:
        req = urllib.request.Request(loc, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", "replace").strip() == key
    except Exception as e:
        print(f"key file check failed ({loc}): {type(e).__name__}")
        return False


def post_batch(key: str, batch):
    payload = json.dumps({
        "host": HOST,
        "key": key,
        "keyLocation": f"{BASE}/{key}.txt",
        "urlList": batch,
    }).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT, data=payload, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sitemap-url", default=f"{BASE}/sitemap.xml")
    ap.add_argument("--from-report", default="", help="site_check report JSON; submits its new_urls")
    ap.add_argument("--urls-file", default="")
    ap.add_argument("--url", action="append", default=[])
    ap.add_argument("--all", action="store_true", help="submit every sitemap URL")
    ap.add_argument("--dry-run", action="store_true", help="list URLs only; no key needed, no POST")
    args = ap.parse_args(argv)

    urls = collect(args)
    print(f"urls to submit: {len(urls)}")
    for u in urls[:20]:
        print(f"  {u}")
    if len(urls) > 20:
        print(f"  ... and {len(urls) - 20} more")
    if args.dry_run:
        print("dry-run: no POST sent")
        return 0
    if not urls:
        print("nothing to submit (no new URLs); skipping")
        return 0

    key = os.environ.get("INDEXNOW_KEY", "").strip()
    if not key:
        print("INDEXNOW_KEY secret is not set; skipping submission (report-only run)")
        return 2
    if not key_is_live(key):
        print("INDEXNOW_KEY does not match the live key file; refusing to post")
        return 2

    failures = 0
    for i in range(0, len(urls), BATCH):
        batch = urls[i:i + BATCH]
        status = post_batch(key, batch)
        print(f"batch {i // BATCH + 1}: {len(batch)} urls -> HTTP {status}")
        if status not in (200, 202):
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
