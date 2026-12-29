"""Each rule on its own, starting from the clean packet and changing one thing."""

import copy
import unittest

from packetcheck.checks import check_packet, number
from packetcheck.store import Store


class Rules(unittest.TestCase):
    def setUp(self):
        store = Store()
        self.packet = copy.deepcopy(store.packets["P1"])
        self.invoice, self.order = self.packet["invoice"], self.packet["order"]
        self.earlier = []

    def status(self, key):
        result = check_packet(self.packet, self.earlier)
        found = next(c for c in result["checks"] if c["key"] == key)
        self.detail = found["detail"]
        if found["status"] != "pass":
            self.assertEqual(result["recommendation"], "hold")
        return found["status"]

    def old(self, **changes):
        entry = {"number": "OLD 1", "vendor": self.invoice["vendor"], "order_number": "PO 1001",
                 "total": 46700, "received": "1 Nov 2026"}
        self.earlier = [{**entry, **changes}]

    def test_number_refuses_things_that_are_not_amounts(self):
        for bad in (None, True, "", "smudged", -5, "NaN", "Infinity", [], {}):
            self.assertIsNone(number(bad), bad)
        self.assertEqual(number("1,200.50") * 2, 2401)

    def test_wrong_vendor(self):
        self.invoice["vendor"] = "Someone Else"
        self.assertEqual(self.status("match"), "problem")

    def test_wrong_order_number(self):
        self.invoice["order_number"] = "PO 9999"
        self.assertEqual(self.status("match"), "problem")

    def test_exact_duplicate_keeps_full_confidence(self):
        self.old(number="KPH 0118")
        self.assertEqual(self.status("duplicate"), "problem")
        self.assertEqual(check_packet(self.packet, self.earlier)["confidence"], 95)

    def test_same_number_from_another_vendor_is_fine(self):
        self.old(number="KPH 0118", vendor="Someone Else")
        self.assertEqual(self.status("duplicate"), "pass")

    def test_same_order_and_total_with_a_new_number_is_unclear(self):
        self.old()
        self.assertEqual(self.status("duplicate"), "unclear")

    def test_exact_duplicate_later_in_the_list_is_still_a_hold(self):
        self.old()
        self.earlier.append({**self.earlier[0], "number": "KPH 0118"})
        self.assertEqual(self.status("duplicate"), "problem")

    def test_lower_price_is_also_flagged(self):
        self.invoice["items"][0]["unit_price"] = 1400
        self.assertEqual(self.status("prices"), "problem")

    def test_item_that_was_never_ordered(self):
        self.invoice["items"].append({"item": "Stapler", "quantity": 1, "unit_price": 10, "line_total": 10})
        self.assertEqual(self.status("prices"), "problem")
        self.assertIn("not on the order", self.detail)

    def test_changed_delivery_charge(self):
        self.invoice["delivery_charge"] = 900
        self.assertEqual(self.status("prices"), "problem")

    def test_billed_more_than_ordered(self):
        self.invoice["items"][0]["quantity"] = 25
        self.packet["delivery_note"]["items"][0]["quantity"] = 25
        self.assertEqual(self.status("quantities"), "problem")
        self.assertIn("20 ordered", self.detail)

    def test_item_split_over_two_lines_is_added_together(self):
        first = self.invoice["items"][0]
        first.update(quantity=10, line_total=15000)
        self.invoice["items"].append(dict(first))
        self.assertEqual(self.status("quantities"), "pass")
        self.assertEqual(check_packet(self.packet)["recommendation"], "pay")

    def test_wrong_line_amount(self):
        self.invoice["items"][1]["line_total"] = 12500
        self.assertEqual(self.status("line_amounts"), "problem")

    def test_wrong_tax_amount(self):
        self.invoice["tax"] = 4000
        self.assertEqual(self.status("tax"), "problem")

    def test_no_tax_is_fine_when_the_order_expects_none(self):
        self.order["tax_rate_percent"], self.invoice["tax"], self.invoice["total"] = 0, None, 42500
        self.assertEqual(check_packet(self.packet)["recommendation"], "pay")

    def test_unreadable_tax_is_unclear(self):
        self.invoice["tax"] = "smudged"
        self.assertEqual(self.status("tax"), "unclear")
        self.assertEqual(self.status("total"), "unclear")

    def test_wrong_subtotal(self):
        self.invoice["subtotal"] = 41000
        self.assertEqual(self.status("total"), "problem")

    def test_paisa_do_not_cause_a_false_problem(self):
        self.order["items"] = [{"item": "Pin", "quantity": 3, "unit_price": 0.1}]
        self.packet["delivery_note"]["items"] = [{"item": "Pin", "quantity": 3}]
        self.invoice.update(items=[{"item": "Pin", "quantity": 3, "unit_price": 0.1, "line_total": 0.3}],
                            subtotal=0.3, tax=0.03, total=500.33)
        self.assertEqual(check_packet(self.packet)["recommendation"], "pay")

    def test_each_missing_detail_causes_a_hold(self):
        for field in ("number", "date", "vendor", "order_number", "subtotal", "total", "delivery_charge", "items"):
            packet = copy.deepcopy(self.packet)
            packet["invoice"][field] = None
            self.assertEqual(check_packet(packet)["recommendation"], "hold", field)

    def test_empty_packet_is_a_hold_with_no_confidence(self):
        result = check_packet({"invoice": None, "order": None, "delivery_note": None})
        self.assertEqual((result["recommendation"], result["confidence"]), ("hold", 0))
