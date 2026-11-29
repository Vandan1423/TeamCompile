import { useEffect, useState } from "react";
import "./App.css";

const API = "http://localhost:8000";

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

function money(value) {
    return value.toLocaleString("en-IN", {
        style: "currency",
        currency: "INR",
    });
}

function Badge({ status }) {
    return (
        <span className="badge" style={{ background: STATUS[status].color }}>
            {STATUS[status].label}
        </span>
    );
}

function Problems({ problems }) {
    if (problems.length === 0) {
        return <p className="fix">No problems found</p>;
    }
    return problems.map((problem, index) => (
        <div key={index} className="problem">
            <div>{problem.message}</div>
            <div className="fix">Fix: {problem.fix}</div>
        </div>
    ));
}

function Dashboard({ invoices }) {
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
        <>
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

            <table className="list">
                <thead>
                    <tr>
                        <th>Invoice</th>
                        <th>Vendor</th>
                        <th>Amount</th>
                        <th>Status</th>
                        <th>Problems</th>
                    </tr>
                </thead>
                <tbody>
                    {invoices.map((invoice) => (
                        <tr key={invoice.id}>
                            <td>
                                <b>{invoice.invoice_no}</b>
                            </td>
                            <td>{invoice.vendor}</td>
                            <td>{money(invoice.total)}</td>
                            <td>
                                <Badge status={invoice.status} />
                            </td>
                            <td>
                                <Problems problems={invoice.problems} />
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </>
    );
}

export default function App() {
    const [invoices, setInvoices] = useState([]);
    const [error, setError] = useState("");

    function loadInvoices() {
        fetch(API + "/invoices")
            .then((response) => response.json())
            .then((data) => setInvoices(data))
            .catch(() =>
                setError(
                    "Cannot reach the backend. Is it running on port 8000?",
                ),
            );
    }

    useEffect(() => {
        loadInvoices();
    }, []);

    return (
        <div className="page">
            <h1>Invoice Dashboard</h1>
            {error && <p className="error">{error}</p>}

            <Dashboard invoices={invoices} />
        </div>
    );
}
