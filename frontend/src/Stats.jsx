import { money } from "./data";

export default function Stats({ invoices }) {
    const approved = invoices.filter(
        (invoice) => invoice.status === "approved",
    ).length;
    const rejected = invoices.filter(
        (invoice) => invoice.status === "rejected",
    ).length;
    const waiting = invoices.length - approved - rejected;

    let saved = 0;
    for (const invoice of invoices) {
        saved += invoice.total - invoice.payable_amount;
    }

    return (
        <div className="stats">
            <div className="stat">
                <small>Invoices</small>
                <b>{invoices.length}</b>
            </div>
            <div className="stat">
                <small>Waiting</small>
                <b>{waiting}</b>
            </div>
            <div className="stat">
                <small>Approved</small>
                <b>{approved}</b>
            </div>
            <div className="stat">
                <small>Rejected</small>
                <b>{rejected}</b>
            </div>
            <div className="stat">
                <small>Money saved</small>
                <b>{money(saved)}</b>
            </div>
        </div>
    );
}
