"""HTTP API 테스트. 임시 포트로 서버를 띄웠다 내린다."""

import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import Handler  # noqa: E402
from checker.samples import SAMPLE_PASS  # noqa: E402


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=5) as res:
            return res.status, res.headers.get("Content-Type", ""), res.read()

    def post(self, payload, raw=None):
        data = raw if raw is not None else json.dumps(payload).encode()
        req = urllib.request.Request(
            self.base + "/api/check", data=data, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_index_served(self):
        status, ctype, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("알림톡 검수", body.decode("utf-8"))

    def test_meta(self):
        status, _, body = self.get("/api/meta")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(len(data["checks"]), 12)
        self.assertEqual(data["limits"]["body_chars"], 1000)

    def test_samples(self):
        status, _, body = self.get("/api/samples")
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body)["samples"]), 4)

    def test_check_pass_sample(self):
        status, data = self.post({"body": SAMPLE_PASS["body"], "buttons": SAMPLE_PASS["buttons"]})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["verdict"]["label"], "통과 가능")

    def test_check_reject_sample(self):
        body = "#{이름}님, 지금 구매하시면 사은품 증정"
        status, data = self.post({"body": body})
        self.assertEqual(status, 200)
        self.assertEqual(data["verdict"]["level"], "block")

    def test_meta_template_types(self):
        status, _, body = self.get("/api/meta")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(set(data["template_types"]), {"BA", "EX", "AD", "MI"})

    def test_check_template_type(self):
        status, data = self.post(
            {
                "body": SAMPLE_PASS["body"],
                "buttons": SAMPLE_PASS["buttons"],
                "template_type": "채널추가형",
                "extra": "",
            }
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["template"]["type"], "AD")
        self.assertEqual(data["verdict"]["level"], "warn")

    def test_check_extra_invalid(self):
        status, data = self.post({"body": "안내", "extra": 3})
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "invalid_extra")

    def test_invalid_json(self):
        status, data = self.post(None, raw=b"{not json")
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "invalid_json")

    def test_missing_body(self):
        status, data = self.post({"buttons": []})
        self.assertEqual(status, 200)
        self.assertEqual(data["stats"]["chars"], 0)

    def test_too_large(self):
        status, data = self.post(None, raw=b"x" * (70 * 1024))
        self.assertEqual(status, 413)

    def test_path_traversal(self):
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/static/../app.py")
        res = conn.getresponse()
        res.read()
        conn.close()
        self.assertEqual(res.status, 403)

    def test_unknown_path(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/nope")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
