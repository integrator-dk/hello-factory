import json
import re
import shutil
import subprocess
import threading
import unittest
import urllib.error
import urllib.request
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer
from pathlib import Path

import app


class FooterLinks(HTMLParser):
    """Collects (href, text) for every anchor inside a <footer>."""

    def __init__(self):
        super().__init__()
        self.links, self._footer, self._href, self._text = [], 0, None, []

    def handle_starttag(self, tag, attrs):
        if tag == "footer":
            self._footer += 1
        elif tag == "a" and self._footer:
            self._href, self._text = dict(attrs).get("href"), []

    def handle_endtag(self, tag):
        if tag == "footer":
            self._footer -= 1
        elif tag == "a" and self._href is not None:
            self.links.append((self._href, "".join(self._text).strip()))
            self._href = None

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)


class ElementAfterHeading(HTMLParser):
    """Records the first element that follows the page's <h1>, with its class and text."""

    def __init__(self):
        super().__init__()
        self.tag, self.cls, self._state, self._text = None, None, "before", []

    def handle_starttag(self, tag, attrs):
        if self._state == "before" and tag == "h1":
            self._state = "in_h1"
        elif self._state == "after_h1":
            self.tag, self.cls, self._state = tag, dict(attrs).get("class"), "in_next"

    def handle_endtag(self, tag):
        if self._state == "in_h1" and tag == "h1":
            self._state = "after_h1"
        elif self._state == "in_next" and tag == self.tag:
            self._state = "done"

    def handle_data(self, data):
        if self._state == "in_next":
            self._text.append(data)

    @property
    def text(self):
        return "".join(self._text).strip()


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_healthz(self):
        with urllib.request.urlopen(f"{self.base}/healthz") as r:
            self.assertEqual(r.status, 200)
            self.assertEqual(json.loads(r.read())["status"], "ok")

    def test_page_greets_logged_in_user(self):
        req = urllib.request.Request(self.base + "/", headers={"X-Auth-Request-Email": "allan.frost@integrator.dk"})
        with urllib.request.urlopen(req) as r:
            self.assertIn("Hej, Allan", r.read().decode())

    def test_page_shows_tagline_directly_under_heading(self):
        with urllib.request.urlopen(self.base + "/") as r:
            body = r.read().decode()
        self.assertIn("Built and run by Integrator Software Factory", body)
        parser = ElementAfterHeading()
        parser.feed(body)
        self.assertEqual((parser.tag, parser.cls, parser.text),
                         ("p", "tagline", "Built and run by Integrator Software Factory"))

    def test_healthz_does_not_disclose_the_version(self):
        with urllib.request.urlopen(f"{self.base}/healthz") as r:
            self.assertEqual(r.headers["Content-Type"], "application/json")
            self.assertEqual(json.loads(r.read()), {"status": "ok"})

    def test_page_does_not_show_the_version(self):
        with urllib.request.urlopen(self.base + "/") as r:
            self.assertNotIn("Version", r.read().decode())

    def test_page_works_under_a_strict_csp(self):
        """No inline script or style and no external origin: script-src/style-src 'self' must hold."""
        with urllib.request.urlopen(self.base + "/") as r:
            body = r.read().decode()
        for needle in ("<script", "<style", "style=", "onclick=", "http://", "https://"):
            self.assertNotIn(needle, body)

    def test_static_serves_css_and_fonts_only(self):
        with urllib.request.urlopen(self.base + "/static/style.css") as r:
            self.assertEqual(r.headers["Content-Type"], "text/css; charset=utf-8")
        with urllib.request.urlopen(self.base + "/static/fonts/barlow-latin-600-normal.woff2") as r:
            self.assertEqual(r.headers["Content-Type"], "font/woff2")
        for path in ("/static/../app.py", "/static/%2e%2e/app.py", "/static/missing.css", "/static/fonts"):
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(self.base + path)
            self.assertEqual(cm.exception.code, 404)

    def test_page_footer_links_to_health_check(self):
        with urllib.request.urlopen(self.base + "/") as r:
            parser = FooterLinks()
            parser.feed(r.read().decode())
        self.assertIn(("/healthz", "Health"), parser.links)


class DockerfileSecurityFixTest(unittest.TestCase):
    """The Dockerfile must keep upgrading, and checking, the packages with known security fixes.

    The check itself runs in the image build (CI's "Build image and smoke test"). This test makes sure the check
    can't be dropped or weakened without CI failing, for example when a base image bump is rebased onto it.
    """

    # Package -> lowest version with the fix. ISF-143 OpenSSL, ISF-523 glibc.
    REQUIRED = {
        "libssl3t64": "3.5.10-1~deb13u1",
        "openssl": "3.5.10-1~deb13u1",
        "openssl-provider-legacy": "3.5.10-1~deb13u1",
        "libc6": "2.41-12+deb13u6",
        "libc-bin": "2.41-12+deb13u6",
    }

    @classmethod
    def setUpClass(cls):
        # Join continuation lines so each instruction is one line.
        text = (Path(__file__).parent / "Dockerfile").read_text()
        cls.instructions = re.sub(r"\\\n", " ", text).splitlines()

    def _run_with(self, needle):
        matches = [i for i in self.instructions if i.startswith("RUN ") and needle in i]
        self.assertEqual(len(matches), 1, f"expected one RUN with {needle!r}")
        return matches[0]

    def test_packages_with_fixes_are_upgraded_explicitly(self):
        run = self._run_with("--only-upgrade")
        self.assertIn("apt-get update", run)
        upgraded = run.split("--only-upgrade", 1)[1].split()
        for package in self.REQUIRED:
            self.assertIn(package, upgraded)

    def test_build_fails_when_a_package_is_older_than_its_fix(self):
        run = self._run_with("for req in")
        self.assertIn('dpkg --compare-versions "$v" ge "$min"', run)
        self.assertRegex(run, r"older than \$min\" >&2; exit 1; \}")
        self.assertRegex(run, r"is not installed; expected >= \$min\" >&2; exit 1 ;;")
        self.assertTrue(run.rstrip().endswith("done"), "the version check loop must be complete")

    @unittest.skipUnless(shutil.which("dpkg"), "dpkg compares Debian versions")
    def test_guard_requires_at_least_the_fixed_versions(self):
        run = self._run_with("for req in")
        listed = run.split("for req in", 1)[1].split("; do", 1)[0].split()
        guard = dict(entry.split("=", 1) for entry in listed)
        for package, fixed in self.REQUIRED.items():
            self.assertIn(package, guard)
            ok = subprocess.run(["dpkg", "--compare-versions", guard[package], "ge", fixed], check=False)
            self.assertEqual(ok.returncode, 0, f"{package}: guard minimum {guard[package]} is below the fix {fixed}")


if __name__ == "__main__":
    unittest.main()
