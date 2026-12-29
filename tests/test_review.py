"""Review notes, the local server, and the promises made in the README."""

import ast
import json
import re
import threading
import unicodedata
import unittest
from http.client import HTTPConnection
from pathlib import Path

from packetcheck.server import make_server
from packetcheck.store import Store

ROOT = Path(__file__).resolve().parent.parent


class ReviewNotes(unittest.TestCase):
    def test_note_is_saved_and_nothing_is_paid(self):
        view = Store().review("P1", " Sample Person ", "agree")
        self.assertEqual(view["review"]["reviewer"], "Sample Person")
        self.assertIs(view["review"]["paid"], False)

    def test_review_does_not_change_the_suggestion(self):
        store = Store()
        before = store.view("P2")["result"]
        self.assertEqual(store.review("P2", "Sample Person", "agree")["result"], before)

    def test_bad_reviews_are_refused(self):
        store = Store()
        for args in (("", "agree"), ("A", "pay"), ("A", ""), ("A", "ask", " "), ("A", "hold", "x" * 501), (5, "hold")):
            with self.assertRaises(ValueError):
                store.review("P1", *args)
        self.assertEqual(store.reviews, {})


class LocalServer(unittest.TestCase):
    def setUp(self):
        self.server = make_server(0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, method, path, body=None, **headers):
        link = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(link.close)
        link.request(method, path, body, headers)
        answer = link.getresponse()
        return answer.status, answer.read()

    def post(self, data, kind="application/json"):
        return self.ask("POST", "/api/review", data if isinstance(data, str) else json.dumps(data), **{"Content-Type": kind})

    def test_only_listens_on_this_computer(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.assertEqual(self.ask("GET", "/api/packets", Host="example.com")[0], 403)

    def test_page_and_packets_load(self):
        for path in ("/", "/app.js", "/style.css"):
            self.assertEqual(self.ask("GET", path)[0], 200)
        self.assertEqual(len(json.loads(self.ask("GET", "/api/packets")[1])), 8)

    def test_other_files_and_payment_paths_do_not_exist(self):
        for path in ("/run.py", "/../run.py", "/data/packets.json", "/api/pay"):
            self.assertEqual(self.ask("GET", path)[0], 404)
        self.assertEqual(self.ask("POST", "/api/pay", "{}")[0], 404)

    def test_review_through_the_server(self):
        good = {"packet_id": "P8", "reviewer": "Sample Person", "outcome": "ask", "note": "Please send the delivery note."}
        status, body = self.post(good)
        self.assertEqual((status, json.loads(body)["review"]["paid"]), (200, False))
        self.assertEqual(json.loads(self.ask("GET", "/api/packets")[1])[7]["review"]["outcome"], "ask")

    def test_bad_requests_get_a_clear_answer(self):
        self.assertEqual(self.post("not json")[0], 400)
        self.assertEqual(self.post([])[0], 400)
        self.assertEqual(self.post({"packet_id": "P99", "reviewer": "A", "outcome": "hold"})[0], 400)
        self.assertEqual(self.post("{}", "text/plain")[0], 415)


class Promises(unittest.TestCase):
    def test_readme_has_no_dashes_and_no_footer(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        dashes = [c for c in readme if unicodedata.category(c) == "Pd" or c == "\u2212"]
        self.assertEqual(dashes, [])
        self.assertIsNone(re.search(r"generated (by|with)", readme, re.I))

    def test_code_uses_nothing_that_reaches_the_internet(self):
        allowed = {"decimal", "json", "pathlib", "http.server", "sys", "checks", "store", "packetcheck.server", "packetcheck.store"}
        for path in [*(ROOT / "packetcheck").glob("*.py"), ROOT / "run.py", ROOT / "show_results.py"]:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                        [node.module] if isinstance(node, ast.ImportFrom) else []
                self.assertLessEqual(set(names), allowed, path.name)
        for path in (ROOT / "web").iterdir():
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"https?://", path.name)

    def test_data_says_it_is_invented_and_has_no_bank_details(self):
        raw = (ROOT / "data" / "packets.json").read_text(encoding="utf-8").lower()
        self.assertIn("invented for a demo", raw)
        self.assertNotRegex(raw, r"iban|bank|account|swift")
