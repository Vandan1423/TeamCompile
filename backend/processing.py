from pathlib import Path

import rules
from models import AuditLog, Finding, Invoice, Shipment
from parser import parse_invoice, read_pdf_text, read_shipments

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INVOICE_DIR = DATA_DIR / "invoices"
UPLOAD_DIR = DATA_DIR / "uploads"
SHIPMENT_FILE = DATA_DIR / "reference" / "Vendor_PO_Shipment_Data.xlsx"
RULES_FILE = DATA_DIR / "reference" / "Shared_Contract_Rules.pdf"

contract_rules_text = ""


def get_contract_rules():
    global contract_rules_text
    if not contract_rules_text:
        contract_rules_text = read_pdf_text(RULES_FILE).strip()
    return contract_rules_text


def add_log(db, invoice_id, user, action, details=""):
    db.add(AuditLog(invoice_id=invoice_id, user=user, action=action, details=details))


def load_shipments(db):
    rows = read_shipments(SHIPMENT_FILE)
    for row in rows:
        db.merge(Shipment(**row))
    db.commit()
    return len(rows)


def check_invoice(db, invoice, user="system"):
    db.query(Finding).filter(Finding.invoice_id == invoice.id).delete()

    shipment = db.query(Shipment).filter(Shipment.invoice_no == invoice.invoice_no).first()
    earlier = (db.query(Invoice)
               .filter(Invoice.vendor == invoice.vendor,
                       Invoice.invoice_no == invoice.invoice_no,
                       Invoice.id < invoice.id)
               .order_by(Invoice.id)
               .first())

    findings = rules.run_checks(invoice, shipment, earlier)
    for f in findings:
        db.add(Finding(invoice_id=invoice.id, **f))

    invoice.status = rules.decide(findings)
    invoice.amount_at_risk = rules.amount_at_risk(findings)
    invoice.payable_amount = rules.payable_amount(invoice, findings)
    invoice.duplicate_of = earlier.id if invoice.status == "duplicate" else None

    found = ", ".join(f["type"] for f in findings) or "no issues"
    add_log(db, invoice.id, user, "checked", f"Status: {invoice.status}. Findings: {found}")
    db.commit()
    return invoice


def process_invoice(db, path, file_name, user="system"):
    data = parse_invoice(path)
    invoice = Invoice(file_name=file_name, **data)
    db.add(invoice)
    db.flush()
    add_log(db, invoice.id, user, "received",
            f"Read {file_name}: {invoice.vendor} {invoice.invoice_no}, total Rs {invoice.total:,.2f}")
    return check_invoice(db, invoice, user)


def load_sample_invoices(db):
    added = 0
    skipped = 0
    errors = []
    for path in sorted(INVOICE_DIR.glob("*.pdf")):
        if db.query(Invoice).filter(Invoice.file_name == path.name).first():
            skipped += 1
            continue
        try:
            process_invoice(db, path, path.name)
            added += 1
        except Exception as e:
            db.rollback()
            errors.append(f"{path.name}: {e}")
    return {"added": added, "skipped": skipped, "errors": errors}


def invoice_facts(invoice, shipment, findings):
    lines = [
        f"Invoice {invoice.invoice_no} from {invoice.vendor}, dated {invoice.invoice_date}, "
        f"PO {invoice.po_no}, shipment {invoice.shipment_id}.",
        f"Quantity {invoice.quantity} at Rs {invoice.unit_rate:,.2f}. Line haul Rs {invoice.line_haul:,.2f}, "
        f"fuel Rs {invoice.fuel:,.2f}, other charge Rs {invoice.other_charge:,.2f}, "
        f"GST Rs {invoice.gst:,.2f}, total Rs {invoice.total:,.2f}.",
        f"Vendor note (a claim, not proof): {invoice.note or 'none'}",
        f"System status: {invoice.status}. Suggested payable amount: Rs {invoice.payable_amount:,.2f}.",
    ]
    if shipment:
        lines.append(f"Shipment file: PO rate Rs {shipment.po_rate:,.2f}, PO quantity {shipment.po_qty}, "
                     f"received {shipment.received_qty}, damaged {shipment.damaged_qty}.")
    if findings:
        lines.append("Findings:")
        for f in findings:
            lines.append(f"- [{f.severity}] {f.message} Amount: Rs {f.amount:,.2f}. "
                         f"Rule: {f.rule or '-'} Evidence: {f.evidence or '-'}")
    else:
        lines.append("Findings: none, all checks passed.")
    return "\n".join(lines)


def all_invoices_summary(db):
    lines = []
    for inv in db.query(Invoice).order_by(Invoice.id).all():
        findings = db.query(Finding).filter(Finding.invoice_id == inv.id).all()
        issues = "; ".join(f.message for f in findings) or "no issues"
        lines.append(f"#{inv.id} {inv.invoice_no} | {inv.vendor} | status {inv.status} | total Rs {inv.total:,.2f} "
                     f"| payable Rs {inv.payable_amount:,.2f} | at risk Rs {inv.amount_at_risk:,.2f} | {issues}")
    return "\n".join(lines)
