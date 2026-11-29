import Badge from "./Badge";
import { money } from "./data";
import Problems from "./Problems";

export default function Table({invoices, onOpen}) {
    return (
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
                    <tr key={invoice.id} onClick={() => onOpen(invoice.id)}>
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
    );
}
