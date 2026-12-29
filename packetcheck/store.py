"""Loads the made up packets and remembers review notes until the demo stops."""

import json
from pathlib import Path

from .checks import check_packet

DATA = Path(__file__).resolve().parent.parent / "data" / "packets.json"

# These are notes about the paperwork. None of them approves a payment.
OUTCOMES = {
    "agree": "I agree with the suggestion",
    "hold": "Keep it on hold",
    "ask": "Ask the vendor",
}


class Store:
    def __init__(self, path=DATA):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.earlier = data["earlier_invoices"]
        self.packets = {p["id"]: p for p in data["packets"]}
        self.reviews = {}

    def view(self, packet_id):
        packet = self.packets[packet_id]
        return {**packet, "result": check_packet(packet, self.earlier),
                "review": self.reviews.get(packet_id)}

    def all(self):
        return [self.view(packet_id) for packet_id in self.packets]

    def review(self, packet_id, reviewer, outcome, note=""):
        """Save what a person thought of the packet. This never pays anything."""
        if packet_id not in self.packets:
            raise KeyError(packet_id)
        if not all(isinstance(v, str) for v in (reviewer, outcome, note)):
            raise ValueError("The review has the wrong kind of value in it.")
        reviewer, note = reviewer.strip(), note.strip()
        if not reviewer:
            raise ValueError("Please write the name of the person reviewing this.")
        if outcome not in OUTCOMES:
            raise ValueError("Please choose one of the review options.")
        if len(reviewer) > 80 or len(note) > 500:
            raise ValueError("That name or note is too long.")
        if outcome == "ask" and not note:
            raise ValueError("Please write what the vendor should be asked.")
        self.reviews[packet_id] = {"reviewer": reviewer, "outcome": outcome,
                                   "outcome_text": OUTCOMES[outcome], "note": note, "paid": False}
        return self.view(packet_id)
