"""The rules. Each check looks at one packet and returns a status with a reason.

A check can end in three ways:
  pass     the details are there and they agree
  problem  the details are there and they do not agree
  unclear  a detail is missing or unreadable, so the check could not finish

Nothing in this project can make or approve a payment.
"""

from decimal import Decimal, ROUND_HALF_UP

PASS, PROBLEM, UNCLEAR = "pass", "problem", "unclear"

# Simple rules can miss things, so the score never reaches 100.
HIGHEST_SCORE = 95


def number(value):
    """Return a Decimal, or None when the value is missing, negative or unreadable."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        parsed = Decimal(str(value).replace(",", "").strip())
    except ArithmeticError:
        return None
    return parsed if parsed.is_finite() and parsed >= 0 else None


def text(value):
    return value.strip() if isinstance(value, str) else ""


def same_text(a, b):
    return " ".join(text(a).lower().split()) == " ".join(text(b).lower().split())


def plain_code(value):
    """Keep letters and digits only, so TMC/0231 and TMC 0231 count as the same."""
    return "".join(c for c in text(value).lower() if c.isalnum())


def show(value):
    value = Decimal(value)
    return f"{value:,.0f}" if value == value.to_integral_value() else f"{value:,.2f}"


def money(value):
    return f"Rs {show(value)}"


def lines_of(document):
    return (document or {}).get("items") or []


def item_key(line):
    return " ".join(text(line.get("item")).lower().split())


def by_item(document):
    return {item_key(line): line for line in lines_of(document)}


def add_up(document, field):
    """Total one field per item. An unreadable value makes that item's total None."""
    totals = {}
    for line in lines_of(document):
        key, value = item_key(line), number(line.get(field))
        before = totals.get(key, Decimal(0))
        totals[key] = None if value is None or before is None else before + value
    return totals


def result(problems, unclear, passed, partial=False):
    if problems:
        return PROBLEM, " ".join(problems + unclear), 0.5 if unclear or partial else 1
    if unclear:
        return UNCLEAR, " ".join(unclear), 0
    return PASS, passed, 1


def check_details(packet, earlier):
    invoice, unclear = packet.get("invoice") or {}, []
    for field, label in (("number", "invoice number"), ("date", "invoice date"),
                         ("vendor", "vendor name"), ("order_number", "order number")):
        if not text(invoice.get(field)):
            unclear.append(f"The {label} is missing or unreadable.")
    if not lines_of(invoice):
        unclear.append("The invoice has no items.")
    if not lines_of(packet.get("order")):
        unclear.append("There is no purchase order to compare with.")
    if not lines_of(packet.get("delivery_note")):
        unclear.append("There is no delivery note, so nothing shows the goods arrived.")
    return result([], unclear, "All the main details and documents are there.")


def check_match(packet, earlier):
    invoice, order = packet.get("invoice") or {}, packet.get("order") or {}
    problems, unclear = [], []
    for field, order_field, label in (("vendor", "vendor", "vendor"),
                                      ("order_number", "number", "order number")):
        a, b = text(invoice.get(field)), text(order.get(order_field))
        if not a or not b:
            unclear.append(f"The {label} could not be compared.")
        elif not same_text(a, b):
            problems.append(f"The invoice {label} is {a} but the order says {b}.")
    return result(problems, unclear, "The vendor and order number match the order.")


def check_duplicate(packet, earlier):
    invoice = packet.get("invoice") or {}
    code, total = plain_code(invoice.get("number")), number(invoice.get("total"))
    same_vendor = [old for old in earlier if same_text(old.get("vendor"), invoice.get("vendor"))]
    for old in same_vendor:
        if code and code == plain_code(old.get("number")):
            exact = same_text(old.get("number"), invoice.get("number"))
            extra = "" if exact else f" It was written as {old['number']} that time."
            return result([f"Invoice {invoice['number']} from this vendor already came in on "
                           f"{old.get('received')}.{extra}"], [], "", partial=not exact)
    for old in same_vendor:
        if (total is not None and total == number(old.get("total"))
                and text(old.get("order_number"))
                and same_text(old["order_number"], invoice.get("order_number"))):
            return result([], [f"Invoice {old['number']} has the same vendor, order and total. "
                               "This may be the same bill with a new number."], "")
    if not code or not text(invoice.get("vendor")):
        return result([], ["Without a clear invoice number and vendor, a repeat cannot be ruled out."], "")
    return result([], [], "This invoice number is not in the list of earlier invoices.")


def check_prices(packet, earlier):
    order, problems, unclear = by_item(packet.get("order")), [], []
    if not order or not lines_of(packet.get("invoice")):
        return result([], ["Prices could not be compared with an order."], "")
    for line in lines_of(packet["invoice"]):
        name, key = text(line.get("item")) or "An unnamed item", item_key(line)
        if key not in order:
            problems.append(f"{name} is on the invoice but not on the order.")
            continue
        billed, agreed = number(line.get("unit_price")), number(order[key].get("unit_price"))
        if billed is None or agreed is None:
            unclear.append(f"The price of {name} is unreadable.")
        elif billed != agreed:
            problems.append(f"{name} is billed at {money(billed)} each but the order says {money(agreed)}.")
    billed = number(packet["invoice"].get("delivery_charge"))
    agreed = number(packet["order"].get("delivery_charge"))
    if billed is None or agreed is None:
        unclear.append("The delivery charge could not be compared.")
    elif billed != agreed:
        problems.append(f"The delivery charge is {money(billed)} but the order says {money(agreed)}.")
    return result(problems, unclear, "Every price matches the order.")


def check_quantities(packet, earlier):
    billed = add_up(packet.get("invoice"), "quantity")
    ordered = add_up(packet.get("order"), "quantity")
    arrived = add_up(packet.get("delivery_note"), "quantity")
    if not billed or not ordered:
        return result([], ["Quantities could not be compared."], "")
    names = {item_key(line): text(line.get("item")) for line in lines_of(packet["invoice"])}
    problems, unclear = [], []
    if not arrived:
        unclear.append("No delivery note, so the quantity that arrived is unknown.")
    for key, count in billed.items():
        name = names[key] or "An unnamed item"
        if count is None:
            unclear.append(f"The billed quantity of {name} is unreadable.")
            continue
        for source, verb in ((ordered, "ordered"), (arrived, "delivered")):
            if not source:
                continue
            other = source.get(key, Decimal(0))
            if other is None:
                unclear.append(f"The {verb} quantity of {name} is unreadable.")
            elif other != count:
                problems.append(f"{name}: {show(count)} billed but {show(other)} {verb}.")
    return result(problems, unclear, "Billed, ordered and delivered quantities all match.")


def check_line_amounts(packet, earlier):
    problems, unclear = [], []
    for line in lines_of(packet.get("invoice")):
        name = text(line.get("item")) or "An unnamed item"
        count, price, amount = (number(line.get(f)) for f in ("quantity", "unit_price", "line_total"))
        if None in (count, price, amount):
            unclear.append(f"The amount for {name} could not be worked out.")
        elif count * price != amount:
            problems.append(f"{name} should come to {money(count * price)} but the invoice says {money(amount)}.")
    if not lines_of(packet.get("invoice")):
        unclear.append("There are no item lines to work out.")
    return result(problems, unclear, "Quantity times price is right on every line.")


def check_tax(packet, earlier):
    invoice, order = packet.get("invoice") or {}, packet.get("order") or {}
    rate, tax, subtotal = (number(v) for v in (order.get("tax_rate_percent"), invoice.get("tax"),
                                               invoice.get("subtotal")))
    if rate is None:
        return result([], ["The order does not give a tax rate."], "")
    if invoice.get("tax") is None and rate > 0:
        return result([f"There is no tax line, but the order expects {show(rate)} percent tax."], [], "")
    if invoice.get("tax") is None:
        return result([], [], "The order expects no tax and none is charged.")
    if tax is None or subtotal is None:
        return result([], ["The tax or the subtotal is unreadable."], "")
    expected = (subtotal * rate / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
    if tax != expected:
        return result([f"The tax is {money(tax)} but {show(rate)} percent of the subtotal is {money(expected)}."], [], "")
    return result([], [], f"The tax line is there and is {show(rate)} percent of the subtotal.")


def check_total(packet, earlier):
    invoice = packet.get("invoice") or {}
    amounts = [number(line.get("line_total")) for line in lines_of(invoice)]
    subtotal, total, charge = (number(invoice.get(f)) for f in ("subtotal", "total", "delivery_charge"))
    # A missing tax line is reported by the tax check. Here it simply adds nothing.
    tax = Decimal(0) if invoice.get("tax") is None else number(invoice.get("tax"))
    if not amounts or None in amounts or None in (subtotal, total, charge, tax):
        return result([], ["Some amounts are missing or unreadable, so the total could not be added up."], "")
    problems = []
    if sum(amounts) != subtotal:
        problems.append(f"The lines add up to {money(sum(amounts))} but the subtotal says {money(subtotal)}.")
    expected = subtotal + tax + charge
    if expected != total:
        problems.append(f"The parts add up to {money(expected)} but the invoice total says {money(total)}.")
    return result(problems, [], "The amounts on the invoice add up to its total.")


CHECKS = [
    ("details", "Details are complete", check_details),
    ("match", "Vendor and order match", check_match),
    ("duplicate", "Not a duplicate invoice", check_duplicate),
    ("prices", "Prices match the order", check_prices),
    ("quantities", "Quantities match", check_quantities),
    ("line_amounts", "Line amounts are right", check_line_amounts),
    ("tax", "Tax line is right", check_tax),
    ("total", "Total adds up", check_total),
]


def check_packet(packet, earlier=()):
    """Run every check. Only a packet that passes all of them is suggested for payment."""
    checks, clear = [], Decimal(0)
    for key, name, rule in CHECKS:
        status, detail, clarity = rule(packet, earlier)
        checks.append({"key": key, "name": name, "status": status, "detail": detail})
        clear += Decimal(str(clarity))
    problems = [c["detail"] for c in checks if c["status"] == PROBLEM]
    unclear = [c["detail"] for c in checks if c["status"] == UNCLEAR]
    if problems or unclear:
        recommendation, reason = "hold", (problems or unclear)[0]
        others = len(problems) + len(unclear) - 1
        if others:
            reason += f" {others} other {'check needs' if others == 1 else 'checks need'} a look too."
    else:
        recommendation, reason = "pay", f"All {len(checks)} checks passed."
    score = (HIGHEST_SCORE * clear / len(checks)).quantize(Decimal(1), ROUND_HALF_UP)
    return {"recommendation": recommendation, "reason": reason, "confidence": int(score),
            "checks": checks, "needs_human_review": True}
