# PacketCheck

When a supplier sends a bill, somebody has to put three papers side by side: what was ordered, what arrived, and what the invoice asks for. It is slow work, and it is easy to miss a carton billed at 95 that was agreed at 85.

This is a small demo of how a computer could do the first look. It takes an invoice packet, runs eight simple checks, and suggests pay or hold with the reason. Then a person reviews it. The demo cannot pay anyone.

Everything in it is fake. The vendors, items, prices, invoice numbers and the 10 percent tax rate are all made up. There are no bank details at all.

![A packet on hold, with the reason, the checks and the papers](docs/screenshot.png)

## Try it

You need Python 3.10 or newer. There is nothing else to install.

Open a terminal in this folder and run:

```
python run.py
```

Then open http://127.0.0.1:8000 in your browser. On Mac or Linux the command may be `python3 run.py`. If that port is busy, choose another one, for example `python run.py 8001`.

If you only want the results as text, run `python show_results.py`.

## The eight sample packets

1. **Office paper and ink.** A clean packet. Everything agrees, so the suggestion is pay.
2. **Packing boxes.** The price is higher than the order.
3. **Meeting room chairs.** Twelve are billed but only ten arrived.
4. **Cleaning supplies.** The tax line is missing.
5. **Mailing bags.** This invoice already came in before, written a little differently.
6. **Flyers and banners.** The total does not add up.
7. **Lights and extension leads.** The invoice number and one quantity cannot be read.
8. **Tea for the staff kitchen.** There is no delivery note, no invoice date and no order number.

Packets 2 to 8 all get a hold.

## What it checks

1. The main details and documents are there.
2. The vendor and order number match the order.
3. The invoice is not a repeat of an earlier one.
4. The prices and delivery charge match the order.
5. The billed, ordered and delivered quantities match.
6. Quantity times price is right on every line.
7. The tax line is there and the amount is right.
8. Everything adds up to the total.

Each check ends as passed, problem, or could not check. The suggestion is pay only when all eight pass. Anything else is a hold.

## What the confidence score means

It shows how much of the packet could be checked clearly. A clear price mismatch still gets a high score, because the demo is sure about the hold. A smudged invoice gets a low score. The score stops at 95, because simple rules can miss things.

It is not a measured chance of being right. Please do not read 95 as 95 percent accurate.

## The person decides

Under each packet you can write your name, agree with the suggestion, keep it on hold, or say the vendor should be asked. That only saves a note, and the note is gone when you stop the demo. It does not approve a payment, and it does not message anyone.

## What it does not do

* It does not make or approve payments, and it is not connected to a bank or any payment system.
* It does not read PDFs, scans or photos. There is no OCR. The packets are already typed into a data file, and the unclear parts were marked by hand.
* It has no AI model. The checks are simple rules that you can read in one file.
* It has only seen these eight packets and the small cases in the tests. The packets and the rules were written together, so getting all eight right does not show how it would do on real invoices.
* It finds a repeat only if the earlier invoice is in its short sample list. A new number with a changed total would get past it.
* It cannot tell if a vendor is genuine or if an invoice is a fraud.
* It expects one tax rate, one currency and one full delivery. Part deliveries, discounts, credit notes and small rounding differences would confuse it or cause a hold.
* It has no login and runs only on your own computer. It is a showcase, not something to run accounts on.

## Run the tests

```
python run_tests.py
```

They cover all eight packets, each check on its own, the review notes, the local page, and the rule that nothing gets paid.

## Where things are

* `packetcheck` holds the checks, the review notes and the local server.
* `data` holds the fake packets.
* `web` holds the page you see in the browser.
* `tests` holds the tests.
* `run.py` starts the demo.
