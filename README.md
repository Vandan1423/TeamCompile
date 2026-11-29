# Invoice Dashboard

A dashboard that lists every invoice with a status decided by AI, shows what is wrong with it and how to fix it, and lets a person approve or reject it.

## Run the backend

```bash
cd backend
source ../.venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # then put your Groq API key in .env
uvicorn main:app --reload
```

On startup the backend reads every PDF in `data/invoices/` and the shipment sheet in `data/reference/`. For each invoice it sends the contract rules (`Shared_Contract_Rules.pdf`), the invoice, and its shipment record to the AI (`openai/gpt-oss-120b` on Groq). The AI decides the status, lists the problems with a fix for each, and works out the amount to pay.

There is no database:
- AI answers are saved to `backend/ai_results.json`, so each invoice is only sent to the AI once. Delete the file to ask the AI again.
- Approve / reject clicks are saved to `backend/decisions.json`. Delete the file to reset them.

## Run the dashboard

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/invoices` | All invoices, each with its shipment record, problems (reason + fix), status and payable amount |
| POST | `/invoices/upload` | Upload a PDF invoice: it is saved to `data/invoices/` and checked by the AI |
| POST | `/invoices/{id}/approve` | Mark an invoice as approved |
| POST | `/invoices/{id}/reject` | Mark an invoice as rejected |
| GET | `/invoices/{id}/pdf` | Original invoice PDF |

## Statuses

| Status | Meaning |
|---|---|
| `ready_to_approve` | No problems found |
| `approve_with_deduction` | Late delivery: pay with the SLA credit deducted |
| `dispute` | Vendor charged more than the contract allows |
| `needs_review` | Something is missing or wrong: a person must check it |
| `duplicate` | Same invoice sent twice: pay nothing |
| `approved` / `rejected` | A person decided |
