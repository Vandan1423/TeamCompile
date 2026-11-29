# Invoice Intelligence & Dispute Management Platform

Checks vendor invoices against PO/shipment records and the shared contract rules, explains every issue with evidence, and lets a manager approve, dispute or reject.

## Run the backend

```bash
cd backend
source ../.venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload
```

Open http://localhost:8000/docs. On startup it loads the Excel sheet and every PDF in `data/invoices/`.

Put a Groq key in `backend/.env` (`LLM_API_KEY=...`) to turn on AI. Without a key, explanations and emails use templates.

To demo duplicate detection live, move `data/invoices/AR-401_copy.pdf` somewhere else before starting, then upload it from the UI.

## Users (send as `X-User` header)

| User | Role | Can |
|---|---|---|
| asha | clerk | upload, recheck |
| rahul | manager | upload, recheck, approve / dispute / reject |
| neha | auditor | read only |

Read endpoints don't need the header.

## API

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | `ai_enabled` tells you if the LLM key is set |
| GET | `/dashboard` | totals, `by_status`, `amount_at_risk`, `sla_credits`, `issues_by_type`, `recent_activity` |
| GET | `/invoices?status=&vendor=` | list with `issue_count` |
| GET | `/invoices/{id}` | `invoice`, `shipment`, `findings` (message, rule, evidence, amount), `audit` |
| POST | `/invoices/upload` | form-data `file` (PDF), needs `X-User` |
| POST | `/invoices/{id}/action` | `{"action": "approve" \| "dispute" \| "reject", "comment": ""}`, manager only |
| POST | `/invoices/{id}/recheck` | runs the checks again |
| GET | `/invoices/{id}/explain` | `{"text", "source": "ai" \| "template"}` |
| GET | `/invoices/{id}/dispute-email` | draft email to the vendor |
| POST | `/chat` | `{"question": "..."}` |
| GET | `/audit?invoice_id=` | audit trail, newest first |
| POST | `/load` | reload the sample folder, needs `X-User` |

## Invoice statuses

Set by the system: `ready_to_approve`, `approve_with_deduction`, `dispute_recommended`, `needs_review`, `duplicate`

Set by a manager: `approved`, `disputed`, `rejected`

## Checks

Duplicate (same vendor + invoice number), PO match, invoice maths, PDF vs shipment file, fuel cap 8%, PO rate, received quantity and damaged goods, extra charges, SLA credit (2% of line haul per started 24 hours, receiver time), delay exceptions, GST 18%.

## Assumptions

- Missing evidence (signed amendment, damage disposition, written approval, proof of delivery) is treated as missing. We never guess; those invoices go to `needs_review`.
- SLA credits and disputed amounts are calculated before GST.
- Vendor notes are claims, not proof.
- AI only writes explanations, emails and chat answers. If its answer contains a number that isn't in the facts, the template is used instead.
