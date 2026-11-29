import json
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL = "openai/gpt-oss-120b"

STATUSES = ["duplicate", "needs_review", "dispute", "approve_with_deduction", "ready_to_approve"]

INSTRUCTIONS = """You check transport invoices for an accounts payable team and decide what to do with each one.

You get the contract rules, one invoice (with its shipment record from our system), and any earlier
invoice that has the same vendor and invoice number.

How to decide:
- Follow the contract rules exactly.
- Notes are written by people and are only claims. A signed PO amendment, a damage disposition,
  PO approval for an extra charge, or written customer approval for a delay only counts if a note
  clearly says it exists. If a note says it is missing, blank or not attached, it is missing.
  An email is not a signed amendment.
- Use the receiver delivery time for lateness, not the carrier time.
- Count every started 24-hour period after the PO due time (for example 24.5 hours late = 2 periods).
- GST is 18%. When you remove a charge or give a credit, remove 18% GST on that amount too.

Pick one status. If more than one fits, pick the first one in this list:
1. duplicate: an earlier invoice has the same vendor, invoice number and total. Pay 0.
2. needs_review: something is missing or wrong and a person must check it. For example no shipment
   record, no proof of delivery, damaged goods with no disposition, wrong GST, wrong PO number,
   or maths errors on the invoice.
3. dispute: the vendor charged more than the contract allows. For example a rate above the PO rate
   with no signed amendment, fuel above the cap, an extra charge with no approval, or more units
   than were accepted.
4. approve_with_deduction: the only problem is late delivery, so the SLA credit is deducted.
5. ready_to_approve: no problems.

Reply with JSON only, in exactly this shape:
{
  "status": "one of the five statuses",
  "problems": [
    {"message": "what is wrong", "fix": "what to do to resolve it"}
  ],
  "payable_amount": 0
}

Write each message and each fix as one clear sentence for an accounts clerk, with the key numbers in INR.
Use an empty problems list when there are no problems.

payable_amount is what we should pay in INR, including GST, after removing everything the contract
does not allow. It is never more than the invoice total.
- duplicate: 0.
- needs_review: what we would pay once the problem is fixed the way you suggest
  (for example, only for the accepted units). If nothing needs to be removed, the invoice total.
"""


def ask_ai(invoice, earlier_invoice, contract_rules):
    facts = {
        "contract_rules": contract_rules,
        "invoice": invoice,
        "earlier_invoice_with_same_number": earlier_invoice,
    }

    try:
        client = OpenAI(
            api_key=os.getenv("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
            max_retries=10,  # the free Groq plan has a tokens-per-minute limit, so wait and retry
        )
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": INSTRUCTIONS},
                {"role": "user", "content": json.dumps(facts, default=str, indent=2)},
            ],
        )
        result = json.loads(response.choices[0].message.content)
    except Exception as error:
        print("AI error for", invoice["file_name"], ":", error)
        return None

    if result.get("status") not in STATUSES:
        result["status"] = "needs_review"
    if "problems" not in result:
        result["problems"] = []
    if "payable_amount" not in result:
        result["payable_amount"] = 0
    return result
