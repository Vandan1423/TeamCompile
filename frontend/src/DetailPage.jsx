import Badge from "./Badge";
import { API, INVOICE_FIELDS, money, SHIPMENT_FIELDS, show } from "./data";
import Problems from "./Problems";

function Fields({ data, fields }) {
    return (
        <table>
            <tbody>
                {fields.map(([label, key]) => (
                    <tr key={key}>
                        <th>{label}</th>
                        <td>{show(data[key], key)}</td>
                    </tr>
                ))}
            </tbody>
        </table>
    );
}

export default function Detail({ invoice, onBack, onDecide }) {
    return (
        <>
            <button onClick={onBack}>← Back</button>

            <h2>
                {invoice.invoice_no} <Badge status={invoice.status} />
            </h2>
            <p>{invoice.vendor}</p>

            <h3>Problems and how to fix them</h3>
            <Problems problems={invoice.problems} />

            <h3>Decision</h3>
            <p>
                Suggested payment: <b>{money(invoice.payable_amount)}</b> of{" "}
                {money(invoice.total)}
            </p>
            {!(invoice.status === "approved" || invoice.status === "rejected") ? (
                <div>
                    <button
                        className="approve"
                        onClick={() => onDecide("approve")}
                    >
                        Approve
                    </button>
                    <button
                        className="reject"
                        onClick={() => onDecide("reject")}
                    >
                        Reject
                    </button>
                </div>
            ) : null}
            <a href={API + "/invoices/" + invoice.id + "/pdf"} target="_blank">
                View PDF
            </a>

            <h3>Invoice</h3>
            <Fields data={invoice} fields={INVOICE_FIELDS} />

            <h3>Shipment record</h3>
            {invoice.shipment ? (
                <Fields data={invoice.shipment} fields={SHIPMENT_FIELDS} />
            ) : (
                <p>No shipment record</p>
            )}
        </>
    );
}
