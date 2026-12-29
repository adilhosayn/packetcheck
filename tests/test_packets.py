"""Every sample packet should end the way the README says it does."""

import unittest

from packetcheck.store import Store


class SamplePackets(unittest.TestCase):
    def setUp(self):
        self.packets = {p["id"]: p for p in Store().all()}

    def expect(self, packet_id, recommendation, not_passed, reason, confidence):
        result = self.packets[packet_id]["result"]
        failed = {c["key"]: c["status"] for c in result["checks"] if c["status"] != "pass"}
        self.assertEqual(result["recommendation"], recommendation)
        self.assertEqual(failed, not_passed)
        self.assertIn(reason, result["reason"])
        self.assertEqual(result["confidence"], confidence)

    def test_there_are_eight_packets(self):
        self.assertEqual(len(self.packets), 8)

    def test_clean_packet_is_pay(self):
        self.expect("P1", "pay", {}, "All 8 checks passed", 95)

    def test_price_mismatch_is_hold(self):
        self.expect("P2", "hold", {"prices": "problem"}, "Rs 95 each but the order says Rs 85", 95)

    def test_quantity_mismatch_is_hold(self):
        self.expect("P3", "hold", {"quantities": "problem"}, "12 billed but 10 delivered", 95)

    def test_missing_tax_line_is_hold(self):
        self.expect("P4", "hold", {"tax": "problem"}, "no tax line", 95)

    def test_duplicate_is_hold(self):
        self.expect("P5", "hold", {"duplicate": "problem"}, "already came in on 3 Nov 2026", 89)

    def test_wrong_total_is_hold(self):
        self.expect("P6", "hold", {"total": "problem"}, "Rs 25,000 but the invoice total says Rs 27,000", 95)

    def test_unclear_packet_is_hold(self):
        self.expect("P7", "hold", {"details": "unclear", "duplicate": "unclear", "quantities": "unclear",
                                   "line_amounts": "unclear"}, "invoice number is missing or unreadable", 48)

    def test_incomplete_packet_is_hold(self):
        self.expect("P8", "hold", {"details": "unclear", "match": "unclear", "quantities": "unclear"},
                    "no delivery note", 59)

    def test_every_packet_shows_all_checks_and_needs_a_person(self):
        for packet in self.packets.values():
            self.assertEqual(len(packet["result"]["checks"]), 8)
            self.assertTrue(all(c["detail"] for c in packet["result"]["checks"]))
            self.assertIs(packet["result"]["needs_human_review"], True)
            self.assertIsNone(packet["review"])
