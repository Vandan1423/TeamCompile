# Invoice Dashboard

A focused invoice dashboard that lists invoices and their status, accepts PDF uploads, and shows every invoice field, shipment detail, and detected problem.

## Run the backend

```bash
cd backend
source ../.venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

On startup the backend loads the reference shipment sheet and the PDFs in `data/invoices/`.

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
| GET | `/invoices` | Invoice list with status and issue count |
| POST | `/invoices/upload` | Upload a PDF invoice (maximum 5 MB) |
| GET | `/invoices/{id}` | Invoice, shipment, and detected problems |
| GET | `/invoices/{id}/pdf` | Original invoice PDF |

## Checks

Invoices are checked for duplicates, PO match, invoice maths, PDF versus shipment data, fuel cap, PO rate, received quantity, damaged goods, extra charges, SLA credits, delay exceptions, and GST.
