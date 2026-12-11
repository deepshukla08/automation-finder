# Proposal: automating "Website enquiries"

## What happens today
6 manual steps, about 25 minutes each time, 80 times a month: **33.3 hours a month**.

## What I would build
An n8n workflow that starts when someone submits the form (the form posts to a webhook).
- 3 step(s) run automatically by fixed rules.
- 2 step(s) are drafted by an AI model and checked by a person.
- 1 step(s) stay with a person.

| # | Step | Who does it | Minutes now | Minutes saved |
|---|------|-------------|-------------|---------------|
| 1 | A customer fills in the contact form on the website | Automatic (rule) | 0 | 0 |
| 2 | Copy their name, email and message into the CRM | Automatic (rule) | 3 | 3 |
| 3 | Read the message and work out which service they want | AI draft, person checks | 3 | 2.2 |
| 4 | Write a reply email with the prices for that service | AI draft, person checks | 8 | 6 |
| 5 | Send the reply from the shared inbox | Automatic (rule) | 1 | 1 |
| 6 | Call the customer if they have not answered after two days | Stays with you | 10 | 0 |

## Time saved
**About 16.3 hours a month** (17 hours of the work stays with people).
At your hourly cost that is about **489.9 USD a month**.

How this was worked out (your numbers):
- Time per run today: 0 + 3 + 3 + 8 + 1 + 10 = 25 min
- Saved per run: 3 x 1 + 3 x 0.75 + 8 x 0.75 + 1 x 1 = 12.25 min
- Hours saved per month: 12.25 min x 80 runs / 60 = 16.33 h (of 33.33 h spent today)
- Value per month: 16.33 h x 30 USD/h = 489.9 USD

Not included in this number: the time to build and look after the workflow, fixing runs that fail, and any speed-up of the steps that stay with people.

Steps with no time entered count as 0 minutes: A customer fills in the contact form on the website.

## How I would deliver it
1. Run the workflow on 5 to 10 real past examples with you and fix what does not match how you work.
2. Connect your accounts (email, sheets, apps) with your own logins inside n8n. I never need your passwords.
3. Turn it on with the AI steps in review mode; you approve each AI draft for the first weeks.
4. Hand over a short guide: what runs, where to see failed runs, how to switch it off.

## Next step
A 15-minute call to walk through one real example of this process together.
