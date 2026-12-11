"""Three made-up example processes for the demo. They run through the real mapper (rule classifier), no keys needed."""
from __future__ import annotations

from typing import TypedDict


class Example(TypedDict):
    id: str
    title: str
    description: str
    runs_per_month: float
    hourly_cost: float
    currency: str


EXAMPLES: list[Example] = [
    {
        "id": "invoices",
        "title": "Supplier invoices",
        "description": (
            "1. An invoice email arrives in the accounts inbox (2 min)\n"
            "2. Read the PDF invoice and pull out the supplier, amount and due date (4 min)\n"
            "3. Type the details into the invoices spreadsheet (3 min)\n"
            "4. Manager approves invoices over 1,000 (5 min)\n"
            "5. Enter the bill in QuickBooks (4 min)\n"
            "6. Email the supplier to confirm the payment date (3 min)"
        ),
        "runs_per_month": 120,
        "hourly_cost": 35,
        "currency": "USD",
    },
    {
        "id": "leads",
        "title": "Website enquiries",
        "description": (
            "1. A customer fills in the contact form on the website\n"
            "2. Copy their name, email and message into the CRM (3 min)\n"
            "3. Read the message and work out which service they want (3 min)\n"
            "4. Write a reply email with the prices for that service (8 min)\n"
            "5. Send the reply from the shared inbox (1 min)\n"
            "6. Call the customer if they have not answered after two days (10 min)"
        ),
        "runs_per_month": 80,
        "hourly_cost": 30,
        "currency": "USD",
    },
    {
        "id": "report",
        "title": "Weekly sales report",
        "description": (
            "1. Every Monday at 9am, download last week's orders from Shopify as a CSV (5 min)\n"
            "2. Paste the orders into the sales spreadsheet (10 min)\n"
            "3. Calculate totals per product and compare them with the week before (20 min)\n"
            "4. Write a short summary of what changed (15 min)\n"
            "5. Post the summary in the team Slack channel (2 min)\n"
            "6. Decide which products to reorder (15 min)"
        ),
        "runs_per_month": 4.33,
        "hourly_cost": 45,
        "currency": "USD",
    },
]


def get(example_id: str) -> Example:
    for ex in EXAMPLES:
        if ex["id"] == example_id:
            return ex
    raise KeyError(example_id)
