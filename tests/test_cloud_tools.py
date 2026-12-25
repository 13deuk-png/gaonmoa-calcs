"""Offline unit tests for tools/ cloud checks. No network, no secrets."""
import importlib.util
import pathlib
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


site_check = load("site_check")
indexnow = load("indexnow_submit")
rank_check = load("rank_check")

SAMPLE_HTML = b"""<html><head>
<title>Salary</title>
<meta name="description" content="desc">
<link rel="canonical" href="https://gaonmoa.com/salary">
<script type="application/ld+json">{}</script>
</head><body><h1>x</h1>
<a href="/loan">loan</a><a href="https://example.com/out">out</a>
<a href="/guides/loan.html">guide</a><a href="#frag">frag</a>
</body></html>"""


class TestSiteCheckParsing(unittest.TestCase):
    def test_parse_page_fields(self):
        page = site_check.parse_page(SAMPLE_HTML)
        self.assertEqual(page.title.strip(), "Salary")
        self.assertEqual(page.canonical, "https://gaonmoa.com/salary")
        self.assertTrue(page.meta_desc)
        self.assertTrue(page.has_jsonld)
        self.assertEqual(page.h1, 1)

    def test_internal_links_only(self):
        page = site_check.parse_page(SAMPLE_HTML)
        links = [site_check.normalize_internal(h, "https://gaonmoa.com/salary") for h in page.links]
        links = [x for x in links if x]
        self.assertEqual(links, ["https://gaonmoa.com/loan", "https://gaonmoa.com/guides/loan"])


class TestGoLinks(unittest.TestCase):
    URL = "https://gaonmoa.com/go/report-set"
    OUT = "https://payhip.com/b/fWxpy"

    def run_check(self, ours=(302, OUT), outside=200, expected=OUT):
        with mock.patch.object(site_check, "fetch_redirect", return_value=ours), \
             mock.patch.object(site_check, "fetch", return_value=(outside, b"")), \
             mock.patch.object(site_check.time, "sleep"):
            return site_check.check_go_link(self.URL, expected)[0]

    def test_ok(self):
        self.assertEqual(self.run_check(), "ok")

    def test_outside_block_is_unchecked(self):
        for code in (403, 429, 503):
            self.assertEqual(self.run_check(outside=code), "unchecked")

    def test_outside_2xx_is_ok(self):
        for code in (200, 202, 204):
            self.assertEqual(self.run_check(outside=code), "ok")

    def test_http0_on_known_blocking_host_is_unchecked(self):
        out = "https://www.happycampus.com/form-doc/39367616/"
        self.assertEqual(self.run_check(ours=(302, out), outside=0, expected=out), "unchecked")
        self.assertEqual(self.run_check(ours=(302, out), outside=404, expected=out), "error")
        self.assertEqual(self.run_check(ours=(302, out), outside=500, expected=out), "error")

    def test_outside_gone_is_error(self):
        for code in (404, 410, 500, 0):
            self.assertEqual(self.run_check(outside=code), "error")

    def test_our_redirect_must_be_302_to_listed_address(self):
        self.assertEqual(self.run_check(ours=(404, "")), "error")
        self.assertEqual(self.run_check(ours=(403, "")), "error")
        self.assertEqual(self.run_check(ours=(302, "https://evil.example/")), "error")
        self.assertEqual(self.run_check(expected=None), "error")

    def test_table_lists_report_products(self):
        self.assertEqual(site_check.load_go_links()[self.URL], self.OUT)


class TestIndexNow(unittest.TestCase):
    def test_normalize_and_dedupe(self):
        urls = indexnow.dedupe([
            "https://gaonmoa.com/salary.html",
            "/salary",
            "https://gaonmoa.com/",
            "https://other.example/x",
            "",
        ])
        self.assertEqual(urls, ["https://gaonmoa.com/salary", "https://gaonmoa.com/"])


class TestRankParsing(unittest.TestCase):
    def test_parse_bing_results(self):
        html = (
            '<li class="b_algo"><h2><a href="https://gaonmoa.com/salary">t</a></h2></li>'
            '<li class="b_algo"><h2><a href="https://example.com/a">t</a></h2></li>'
        )
        urls = rank_check.parse_bing(html)
        self.assertEqual(rank_check.host_of(urls[0]), "gaonmoa.com")
        self.assertEqual(urls[0], "https://gaonmoa.com/salary")

    def test_blocked_detection(self):
        self.assertTrue(rank_check.is_blocked(429, ""))
        self.assertTrue(rank_check.is_blocked(200, "please solve the captcha"))
        self.assertFalse(rank_check.is_blocked(200, "normal results"))


if __name__ == "__main__":
    unittest.main()
