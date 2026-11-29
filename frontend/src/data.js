const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

const STATUS = {
    ready_to_approve: { label: "Ready to approve", color: "#d9f2e6" },
    approve_with_deduction: {
        label: "Approve with deduction",
        color: "#dfeafb",
    },
    dispute: { label: "Dispute", color: "#fdebd3" },
    needs_review: { label: "Needs review", color: "#fff3bf" },
    duplicate: { label: "Duplicate", color: "#fbdcd8" },
    approved: { label: "Approved", color: "#d9f2e6" },
    rejected: { label: "Rejected", color: "#fbdcd8" },
};

const INVOICE_FIELDS = [
    ["Invoice date", "invoice_date"],
    ["PO number", "po_no"],
    ["Shipment ID", "shipment_id"],
    ["Quantity", "quantity"],
    ["Unit rate", "unit_rate"],
    ["Line haul", "line_haul"],
    ["Fuel", "fuel"],
    ["Other charge", "other_charge"],
    ["Subtotal", "subtotal"],
    ["GST", "gst"],
    ["Total", "total"],
    ["Vendor note", "note"],
];

const SHIPMENT_FIELDS = [
    ["PO rate", "po_rate"],
    ["PO quantity", "po_qty"],
    ["Received quantity", "received_qty"],
    ["Damaged quantity", "damaged_qty"],
    ["Due time", "po_due_time"],
    ["Delivered time", "receiver_time"],
    ["Note", "note"],
];

function money(value) {
    return value.toLocaleString("en-IN", {
        style: "currency",
        currency: "INR",
    });
}

function show(value, key) {
    if (value === null) return "-";
    if (key.endsWith("_time")) return value.replace("T", " ").slice(0, 16);
    if (typeof value === "number") return value.toLocaleString("en-IN");
    return value;
}

export { API, INVOICE_FIELDS, money, SHIPMENT_FIELDS, show, STATUS };
