# SPDX-License-Identifier: GPL-3.0-only
"""Use disposable loopback pages to test origin-scoped web permissions.

The browser receives synthetic decisions via DevTools. The page only
queries state. It never requests a location or opens a permission prompt.
This does not exercise the UI or extension permission store.
"""

from urllib.parse import urlsplit

from berytest.base import BrowserTest


class WebPermissions(BrowserTest):
    def test_geolocation_is_scoped_and_revocable(self):
        """A grant changes only the chosen origin and can be withdrawn."""
        first = self.ctx.fixtures().url("blank.html")
        second = first.replace("127.0.0.1", "localhost")
        self.assertNotEqual(first, second)
        pages = []
        for url in (first, second):
            page = self.browser.new_page(url)
            self.addCleanup(self.browser.close_page, page)
            parsed = urlsplit(url)
            self.assertEqual(page.eval("location.origin"), f"{parsed.scheme}://{parsed.netloc}")
            self.assertIs(page.eval("isSecureContext"), True)
            pages.append(page)

        def states():
            return [page.eval("navigator.permissions.query({name: 'geolocation'})"
                              ".then(status => status.state)") for page in pages]

        initial = states()
        for state in initial:
            self.assertIn(state, ("prompt", "denied"), "fresh profile has a location grant")
        origin = pages[0].eval("location.origin")
        try:
            for decision in ("denied", "granted", "denied", "granted"):
                self.browser.conn.send("Browser.setPermission", {
                    "permission": {"name": "geolocation"},
                    "setting": decision,
                    "origin": origin,
                })
                self.assertEqual(states(), [decision, initial[1]])
        finally:
            self.browser.conn.send("Browser.resetPermissions")
        self.assertEqual(states(), initial)
