import { useEffect, useState } from "react";
import "./App.css";
import Dashboard from "./Dashboard";
import { API } from "./data";
import Detail from "./DetailPage";

export default function App() {
    const [invoices, setInvoices] = useState([]);
    const [openId, setOpenId] = useState(null);
    const [error, setError] = useState("");
    const [uploading, setUploading] = useState(false);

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

    function showInvoice(id) {
        setOpenId(id);
        window.scrollTo(0, 0);
    }

    function decide(action) {
        fetch(API + "/invoices/" + openId + "/" + action, {
            method: "POST",
        }).then(() => loadInvoices());
    }

    function uploadInvoice(event) {
        const file = event.target.files[0];
        event.target.value = "";
        if (!file) return;

        const form = new FormData();
        form.append("file", file);
        setUploading(true);
        setError("");

        fetch(API + "/invoices/upload", { method: "POST", body: form })
            .then((response) => response.json())
            .then((data) => {
                if (data.detail) {
                    setError(data.detail);
                } else {
                    loadInvoices();
                    showInvoice(data.id);
                }
            })
            .catch(() => setError("Backend Failed"))
            .finally(() => setUploading(false));
    }

    const selected = invoices.find((invoice) => invoice.id === openId);

    return (
        <div className="page">
            <div className="header">
                <h1>Invoice Dashboard</h1>
                <label className="upload">
                    {uploading ? "AI is checking..." : "Upload invoice"}
                    <input
                        type="file"
                        accept=".pdf"
                        hidden
                        disabled={uploading}
                        onChange={uploadInvoice}
                    />
                </label>
            </div>
            {error && <p className="error">{error}</p>}

            {selected ? (
                <Detail
                    invoice={selected}
                    onBack={() => showInvoice(null)}
                    onDecide={decide}
                />
            ) : (
                <Dashboard invoices={invoices} onOpen={showInvoice} />
            )}
        </div>
    );
}
