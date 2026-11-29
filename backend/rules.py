import math

FUEL_CAP = 0.08
GST_RATE = 0.18
SLA_CREDIT = 0.02
SLA_HOURS = 24
TOLERANCE = 1.0
EXCEPTION_WORDS = ["road closure", "weather", "strike", "accident", "flood"]

RULE_TEXT = {
    "fuel": "Fuel surcharge is capped at 8% of line-haul value.",
    "price": "The approved PO rate applies. A change needs a signed PO amendment.",
    "quantity": "Compare invoice quantity with receiver-accepted quantity. Damaged goods need a recorded disposition.",
    "extra": "An accessorial charge needs PO approval or supporting evidence.",
    "sla": "Credit is 2% of line-haul for each started 24-hour period after the PO due time, using receiver-confirmed delivery time.",
    "exception": "A delay exception needs customer approval in writing.",
    "tax": "Use 18% GST for this exercise.",
}


def money(value):
    return f"Rs {value:,.2f}"


def make_finding(type, severity, message, amount=0.0, rule=None, evidence=""):
    return {
        "type": type,
        "severity": severity,
        "message": message,
        "amount": round(amount, 2),
        "rule": rule,
        "evidence": evidence,
    }


def check_duplicate(inv, earlier):
    if earlier is None:
        return None
    evidence = f"Vendor: {inv.vendor} | Invoice no: {inv.invoice_no} | Earlier invoice #{earlier.id} ({earlier.file_name})"
    if abs(earlier.total - inv.total) <= TOLERANCE:
        return make_finding("duplicate", "block",
                            f"Same vendor and invoice number as invoice #{earlier.id}. Paying it would pay twice.",
                            inv.total, None, evidence)
    return make_finding("same_number_different_amount", "review",
                        f"Invoice number already used by invoice #{earlier.id}, but the amount is different "
                        f"({money(earlier.total)} vs {money(inv.total)}). Could be a corrected invoice.",
                        0, None, evidence)


def check_po(inv, rec):
    if inv.po_no and inv.po_no != rec.po_no:
        return make_finding("po_mismatch", "review",
                            f"Invoice says {inv.po_no} but the shipment file says {rec.po_no}",
                            0, None, f"Invoice PO: {inv.po_no} | Shipment file PO: {rec.po_no}")


def check_math(inv, rec):
    if abs(inv.quantity * inv.unit_rate - inv.line_haul) > TOLERANCE:
        return make_finding("math_error", "review",
                            f"Quantity x rate = {money(inv.quantity * inv.unit_rate)} but line haul is {money(inv.line_haul)}")
    if abs(inv.line_haul + inv.fuel + inv.other_charge - inv.subtotal) > TOLERANCE:
        return make_finding("math_error", "review", "Line haul + fuel + other charges don't add up to the subtotal")
    if abs(inv.subtotal + inv.gst - inv.total) > TOLERANCE:
        return make_finding("math_error", "review", "Subtotal + GST doesn't add up to the invoice total")


def check_ledger(inv, rec):
    differences = []
    if inv.quantity != rec.invoice_qty:
        differences.append(f"quantity {inv.quantity} vs {rec.invoice_qty}")
    if abs(inv.line_haul - rec.line_haul) > TOLERANCE:
        differences.append(f"line haul {money(inv.line_haul)} vs {money(rec.line_haul)}")
    if abs(inv.fuel - rec.fuel) > TOLERANCE:
        differences.append(f"fuel {money(inv.fuel)} vs {money(rec.fuel)}")
    if abs(inv.other_charge - rec.other_charge) > TOLERANCE:
        differences.append(f"other charge {money(inv.other_charge)} vs {money(rec.other_charge)}")
    if abs(inv.gst - rec.gst) > TOLERANCE:
        differences.append(f"GST {money(inv.gst)} vs {money(rec.gst)}")
    if differences:
        return make_finding("pdf_vs_ledger_mismatch", "review",
                            "Invoice PDF doesn't match the shipment file: " + "; ".join(differences),
                            0, None, "PDF value vs shipment file value")


def check_fuel(inv, rec):
    cap = FUEL_CAP * inv.line_haul
    if inv.fuel > cap + TOLERANCE:
        percent = inv.fuel / inv.line_haul * 100
        return make_finding("fuel_over_cap", "dispute",
                            f"Fuel surcharge {money(inv.fuel)} is {percent:.0f}% of line haul. The cap is 8% ({money(cap)}).",
                            inv.fuel - cap, RULE_TEXT["fuel"],
                            f"Invoice fuel: {money(inv.fuel)} | Line haul: {money(inv.line_haul)} | Allowed: {money(cap)}")


def check_price(inv, rec, has_signed_amendment=False):
    if abs(inv.unit_rate - rec.po_rate) > 0.01 and not has_signed_amendment:
        extra = (inv.unit_rate - rec.po_rate) * inv.quantity
        return make_finding("price_mismatch", "dispute",
                            f"Unit rate {money(inv.unit_rate)} doesn't match PO rate {money(rec.po_rate)} "
                            f"and there is no signed PO amendment.",
                            extra, RULE_TEXT["price"],
                            f"Invoice rate: {money(inv.unit_rate)} | PO rate: {money(rec.po_rate)} | Quantity: {inv.quantity}")


def check_quantity(inv, rec, damage_disposition=None):
    if rec.received_qty is None:
        return make_finding("no_proof_of_delivery", "review",
                            "No receiver-accepted quantity (no proof of delivery), so the quantity can't be verified.",
                            0, RULE_TEXT["quantity"], "Received quantity: not recorded")
    short = inv.quantity - rec.received_qty
    if short <= 0:
        return None
    evidence = f"Invoiced: {inv.quantity} | Accepted: {rec.received_qty} | Damaged: {rec.damaged_qty or 0}"
    if rec.damaged_qty and damage_disposition is None:
        return make_finding("damaged_no_disposition", "review",
                            f"Invoiced {inv.quantity} units but only {rec.received_qty} were accepted. "
                            f"{rec.damaged_qty} were damaged and no disposition is recorded.",
                            short * inv.unit_rate, RULE_TEXT["quantity"], evidence)
    return make_finding("quantity_mismatch", "dispute",
                        f"Invoiced {inv.quantity} units but only {rec.received_qty} were accepted.",
                        short * inv.unit_rate, RULE_TEXT["quantity"], evidence)


def check_extra_charge(inv, rec, charge_approved=False):
    if inv.other_charge > 0 and not charge_approved:
        return make_finding("unapproved_extra_charge", "dispute",
                            f"Extra charge {money(inv.other_charge)} is not on the PO and has no supporting evidence.",
                            inv.other_charge, RULE_TEXT["extra"],
                            f"Other charge: {money(inv.other_charge)} | Vendor note: {inv.note or '-'}")


def check_sla(inv, rec, has_written_approval=False):
    if rec.receiver_time is None:
        return make_finding("no_delivery_time", "review",
                            "No receiver-confirmed delivery time, so the SLA can't be checked.",
                            0, RULE_TEXT["sla"], "Receiver delivery time: not recorded")
    hours_late = (rec.receiver_time - rec.po_due_time).total_seconds() / 3600
    if hours_late <= 0:
        return None

    periods = math.ceil(hours_late / SLA_HOURS)
    credit = SLA_CREDIT * inv.line_haul * periods
    note = (inv.note or "").lower() + " " + (rec.note or "").lower()
    exception_claimed = any(word in note for word in EXCEPTION_WORDS)
    if exception_claimed and has_written_approval:
        return None

    message = (f"Delivered {hours_late:.1f} hours late ({periods} started 24-hour period(s)). "
               f"SLA credit = 2% x {money(inv.line_haul)} x {periods} = {money(credit)}.")
    rule = RULE_TEXT["sla"]
    if exception_claimed:
        message += " The vendor claims a delay exception but there is no written customer approval."
        rule += " " + RULE_TEXT["exception"]
    evidence = (f"PO due: {rec.po_due_time:%d-%b-%Y %H:%M} | Receiver delivery: {rec.receiver_time:%d-%b-%Y %H:%M}")
    if rec.carrier_time:
        evidence += f" | Carrier delivery: {rec.carrier_time:%d-%b-%Y %H:%M} (not used)"
    return make_finding("late_delivery", "credit", message, credit, rule, evidence)


def check_tax(inv, rec):
    subtotal = inv.line_haul + inv.fuel + inv.other_charge
    expected = round(GST_RATE * subtotal, 2)
    if abs(inv.gst - expected) > TOLERANCE:
        return make_finding("gst_mismatch", "review",
                            f"GST on invoice is {money(inv.gst)} but 18% of {money(subtotal)} is {money(expected)}. "
                            f"Ask the vendor for a corrected tax invoice.",
                            inv.gst - expected, RULE_TEXT["tax"],
                            f"Invoice GST: {money(inv.gst)} | Expected: {money(expected)}")


def run_checks(inv, rec, earlier):
    findings = []
    duplicate = check_duplicate(inv, earlier)
    if duplicate:
        if duplicate["severity"] == "block":
            return [duplicate]
        findings.append(duplicate)

    if rec is None:
        findings.append(make_finding("no_po_record", "review", "No PO or shipment record found for this invoice."))
        return findings

    checks = [check_po, check_math, check_ledger, check_fuel, check_price,
              check_quantity, check_extra_charge, check_sla, check_tax]
    for check in checks:
        result = check(inv, rec)
        if result:
            findings.append(result)
    return findings


def decide(findings):
    severities = [f["severity"] for f in findings]
    if "block" in severities:
        return "duplicate"
    if "review" in severities:
        return "needs_review"
    if "dispute" in severities:
        return "dispute_recommended"
    if "credit" in severities:
        return "approve_with_deduction"
    return "ready_to_approve"


def amount_at_risk(findings):
    return round(sum(abs(f["amount"]) for f in findings), 2)


def payable_amount(inv, findings):
    if any(f["severity"] == "block" for f in findings):
        return 0.0
    deductions = sum(f["amount"] for f in findings if f["severity"] in ("dispute", "credit"))
    return round(inv.total - deductions, 2)
