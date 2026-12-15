# Proposal: automating "Supplier invoices"

## What happens today
6 manual steps, about 21 minutes each time, 120 times a month: **42 hours a month**.

## What I would build
An n8n workflow that starts when a new email arrives in the inbox.
- 4 step(s) run automatically by fixed rules.
- 1 step(s) are drafted by an AI model and checked by a person.
- 1 step(s) stay with a person (sign-offs pause the workflow until someone clicks Approve).

| # | Step | Who does it | Minutes now | Minutes saved |
|---|------|-------------|-------------|---------------|
| 1 | An invoice email arrives in the accounts inbox | Automatic (rule) | 2 | 2 |
| 2 | Read the PDF invoice and pull out the supplier, amount and due date | AI draft, person checks | 4 | 3 |
| 3 | Type the details into the invoices spreadsheet | Automatic (rule) | 3 | 3 |
| 4 | Manager approves invoices over 1,000 | Stays with you | 5 | 0 |
| 5 | Enter the bill in QuickBooks | Automatic (rule) | 4 | 4 |
| 6 | Email the supplier to confirm the payment date | Automatic (rule) | 3 | 3 |

## Time saved
**About 30 hours a month** (12 hours of the work stays with people).
At your hourly cost that is about **1050 USD a month**.

How this was worked out (your numbers):
- Time per run today: 2 + 4 + 3 + 5 + 4 + 3 = 21 min
- Saved per run: 2 x 1 + 4 x 0.75 + 3 x 1 + 4 x 1 + 3 x 1 = 15 min
- Hours saved per month: 15 min x 120 runs / 60 = 30 h (of 42 h spent today)
- Value per month: 30 h x 35 USD/h = 1050 USD

Not included in this number: the time to build and look after the workflow, fixing runs that fail, and any speed-up of the steps that stay with people.

## How I would deliver it
1. Run the workflow on 5 to 10 real past examples with you and fix what does not match how you work.
2. Connect your accounts (email, sheets, apps) with your own logins inside n8n. I never need your passwords.
3. Turn it on with the AI steps in review mode; you approve each AI draft for the first weeks.
4. Hand over a short guide: what runs, where to see failed runs, how to switch it off.

## Next step
A 15-minute call to walk through one real example of this process together.
