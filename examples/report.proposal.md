# Proposal: automating "Weekly sales report"

## What happens today
6 manual steps, about 67 minutes each time, 4.3 times a month: **4.8 hours a month**.

## What I would build
An n8n workflow that starts when a schedule fires.
- 4 step(s) run automatically by fixed rules.
- 1 step(s) are drafted by an AI model and checked by a person.
- 1 step(s) stay with a person.

| # | Step | Who does it | Minutes now | Minutes saved |
|---|------|-------------|-------------|---------------|
| 1 | Every Monday at 9am, download last week's orders from Shopify as a CSV | Automatic (rule) | 5 | 5 |
| 2 | Paste the orders into the sales spreadsheet | Automatic (rule) | 10 | 10 |
| 3 | Calculate totals per product and compare them with the week before | Automatic (rule) | 20 | 20 |
| 4 | Write a short summary of what changed | AI draft, person checks | 15 | 11.2 |
| 5 | Post the summary in the team Slack channel | Automatic (rule) | 2 | 2 |
| 6 | Decide which products to reorder | Stays with you | 15 | 0 |

## Time saved
**About 3.5 hours a month** (1.4 hours of the work stays with people).
At your hourly cost that is about **156.6 USD a month**.

How this was worked out (your numbers):
- Time per run today: 5 + 10 + 20 + 15 + 2 + 15 = 67 min
- Saved per run: 5 x 1 + 10 x 1 + 20 x 1 + 15 x 0.75 + 2 x 1 = 48.25 min
- Hours saved per month: 48.25 min x 4.33 runs / 60 = 3.48 h (of 4.84 h spent today)
- Value per month: 3.48 h x 45 USD/h = 156.6 USD

Not included in this number: the time to build and look after the workflow, fixing runs that fail, and any speed-up of the steps that stay with people.

## How I would deliver it
1. Run the workflow on 5 to 10 real past examples with you and fix what does not match how you work.
2. Connect your accounts (email, sheets, apps) with your own logins inside n8n. I never need your passwords.
3. Turn it on with the AI steps in review mode; you approve each AI draft for the first weeks.
4. Hand over a short guide: what runs, where to see failed runs, how to switch it off.

## Next step
A 15-minute call to walk through one real example of this process together.
