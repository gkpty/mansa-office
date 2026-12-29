# Elizabeth: project management

Elizabeth keeps track of Mansa's projects in Odoo. She does three things:

1. **Tells you how every project is going.**
2. **Finds the sales orders that could become projects.**
3. **Turns a sales order into a project.**

She only changes Odoo when you press a button.

## How it works

```mermaid
flowchart LR
  a["A customer buys<br/>(sales order in Odoo)"] --> b["Elizabeth lists it<br/>as a potential project"]
  b --> c["You press<br/>Set up project"]
  c --> d["The project and its<br/>tasks are created in Odoo"]
  d --> e["Every morning Elizabeth<br/>reports how it is going"]
```

Open Elizabeth from the office and write to her in Spanish or English.

## 1. How are the projects going?

Write **estado**.

Elizabeth answers with one line per project, the late ones first:

- **On track**, **At risk** (tasks ready to start with no dates) or **Late** (tasks past their date)
- How many tasks are done
- When it will really finish, and when it was promised to the customer
- Which tasks are late and what comes this week

She also sends this every morning at 7:00 without being asked, in the chat and by email.

## 2. Which orders could become projects?

Write **órdenes**.

Elizabeth lists the sales orders from the last 90 days that don't have a project yet. Orders with products that need work on site (curtains, furniture, installation…) come first.

- **Confirmed** orders have a **Set up project** button.
- **Quotations** can only be previewed. Confirm them in Odoo first.

## 3. Turn an order into a project

Press **Set up project** on an order, or write its number (for example **S01400**).

Elizabeth shows what the project will look like:

- Which work is included, from what was sold
- How many tasks it has
- When it starts and ends, and whether that fits the days promised

If it looks right, press **Create the project**. Elizabeth replies with the link to the project in Odoo.

## What you do in Odoo

Before you create a project, check two things on the sales order:

- **Fecha de inicio**: the day work starts on site.
- **Duración (días)**: the days promised to the customer.

After Elizabeth creates the project:

- Put a **vendor** on each task done by a contractor. Odoo then drafts their purchase order.
- Assign the people on site.
- Confirm the purchase orders when they are right.

If a product needs work on site but no task appears for it, give its product category a **Task key** in Odoo.

## Also

- **Site updates.** Tell her what happened on site, with photos, and she proposes the task updates for you to approve.
- **Late projects.** Press **Recovery options** on a late project. She suggests ways to catch up and saves the one you pick as a note for the project manager. She never changes dates herself.

## If she says the module isn't installed

Elizabeth needs the **Mansa Projects** module in Odoo. If it isn't installed in the Odoo she is connected to, she says so instead of answering. Install the module there (see [Mansa Projects module](../../modules/odoo/mansa_projects.md)) and ask again.

## What comes next

What she will learn later, such as WhatsApp with the project manager, is on the [roadmap](../../roadmap.md#elizabeth-projects).
