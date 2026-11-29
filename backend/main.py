import os
import re
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

import ai
from database import Base, SessionLocal, engine, get_db
from models import AuditLog, Finding, Invoice, Shipment
from processing import (UPLOAD_DIR, add_log, all_invoices_summary, check_invoice, get_contract_rules,
                        invoice_facts, load_sample_invoices, load_shipments, process_invoice)

USERS = {
    "asha": "clerk",
    "rahul": "manager",
    "neha": "auditor",
}

FINAL_STATUSES = ["approved", "disputed", "rejected"]
ACTIONS = {"approve": "approved", "dispute": "disputed", "reject": "rejected"}


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        load_shipments(db)
        if os.getenv("AUTO_LOAD", "true").lower() == "true":
            print("Loaded sample invoices:", load_sample_invoices(db))
    finally:
        db.close()
    yield


app = FastAPI(title="Invoice Intelligence & Dispute Management", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ActionRequest(BaseModel):
    action: str
    comment: str = ""


class ChatRequest(BaseModel):
    question: str


def get_user(x_user: str | None = Header(default=None)):
    if not x_user or x_user.lower() not in USERS:
        raise HTTPException(status_code=401, detail="Send a valid X-User header: asha (clerk), rahul (manager) or neha (auditor)")
    return {"name": x_user.lower(), "role": USERS[x_user.lower()]}


def to_dict(row):
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


def get_invoice_or_404(db, invoice_id):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


@app.get("/health")
def health():
    return {"status": "ok", "ai_enabled": bool(ai.API_KEY)}


@app.post("/load")
def load_data(user=Depends(get_user), db: Session = Depends(get_db)):
    shipments = load_shipments(db)
    result = load_sample_invoices(db)
    add_log(db, None, user["name"], "load_samples", f"Added {result['added']}, skipped {result['skipped']}")
    db.commit()
    return {"shipments": shipments, **result}


@app.post("/invoices/upload")
async def upload_invoice(file: UploadFile = File(...), user=Depends(get_user), db: Session = Depends(get_db)):
    if user["role"] == "auditor":
        raise HTTPException(status_code=403, detail="Auditors can't upload invoices")
    content = await file.read()
    if not (file.filename or "").lower().endswith(".pdf") or not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Please upload a PDF invoice")
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File is too big (max 5 MB)")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.basename(file.filename))
    file_name = f"upload_{uuid.uuid4().hex[:8]}_{safe_name}"
    path = UPLOAD_DIR / file_name
    path.write_bytes(content)

    try:
        invoice = process_invoice(db, path, file_name, user["name"])
    except ValueError as e:
        db.rollback()
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(e))
    findings = db.query(Finding).filter(Finding.invoice_id == invoice.id).all()
    return {"invoice": to_dict(invoice), "findings": [to_dict(f) for f in findings]}


@app.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    invoices = db.query(Invoice).all()
    findings = db.query(Finding).all()

    by_status = {}
    for inv in invoices:
        by_status[inv.status] = by_status.get(inv.status, 0) + 1

    issues_by_type = {}
    for f in findings:
        issues_by_type[f.type] = issues_by_type.get(f.type, 0) + 1

    open_invoices = [inv for inv in invoices if inv.status not in FINAL_STATUSES]
    recent = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(10).all()

    return {
        "total_invoices": len(invoices),
        "total_value": round(sum(inv.total for inv in invoices), 2),
        "waiting_for_action": len(open_invoices),
        "amount_at_risk": round(sum(inv.amount_at_risk for inv in open_invoices), 2),
        "sla_credits": round(sum(f.amount for f in findings if f.type == "late_delivery"), 2),
        "by_status": by_status,
        "issues_by_type": issues_by_type,
        "recent_activity": [to_dict(log) for log in recent],
    }


@app.get("/invoices")
def list_invoices(status: str | None = None, vendor: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Invoice)
    if status:
        query = query.filter(Invoice.status == status)
    if vendor:
        query = query.filter(Invoice.vendor.ilike(f"%{vendor}%"))
    result = []
    for inv in query.order_by(Invoice.id).all():
        row = to_dict(inv)
        row["issue_count"] = db.query(Finding).filter(Finding.invoice_id == inv.id).count()
        result.append(row)
    return result


@app.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = get_invoice_or_404(db, invoice_id)
    shipment = db.query(Shipment).filter(Shipment.invoice_no == invoice.invoice_no).first()
    findings = db.query(Finding).filter(Finding.invoice_id == invoice.id).all()
    logs = db.query(AuditLog).filter(AuditLog.invoice_id == invoice.id).order_by(AuditLog.id).all()
    return {
        "invoice": to_dict(invoice),
        "shipment": to_dict(shipment) if shipment else None,
        "findings": [to_dict(f) for f in findings],
        "audit": [to_dict(log) for log in logs],
    }


@app.post("/invoices/{invoice_id}/recheck")
def recheck_invoice(invoice_id: int, user=Depends(get_user), db: Session = Depends(get_db)):
    invoice = get_invoice_or_404(db, invoice_id)
    if invoice.status in FINAL_STATUSES:
        raise HTTPException(status_code=409, detail=f"Invoice is already {invoice.status}")
    invoice = check_invoice(db, invoice, user["name"])
    return to_dict(invoice)


@app.post("/invoices/{invoice_id}/action")
def take_action(invoice_id: int, body: ActionRequest, user=Depends(get_user), db: Session = Depends(get_db)):
    if user["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only a manager can approve, dispute or reject invoices")
    if body.action not in ACTIONS:
        raise HTTPException(status_code=400, detail="Action must be approve, dispute or reject")

    invoice = get_invoice_or_404(db, invoice_id)
    if invoice.status in FINAL_STATUSES:
        raise HTTPException(status_code=409, detail=f"Invoice is already {invoice.status}")
    if body.action == "approve" and invoice.status == "duplicate":
        raise HTTPException(status_code=409, detail="A duplicate invoice can't be approved. Reject it instead.")
    if body.action == "approve" and invoice.status in ["needs_review", "dispute_recommended"] and not body.comment.strip():
        raise HTTPException(status_code=400, detail="Add a comment explaining why you are approving an invoice with issues")

    old_status = invoice.status
    invoice.status = ACTIONS[body.action]
    details = f"{old_status} -> {invoice.status}"
    if body.comment:
        details += f". Comment: {body.comment}"
    add_log(db, invoice.id, user["name"], body.action, details)
    db.commit()
    return to_dict(invoice)


@app.get("/invoices/{invoice_id}/explain")
def explain(invoice_id: int, db: Session = Depends(get_db)):
    invoice = get_invoice_or_404(db, invoice_id)
    shipment = db.query(Shipment).filter(Shipment.invoice_no == invoice.invoice_no).first()
    findings = db.query(Finding).filter(Finding.invoice_id == invoice.id).all()
    return ai.explain_invoice(invoice_facts(invoice, shipment, findings), findings, invoice.status)


@app.get("/invoices/{invoice_id}/dispute-email")
def draft_dispute_email(invoice_id: int, db: Session = Depends(get_db)):
    invoice = get_invoice_or_404(db, invoice_id)
    shipment = db.query(Shipment).filter(Shipment.invoice_no == invoice.invoice_no).first()
    findings = db.query(Finding).filter(Finding.invoice_id == invoice.id).all()
    return ai.dispute_email(invoice_facts(invoice, shipment, findings), invoice, findings)


@app.post("/chat")
def chat(body: ChatRequest, db: Session = Depends(get_db)):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question is empty")
    return ai.answer_question(body.question, all_invoices_summary(db), get_contract_rules())


@app.get("/audit")
def audit_log(invoice_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(AuditLog)
    if invoice_id is not None:
        query = query.filter(AuditLog.invoice_id == invoice_id)
    return [to_dict(log) for log in query.order_by(AuditLog.id.desc()).all()]
