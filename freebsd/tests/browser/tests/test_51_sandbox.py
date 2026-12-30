# SPDX-License-Identifier: GPL-3.0-only
"""Exercise site isolation with a local page and two ordinary iframes.

In Chromium 158, RenderFrameDevToolsAgentHost::ShouldCreateDevToolsForHost
selects local roots. A separate iframe target under this page is evidence
of an out-of-process subframe. It does not establish every process lock,
the OS sandbox state, or the policy for workers and navigations.
"""

import json

from berytest.base import BrowserTest


# onload alone also fires for error pages. Require a message from the
# intended document in each frame before taking the DevTools snapshot.
LOAD_FRAMES = """async (same, cross) => {
  function load(url) {
    return new Promise((resolve, reject) => {
      const frame = document.createElement("iframe");
      const timer = setTimeout(() => reject(new Error("no message from " + url)), 15000);
      function receive(event) {
        if (event.source !== frame.contentWindow || event.origin !== new URL(url).origin ||
            event.data !== url) return;
        clearTimeout(timer);
        window.removeEventListener("message", receive);
        resolve(frame.contentDocument !== null);
      }
      window.addEventListener("message", receive);
      frame.src = url;
      document.body.appendChild(frame);
    });
  }
  return Promise.all([load(same), load(cross)]);
}"""


class SiteIsolation(BrowserTest):
    def test_cross_site_iframe_has_its_own_target(self):
        """Only the cross-site child of this loopback page has a separate iframe target."""
        server = self.ctx.fixtures()
        parent = server.url("blank.html")
        same = self.ctx.add_fixture(
            "isolation-child.html",
            '<!doctype html><script>parent.postMessage(location.href, '
            + json.dumps(server.url()) + ')</script>')
        cross = same.replace("127.0.0.1", "localhost")
        self.assertNotEqual(same, cross)
        page = self.browser.new_page(parent)
        try:
            readable = page.eval(f"({LOAD_FRAMES})({json.dumps(same)}, {json.dumps(cross)})")
            self.assertEqual(readable, [True, False], "unexpected iframe document access")
            root = page.send("Page.getFrameTree")["frameTree"]["frame"]
            self.assertEqual(root["url"], parent)
            self.assertTrue(root["id"])
            targets = self.browser.conn.send("Target.getTargets")["targetInfos"]
            children = [t for t in targets if t.get("type") == "iframe"
                        and t.get("parentFrameId") == root["id"]]
            self.note(f"Parent frame {root['id']}, direct iframe targets: "
                      f"{[(t.get('targetId'), t.get('url')) for t in children]}")
            self.assertEqual([t.get("url") for t in children], [cross],
                             "expected one separate target for the loaded cross-site frame")
            self.assertTrue(children[0].get("targetId"))
            self.assertNotEqual(children[0]["targetId"], page.target_id)
        finally:
            self.browser.close_page(page)
