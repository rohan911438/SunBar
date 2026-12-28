import json
import threading
import unittest
import urllib.error
import urllib.request

from deploy import api
from sunbar import publish

TOKEN = "t" * 32


class Memory:
    def __init__(self):
        self.rows = {}

    def put(self, name, body):
        self.rows[name] = (body, "2026-12-28T00:00:00+00:00")

    def get(self, name):
        return self.rows.get(name)

    def put_state(self, name, body, only_new=False):
        if only_new and ("state", name) in self.rows:
            return False
        self.rows["state", name] = body
        return True

    def get_state(self, name):
        return self.rows.get(("state", name))


class Hosted(unittest.TestCase):
    def setUp(self):
        srv = api.server(Memory(), TOKEN, host="127.0.0.1", port=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.base = f"http://127.0.0.1:{srv.server_address[1]}"

    def code(self, request):
        try:
            with urllib.request.urlopen(request, timeout=10) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.load(e)

    def test_publish_then_read(self):
        self.assertEqual(self.code(f"{self.base}/solar")[0], 503)
        publish.send(self.base, TOKEN, "solar", {"round": 7})
        status, body = self.code(f"{self.base}/solar")
        self.assertEqual((status, body["round"]), (200, 7))
        self.assertIn("published_at", body)

    def test_only_the_publisher_can_write(self):
        for token in ("", "wrong" * 8):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                publish.send(self.base, token, "solar", {"round": 1})
            self.assertEqual(caught.exception.code, 401)
            caught.exception.close()
        self.assertEqual(self.code(f"{self.base}/solar")[0], 503)

    def test_unknown_names_and_bad_bodies_are_refused(self):
        headers = {"Authorization": f"Bearer {TOKEN}"}
        for path, data, want in (("/publish/other", b"{}", 404), ("/publish/solar", b"[1]", 400),
                                 ("/publish/solar", b"x" * (api.MAX_BYTES + 1), 413)):
            try:
                got = self.code(urllib.request.Request(self.base + path, data=data, headers=headers))[0]
            except OSError:  # the server may close before an oversized body is fully sent
                got = 413
            self.assertEqual(got, want, path)
        self.assertEqual(self.code(f"{self.base}/../etc/passwd")[0], 404)

    def test_a_short_token_is_refused_at_start(self):
        with self.assertRaises(SystemExit):
            api.server(Memory(), "short", port=0)


if __name__ == "__main__":
    unittest.main()
