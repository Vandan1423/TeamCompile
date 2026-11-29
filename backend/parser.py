from datetime import datetime

import openpyxl
from pypdf import PdfReader

LABELS = {
    "Invoice number": "invoice_no",
    "Invoice date": "invoice_date",
    "Invoice total": "total",
    "Vendor note": "note",
    "Vendor": "vendor",
    "PO number": "po_no",
    "Shipment ID": "shipment_id",
    "Quantity": "quantity",
    "Unit rate": "unit_rate",
    "Line haul": "line_haul",
    "Fuel surcharge": "fuel",
    "Other charge": "other_charge",
    "Subtotal": "subtotal",
    "GST": "gst",
}

MONEY_FIELDS = ["unit_rate", "line_haul", "fuel", "other_charge", "subtotal", "gst", "total"]
REQUIRED_FIELDS = ["invoice_no", "vendor", "quantity", "unit_rate", "line_haul", "fuel", "gst", "total"]


def read_pdf_text(path):
    try:
        reader = PdfReader(path)
        text = ""
        for page in reader.pages:
            text += (page.extract_text() or "") + "\n"
    except Exception:
        raise ValueError("PDF file reading error.")
    return text


def to_number(value):
    return float(value.replace("INR", "").replace("Rs", "").replace(",", "").strip())


def parse_invoice(path):
    text = read_pdf_text(path)
    labels = sorted(LABELS.keys(), key=len, reverse=True)
    data = {"other_charge": 0.0}

    for line in text.splitlines():
        line = line.strip()
        for label in labels:
            if line.startswith(label + " "):
                data[LABELS[label]] = line[len(label):].strip()
                break

    missing = [field for field in REQUIRED_FIELDS if field not in data]
    if missing:
        raise ValueError("Could not read these fields from the PDF: " + ", ".join(missing))

    for field in MONEY_FIELDS:
        if isinstance(data.get(field), str):
            data[field] = to_number(data[field])
    data["quantity"] = int(data["quantity"])

    if "subtotal" not in data:
        data["subtotal"] = data["line_haul"] + data["fuel"] + data["other_charge"]
    return data


def to_time(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    value = str(value).strip()
    if value == "" or value.lower() == "not recorded":
        return None
    return datetime.strptime(value, "%d-%b-%Y %H:%M")


def to_int(value):
    if value is None or str(value).strip() == "":
        return None
    return int(value)


def read_shipments(path):
    sheet = openpyxl.load_workbook(path, data_only=True).active
    rows = list(sheet.iter_rows(values_only=True))
    header = rows[0]
    shipments = []

    for row in rows[1:]:
        r = dict(zip(header, row))
        if not r.get("Case_ID"):
            continue
        shipments.append({
            "case_id": r["Case_ID"],
            "vendor": r["Vendor"],
            "invoice_no": r["Invoice_No"],
            "po_no": r["PO_No"],
            "shipment_id": r["Shipment_ID"],
            "po_rate": float(r["PO_Unit_Rate_INR"]),
            "invoice_rate": float(r["Invoice_Unit_Rate_INR"]),
            "po_qty": to_int(r["PO_Qty"]),
            "invoice_qty": to_int(r["Invoice_Qty"]),
            "received_qty": to_int(r["Received_Qty"]),
            "damaged_qty": to_int(r["Damaged_Qty"]),
            "po_due_time": to_time(r["PO_Due_Time"]),
            "carrier_time": to_time(r["Carrier_Delivery_Time"]),
            "receiver_time": to_time(r["Receiver_Delivery_Time"]),
            "line_haul": float(r["Line_Haul_INR"]),
            "fuel": float(r["Fuel_INR"]),
            "other_charge": float(r["Other_Charge_INR"] or 0),
            "gst": float(r["GST_On_Invoice_INR"]),
            "note": r["Record_Note"],
        })
    return shipments
