"""Offline unit tests for tools/cloud_browser_check.py. No network/browser."""
import importlib.util
import pathlib
import struct
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cloud = load("cloud_browser_check")


class TestUrlGuard(unittest.TestCase):
    def test_public_https_allowed(self):
        self.assertEqual(
            cloud.assert_allowed_url("https://gaonmoa.com/loan"),
            "https://gaonmoa.com/loan")

    def test_http_rejected(self):
        with self.assertRaises(ValueError):
            cloud.assert_allowed_url("http://gaonmoa.com/loan")

    def test_login_paths_rejected(self):
        for url in ("https://gaonmoa.com/login",
                    "https://example.com/signin",
                    "https://example.com/member/join"):
            with self.assertRaises(ValueError, msg=url):
                cloud.assert_allowed_url(url)

    def test_own_slugs_containing_login_words_allowed(self):
        for path in ("/password_entropy", "/forms/payroll-register",
                     "/hwp/qa-password-protect", "/excel/qa-text-split-join"):
            cloud.assert_allowed_url("https://gaonmoa.com" + path)
        with self.assertRaises(ValueError):
            cloud.assert_allowed_url("https://gaonmoa.com/member/join")

    def test_account_hosts_rejected(self):
        with self.assertRaises(ValueError):
            cloud.assert_allowed_url("https://accounts.google.com/")

    def test_render_host_allowlist(self):
        with self.assertRaises(ValueError):
            cloud.assert_allowed_url("https://example.com/",
                                     allowed_hosts=("gaonmoa.com",))


class TestHelpers(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(cloud.slugify("/"), "home")
        self.assertEqual(cloud.slugify("/loan"), "loan")
        self.assertEqual(cloud.slugify("/guides/loan.html"), "guides-loan-html")

    def test_png_dimensions(self):
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8 + struct.pack(">II", 1280, 800)
        self.assertEqual(cloud.png_dimensions(png), (1280, 800))
        self.assertEqual(cloud.png_dimensions(b"not a png"), (0, 0))

    def test_text_hash_normalizes_whitespace(self):
        self.assertEqual(cloud.text_hash("a  b\nc"), cloud.text_hash("a b c"))
        self.assertNotEqual(cloud.text_hash("a b"), cloud.text_hash("a c"))

    def test_blocked_detection(self):
        self.assertTrue(cloud.is_blocked_text("Please solve the CAPTCHA"))
        self.assertFalse(cloud.is_blocked_text("normal search results"))


class TestFeedParsing(unittest.TestCase):
    def test_rss_items(self):
        body = b"""<rss><channel>
        <item><title>T1</title><link>https://example.com/1</link></item>
        <item><title>T2</title><link>https://example.com/2</link></item>
        </channel></rss>"""
        items = cloud.parse_feed_items(body, "https://example.com/feed")
        self.assertEqual([i["link"] for i in items],
                         ["https://example.com/1", "https://example.com/2"])

    def test_sitemap_urls(self):
        body = b"""<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <url><loc>https://gaonmoa.com/loan</loc></url></urlset>"""
        items = cloud.parse_feed_items(body, "https://gaonmoa.com/sitemap.xml")
        self.assertEqual(items[0]["link"], "https://gaonmoa.com/loan")

    def test_serp_parse_dedupes_and_position(self):
        raw = [{"url": "https://example.com/a", "title": "A"},
               {"url": "https://example.com/a", "title": "A dup"},
               {"url": "https://gaonmoa.com/loan", "title": "L"}]
        results = cloud.parse_serp_results(raw)
        self.assertEqual(len(results), 2)
        self.assertEqual(cloud.serp_position(results), 2)


if __name__ == "__main__":
    unittest.main()
