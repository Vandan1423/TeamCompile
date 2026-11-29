import os
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine, get_db
from models import Finding, Invoice, Shipment
from processing import INVOICE_DIR, UPLOAD_DIR, load_sample_invoices, load_shipments, process_invoice


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        load_shipments(db)
        if os.getenv("AUTO_LOAD", "true").lower() == "true":
            load_sample_invoices(db)
    finally:
        db.close()
    yield


app = FastAPI(title="Invoice Dashboard", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def to_dict(row):
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


def get_invoice_or_404(db, invoice_id):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


def invoice_file_path(invoice):
    for directory in (UPLOAD_DIR, INVOICE_DIR):
        candidate = (directory / invoice.file_name).resolve()
        if candidate.parent == directory.resolve() and candidate.is_file():
            return candidate
    raise HTTPException(status_code=404, detail="Invoice PDF not found")


@app.get("/invoices")
def list_invoices(db: Session = Depends(get_db)):
    result = []
    invoices = db.query(Invoice).order_by(Invoice.created_at.desc(), Invoice.id.desc()).all()
    for invoice in invoices:
        row = to_dict(invoice)
        row["issue_count"] = db.query(Finding).filter(Finding.invoice_id == invoice.id).count()
        result.append(row)
    return result


@app.post("/invoices/upload", status_code=201)
async def upload_invoice(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    original_name = file.filename or "invoice.pdf"
    if not original_name.lower().endswith(".pdf") or not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Please upload a valid PDF invoice")
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File is too big (maximum 5 MB)")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.basename(original_name))
    file_name = f"upload_{uuid.uuid4().hex[:8]}_{safe_name}"
    path = UPLOAD_DIR / file_name
    path.write_bytes(content)

    try:
        invoice = process_invoice(db, path, file_name)
    except ValueError as error:
        db.rollback()
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(error)) from error

    findings = db.query(Finding).filter(Finding.invoice_id == invoice.id).all()
    return {"invoice": to_dict(invoice), "findings": [to_dict(item) for item in findings]}


@app.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = get_invoice_or_404(db, invoice_id)
    shipment = db.query(Shipment).filter(Shipment.invoice_no == invoice.invoice_no).first()
    findings = db.query(Finding).filter(Finding.invoice_id == invoice.id).order_by(Finding.id).all()
    return {
        "invoice": to_dict(invoice),
        "shipment": to_dict(shipment) if shipment else None,
        "findings": [to_dict(item) for item in findings],
    }


@app.get("/invoices/{invoice_id}/pdf")
def get_invoice_pdf(invoice_id: int, db: Session = Depends(get_db)):
    invoice = get_invoice_or_404(db, invoice_id)
    path: Path = invoice_file_path(invoice)
    return FileResponse(path, media_type="application/pdf", filename=invoice.file_name)
