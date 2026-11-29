from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(primary_key=True)
    file_name: Mapped[str] = mapped_column(unique=True)
    invoice_no: Mapped[str]
    vendor: Mapped[str]
    invoice_date: Mapped[str | None]
    po_no: Mapped[str | None]
    shipment_id: Mapped[str | None]
    quantity: Mapped[int]
    unit_rate: Mapped[float]
    line_haul: Mapped[float]
    fuel: Mapped[float]
    other_charge: Mapped[float] = mapped_column(default=0)
    subtotal: Mapped[float]
    gst: Mapped[float]
    total: Mapped[float]
    note: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="received")
    amount_at_risk: Mapped[float] = mapped_column(default=0)
    payable_amount: Mapped[float] = mapped_column(default=0)
    duplicate_of: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)


class Shipment(Base):
    __tablename__ = "shipments"

    case_id: Mapped[str] = mapped_column(primary_key=True)
    vendor: Mapped[str]
    invoice_no: Mapped[str]
    po_no: Mapped[str]
    shipment_id: Mapped[str]
    po_rate: Mapped[float]
    invoice_rate: Mapped[float]
    po_qty: Mapped[int]
    invoice_qty: Mapped[int]
    received_qty: Mapped[int | None]
    damaged_qty: Mapped[int | None]
    po_due_time: Mapped[datetime]
    carrier_time: Mapped[datetime | None]
    receiver_time: Mapped[datetime | None]
    line_haul: Mapped[float]
    fuel: Mapped[float]
    other_charge: Mapped[float]
    gst: Mapped[float]
    note: Mapped[str | None]


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    type: Mapped[str]
    severity: Mapped[str]
    message: Mapped[str]
    amount: Mapped[float] = mapped_column(default=0)
    rule: Mapped[str | None]
    evidence: Mapped[str | None]


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int | None]
    user: Mapped[str]
    action: Mapped[str]
    details: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
