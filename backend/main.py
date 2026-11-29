import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from ai import ask_ai
from parser import parse_invoice, read_pdf_text, read_shipments

DATA_DIR = Path(__file__).parent.parent / "data"
INVOICE_DIR = DATA_DIR / "invoices"
SHIPMENT_FILE = DATA_DIR / "reference" / "Vendor_PO_Shipment_Data.xlsx"
RULES_FILE = DATA_DIR / "reference" / "Shared_Contract_Rules.pdf"
AI_RESULTS_FILE = Path(__file__).parent / "ai_results.json"
DECISIONS_FILE = Path(__file__).parent / "decisions.json"

CONTRACT_RULES = read_pdf_text(RULES_FILE)

# Shown when the AI could not check an invoice (for example, no API key)
AI_FAILED = {
    "status": "needs_review",
    "problems": [{
        "message": "The AI could not check this invoice.",
        "fix": "Check GROQ_API_KEY in backend/.env and restart the backend.",
    }],
    "payable_amount": 0,
}

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

invoices = []     # all invoices
shipments = {}    # shipment rows, by invoice number
ai_results = {}   # AI decisions, by file name (saved to ai_results.json)
decisions = {}    # approve / reject clicks, by file name (saved to decisions.json)


def find_earlier_invoice(invoice):
    for other in invoices:
        if other["vendor"] == invoice["vendor"] and other["invoice_no"] == invoice["invoice_no"]:
            return {"id": other["id"], "file_name": other["file_name"], "total": other["total"]}
    return None


def find_invoice(invoice_id):
    for invoice in invoices:
        if invoice["id"] == invoice_id:
            return invoice
    raise HTTPException(status_code=404, detail="Invoice not found")


def add_invoice(path):
    invoice = parse_invoice(path)
    invoice["id"] = len(invoices) + 1
    invoice["file_name"] = path.name
    invoice["shipment"] = shipments.get(invoice["invoice_no"])

    # Ask the AI only once per invoice, then reuse the saved answer
    if path.name not in ai_results:
        result = ask_ai(invoice, find_earlier_invoice(invoice), CONTRACT_RULES)
        if result:
            ai_results[path.name] = result
            AI_RESULTS_FILE.write_text(json.dumps(ai_results, indent=2))

    result = ai_results.get(path.name, AI_FAILED)
    invoice["problems"] = result["problems"]
    invoice["suggested_status"] = result["status"]
    invoice["payable_amount"] = result["payable_amount"]
    invoice["status"] = decisions.get(path.name, result["status"])
    invoices.append(invoice)
    return invoice


def load_data():
    for row in read_shipments(SHIPMENT_FILE):
        shipments[row["invoice_no"]] = row

    if AI_RESULTS_FILE.exists():
        ai_results.update(json.loads(AI_RESULTS_FILE.read_text()))
    if DECISIONS_FILE.exists():
        decisions.update(json.loads(DECISIONS_FILE.read_text()))

    for path in sorted(INVOICE_DIR.glob("*.pdf")):
        add_invoice(path)


def save_decision(invoice_id, status):
    invoice = find_invoice(invoice_id)
    invoice["status"] = status
    decisions[invoice["file_name"]] = status
    DECISIONS_FILE.write_text(json.dumps(decisions, indent=2))
    return invoice


load_data()


@app.get("/invoices")
def list_invoices():
    return invoices


@app.post("/invoices/upload")
def upload_invoice(file: UploadFile):
    file_name = Path(file.filename).name
    path = INVOICE_DIR / file_name

    if not file_name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file.")
    if path.exists():
        raise HTTPException(status_code=400, detail=f"{file_name} is already uploaded.")

    path.write_bytes(file.file.read())
    try:
        return add_invoice(path)
    except ValueError as error:
        path.unlink()
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/invoices/{invoice_id}/pdf")
def get_invoice_pdf(invoice_id: int):
    invoice = find_invoice(invoice_id)
    return FileResponse(INVOICE_DIR / invoice["file_name"], media_type="application/pdf")


@app.post("/invoices/{invoice_id}/approve")
def approve_invoice(invoice_id: int):
    return save_decision(invoice_id, "approved")


@app.post("/invoices/{invoice_id}/reject")
def reject_invoice(invoice_id: int):
    return save_decision(invoice_id, "rejected")
