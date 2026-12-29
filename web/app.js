"use strict";
const WORDS = { pass: "Passed", problem: "Problem", unclear: "Could not check" };
const OUTCOMES = [["agree", "I agree with the suggestion"], ["hold", "Keep it on hold"], ["ask", "Ask the vendor"]];
let packets = [], current = null;

// Text always goes in as text, never as HTML.
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") node.className = value; else node.setAttribute(key, value);
  }
  node.append(...children.filter(child => child !== null));
  return node;
}
const show = value => typeof value === "number" ? value.toLocaleString("en-US") : value;
const cell = value => value === null || value === undefined || value === ""
  ? el("span", { class: "gone" }, "not clear") : String(show(value));

function drawList() {
  document.getElementById("list").replaceChildren(...packets.map(packet => {
    const kind = packet.result.recommendation;
    const button = el("button", { type: "button", "aria-current": String(packet.id === current) },
      el("span", {}, packet.title), el("span", { class: "tag " + kind }, kind === "pay" ? "Pay" : "Hold"),
      el("small", {}, packet.review ? "Reviewed by " + packet.review.reviewer : packet.order.vendor));
    button.addEventListener("click", () => { current = packet.id; draw(); });
    return el("li", {}, button);
  }));
}

function facts(rows) {
  return el("dl", { class: "facts" }, ...rows.flatMap(([name, value]) => [el("dt", {}, name), el("dd", {}, cell(value))]));
}
function table(heads, rows) {
  return el("table", {}, el("thead", {}, el("tr", {}, ...heads.map(h => el("th", { scope: "col" }, h)))),
    el("tbody", {}, ...rows.map(row => el("tr", {}, ...row.map(value => el("td", {}, typeof value === "object" && value ? value : cell(value)))))));
}

function documents(packet) {
  const { invoice, order, delivery_note: note } = packet;
  const blank = () => el("span");
  const tax = invoice.tax === null ? el("span", { class: "gone" }, "no tax line") : invoice.tax;
  return el("div", { class: "docs" },
    el("section", {}, el("h3", {}, "Invoice"),
      facts([["Number", invoice.number], ["Date", invoice.date], ["Vendor", invoice.vendor], ["Order", invoice.order_number]]),
      table(["Item", "Quantity", "Price", "Amount"], [
        ...invoice.items.map(line => [line.item, line.quantity, line.unit_price, line.line_total]),
        ["Subtotal", blank(), blank(), invoice.subtotal], ["Tax", blank(), blank(), tax],
        ["Delivery", blank(), blank(), invoice.delivery_charge], ["Total (Rs)", blank(), blank(), invoice.total]])),
    el("div", { class: "side" },
      el("section", {}, el("h3", {}, "Purchase order"),
        facts([["Number", order.number], ["Tax", order.tax_rate_percent + " percent"], ["Delivery", order.delivery_charge]]),
        table(["Item", "Quantity", "Price"], order.items.map(line => [line.item, line.quantity, line.unit_price]))),
      el("section", {}, el("h3", {}, "Delivery note"),
        note ? facts([["Number", note.number]]) : el("p", { class: "sub" }, "There is no delivery note in this packet."),
        note ? table(["Item", "Quantity"], note.items.map(line => [line.item, line.quantity])) : null)));
}

function reviewForm(packet) {
  const error = el("p", { class: "error", role: "alert" });
  const name = el("input", { type: "text", name: "reviewer", maxlength: "80", autocomplete: "off" });
  const note = el("textarea", { name: "note", rows: "2", maxlength: "500" });
  const form = el("form", {},
    el("label", {}, "Your name", name),
    el("fieldset", {}, el("legend", {}, "What do you think?"),
      ...OUTCOMES.map(([value, words]) => el("label", {}, el("input", { type: "radio", name: "outcome", value }), words))),
    el("label", {}, "Note", note), error, el("button", { type: "submit" }, "Save review note"));
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const choice = form.querySelector("input[name=outcome]:checked");
    try {
      const answer = await fetch("/api/review", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ packet_id: packet.id, reviewer: name.value, outcome: choice ? choice.value : "", note: note.value }) });
      const data = await answer.json();
      if (!answer.ok) { error.textContent = data.error; return; }
      packets = packets.map(p => p.id === data.id ? data : p);
      draw();
    } catch { error.textContent = "The note was not saved. Is the demo still running?"; }
  });
  const saved = packet.review;
  return el("section", {}, el("h3", {}, "Your review"),
    saved ? el("p", { class: "saved" }, `${saved.reviewer}: ${saved.outcome_text}.${saved.note ? " Note: " + saved.note : ""} Nothing was paid.`) : null,
    form, el("p", { class: "hint" }, "This saves a note until you stop the demo. It does not approve or make a payment."));
}

function draw() {
  drawList();
  const packet = packets.find(p => p.id === current), { result } = packet, pay = result.recommendation === "pay";
  document.getElementById("packet").replaceChildren(
    el("section", {}, el("h2", {}, packet.title), el("p", { class: "sub" }, packet.order.vendor),
      el("div", { class: "answer " + result.recommendation },
        el("strong", {}, pay ? "Suggestion: pay, after a person reviews it" : "Suggestion: hold"),
        el("span", { class: "score" }, "Confidence ", el("b", {}, String(result.confidence)), " of 100"),
        el("p", {}, result.reason)),
      el("p", { class: "hint" }, "Confidence shows how much of the packet could be checked clearly. It is not a measured chance of being right.")),
    el("section", {}, el("h3", {}, "Checks"), el("ul", { class: "checks" }, ...result.checks.map(check =>
      el("li", {}, el("span", { class: "tag " + check.status }, WORDS[check.status]), el("b", {}, check.name), el("span", {}, check.detail)))),
      packet.reading_notes.length ? el("p", { class: "hint" }, "Notes on this packet: " + packet.reading_notes.join(" ")) : null),
    documents(packet), reviewForm(packet));
}

fetch("/api/packets").then(answer => answer.json()).then(data => { packets = data; current = data[0].id; draw(); })
  .catch(() => { document.getElementById("packet").textContent = "The packets could not be loaded. Is the demo still running?"; });
