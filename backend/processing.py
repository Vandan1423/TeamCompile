from pathlib import Path

import rules
from models import Finding, Invoice, Shipment
from parser import parse_invoice, read_shipments

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INVOICE_DIR = DATA_DIR / "invoices"
UPLOAD_DIR = DATA_DIR / "uploads"
SHIPMENT_FILE = DATA_DIR / "reference" / "Vendor_PO_Shipment_Data.xlsx"


def load_shipments(db):
    rows = read_shipments(SHIPMENT_FILE)
    for row in rows:
        db.merge(Shipment(**row))
    db.commit()
    return len(rows)


def check_invoice(db, invoice):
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

    db.commit()
    return invoice


def process_invoice(db, path, file_name):
    data = parse_invoice(path)
    invoice = Invoice(file_name=file_name, **data)
    db.add(invoice)
    db.flush()
    return check_invoice(db, invoice)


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
