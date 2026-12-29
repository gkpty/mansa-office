# Mansa Projects module

`mansa_projects` keeps all of Mansa's own Odoo behaviour in one module: remodel projects, vendor work, CRM rules and showroom transfers. It replaces the manual setup in the **odoo-config** repository: Studio fields, server actions pasted into Odoo, and automation rules. That setup worked, but it lived in the database, where nobody could review, test or version it. The module is code in `torus-odoo/mansa_projects`, with tests, so every change goes through a pull request.

It is also what Elizabeth, the [projects agent](../../agents/projects/guide.md), works through: one method gives her the state of every project, and the module keeps the follow-up activities up to date.

| | |
| --- | --- |
| Technical name | `mansa_projects` (plus `mansa_projects_whatsapp`) |
| Version | 19.0.1.0.0 (Odoo 19) |
| Depends on | `sale_project`, `sale_crm`, `purchase`, `calendar`, `stock` |
| Uses when installed | Project Enterprise (Gantt start dates), Field Service (worksheets), Sign (acta de entrega), WhatsApp |
| Code | `gkpty/torus-odoo`, folders `mansa_projects` and `mansa_projects_whatsapp` |

## What it does

### Remodel projects from a sales order

On a quotation or sales order, **Crear proyecto de remodelación** builds the project:

1. **Copies the template** project *PLANTILLA – Remodelación llave en mano*, with its tasks, subtasks and dependencies.
2. **Keeps only what was sold.** Each product carries a *task key*, its own or its category's (such as `cortinas` or `mobiliario_mansa`). A task branch whose keys match nothing on the order is removed. When a removed task sat in the middle of a chain, the tasks after it wait for whatever it waited for, so the chain stays connected. Tasks without a key (the actas, inspection, cleaning) are always kept.
3. **Lists the products** each branch covers in its description, and links the branch to the order's service line.
4. **Schedules every task** from the order's *Fecha de inicio*. On-site work, from the acta de recibo onwards, starts as soon as the work before it is done. Buying and manufacturing before the keys are handed over runs just in time, finishing when the on-site work needs it. Each task's duration comes from its *Duration (days)*: under one day counts in 8-hour days, from 08:00 Panamá time. If the plan is longer than the order's *Duración*, the order gets a warning in its chatter.
5. **Puts the worksheet templates** on the acta de recibo and final checklist tasks, when Field Service is installed.

Running it twice on the same order is refused. **Reprogramar** on the project recalculates the dates of every open task after the start date changes.

### Vendor work

- **A draft purchase order** is created when a task gets a *Vendor*, for the task's service product. If the vendor changes while the order is still a draft, the order follows. If the order is already confirmed, the task explains how to redo it instead.
- **A calendar invitation** goes to the vendor (and the task's assignees) once the task has a vendor and a start date, at the apartment address. Odoo emails the invitation, every change of date or attendees, and the cancellation when the task is cancelled. Edits that change nothing the vendor sees send nothing.

### Actas

- **Acta de entrega.** Moving the *Acta de entrega* task to *En curso*, or pressing **Enviar acta de entrega** on it, creates the Sign request from the Sign template named *Acta de entrega*. The customer and Mansa are the signers, and the client's name, unit, quotation, date and key count are filled in. If someone has no email, the task says so and nothing is sent. Needs the Sign app.
- **Acta de recibo and Checklist final** are Field Service worksheets. Their templates stay in the database (Field Service → Configuration → Worksheet Templates), and the module assigns them to the right tasks.

### Follow-ups

Every morning (11:00 UTC, 06:00 in Panamá) the module checks each remodel project and keeps one activity, *Seguimiento de remodelación*, on each task that is:

- **Tarea atrasada:** past its deadline and not done.
- **Lista para programar:** everything before it is done, but it has no dates.

The activity goes to the task's assignee, or else the project manager, or else the order's salesperson. When the reason goes away (the task is done or gets dates), the module marks the activity done itself. The project form shows the result as **On track**, **At risk** (unscheduled work is ready) or **Late**.

### CRM

- A quotation with a *Designer* gets the tag *With Designer*.
- A new quotation moves the customer's open opportunity, if it is still before *Proposal*, into Proposal, and links the two.
- **Crear oportunidad** (Action menu on quotations) creates an opportunity in Proposal for quotations that have none. Its priority comes from the amount: over 5,000 three stars, 2,000 two, 800 one.

### Showroom transfers

An internal operation type marked **Always to order (MTO)** makes every new move ask the warehouse for the goods (pick, pack, transfer to the showroom) instead of taking stock at the destination. The install marks the internal types with "showroom" in their name. The route itself stays in the database, as set up in odoo-config.

### WhatsApp

`mansa_projects_whatsapp` installs itself when both `mansa_projects` and the WhatsApp app are present:

- An incoming message from an unknown number opens an opportunity tagged *WhatsApp*, in the first stage and unassigned. A message from a known number is posted on its latest opportunity.
- A message that asks about a price, cost, quotation or information moves an opportunity in the first stage to *Possible*.
- The first person to reply is assigned to an unassigned opportunity.

## Install

Install on staging first. The install takes over data and turns off old rules, so check the result there before production.

**What production has today** (read from a fresh staging copy on Dec 21, 2026):

- **Projects.** The odoo-config project setup was never applied: there is no template and no project Studio fields. The install builds the template from `data/remodel_template.json`, and the projects start clean.
- **Apps.** Project Enterprise, Documents and WhatsApp are installed. Field Service and Sign are not: install them before relying on the worksheets and the acta de entrega. Until then those two steps say what is missing and skip.
- **Showroom.** No showroom operation type exists yet. Create it and its route as described in odoo-config, then tick **Always to order (MTO)** on it.
- **CRM.** This part is live: the designer fields, the WhatsApp message fields, the *With Designer* and *WhatsApp* tags, and the *Possible* and *Proposal* stages. The install copies these fields and retires their old rules.
- **Task keys.** No category has a task key yet. Before the first project, fill *Task key* on the product categories. `mansa_remodelation_categories.csv` in odoo-config has the column ready to import.

1. Merge the `mansa-odoo-module` branch into `staging`, and wait for Odoo.sh to build it.
2. In staging: **Apps → Update Apps List**, search *Mansa*, **Activate**. WhatsApp's part installs with it.
3. The install then:
   - copies each Studio field's values into the module's field (below), without overwriting anything already set;
   - adopts the existing template project, or builds it from `data/remodel_template.json` when there is none;
   - marks the acta and checklist tasks, and the showroom operation types;
   - archives the automation rules and removes the Action-menu entries of the old pasted scripts, so nothing runs twice. Nothing is deleted.
4. Read what it did: **Settings → Technical → System Parameters**, key `mansa_projects.install_report`. It lists each field copied with the number of rows, the template (adopted or built), and every rule it turned off.
5. Check with a real order (the checklist below), then repeat on production.
6. When production has run for a while without problems, delete the old Studio fields (Studio → the field → Remove) and the archived rules. The module never uses them.

### Fields that replace Studio fields

| Model | Studio field | Module field |
| --- | --- | --- |
| Product category | `x_studio_task_key` | `mansa_task_key` (Task key) |
| Product | `x_studio_task_key` | `mansa_task_key` |
| Task | `x_studio_task_key` | `mansa_task_key` |
| Task | `x_studio_duracion_dias` | `mansa_duration_days` (Duration, days) |
| Task | `x_studio_vendor_id` | `mansa_vendor_id` (Vendor) |
| Task | `x_studio_purchase_order_id` | `mansa_purchase_id` (Vendor purchase order) |
| Task | `x_studio_calendar_event_id` | `mansa_event_id` (Vendor event) |
| Task | (by name) | `mansa_role` (acta de recibo, checklist, acta de entrega) |
| Project | `x_studio_apartment_address` | `mansa_address` (Apartment address) |
| Project | (by name) | `mansa_order_id` (Remodel order) |
| Sales order | `x_studio_fecha_inicio` | `mansa_start_date` (Fecha de inicio) |
| Sales order | `x_studio_duracion` | `mansa_target_days` (Duración, días) |
| Sales order | `x_studio_designer_1` | `mansa_designer_id` (Designer) |
| Opportunity | `x_studio_designer` | `mansa_designer_id` (Designer) |
| WhatsApp message | `x_lead_id`, `x_contact_id` | `mansa_lead_id`, `mansa_partner_id` |

Existing projects are not linked to their orders automatically, because the old scripts linked them only by name. To bring an existing project under follow-ups, set its *Remodel order* on the project's Remodelación tab.

### What replaces the old rules

| odoo-config | Module |
| --- | --- |
| Server action *Create Remodelation Project* | Button **Crear proyecto de remodelación** on the order |
| *Create Installation Service PO* | Setting a task's vendor |
| *Send / Update / Cancel Vendor Calendar invitation* | Saving a task's dates, vendor, assignees or state |
| *Acta de entrega de remodelacion* | Task stage *En curso*, or the button |
| *Add With Designer Tag to Quotation* | Saving a quotation's designer |
| Move opportunity to Proposal on quotation | Creating a quotation |
| Create opportunity from quotation | **Crear oportunidad** in the Action menu |
| *Showroom transfer moves are MTO* | **Always to order (MTO)** on the operation type |
| WhatsApp rules (3) | `mansa_projects_whatsapp` |
| Worksheet field generators | Not needed: the worksheet templates already exist in the database |

### Staging checklist

- [ ] The install report lists the fields copied, with row counts that look right, and the old rules turned off.
- [ ] Product categories show their *Task key*, and the template project still has its tasks and dependencies.
- [ ] An order with curtains and Mansa furniture and a start date: **Crear proyecto de remodelación** keeps the Cortinas and Mobiliario Mansa branches and the backbone, and drops the rest. Every task has dates.
- [ ] A vendor on a task: a draft purchase order appears. With a start date, an invitation reaches the vendor's email.
- [ ] Moving a task's dates sends one update. Cancelling the task sends the cancellation.
- [ ] The Acta de entrega task moved to *En curso* creates the Sign request, filled in.
- [ ] The next morning, late tasks carry a *Seguimiento de remodelación* activity.
- [ ] A quotation for a customer with an opportunity in New moves it to Proposal.
- [ ] A WhatsApp message from a new number opens a tagged opportunity.
- [ ] A transfer to the showroom creates pick, pack and transfer steps in the warehouse.

## For Elizabeth: the API

Elizabeth reads and writes Odoo through the JSON-2 API with her own API key, like Pablo. The module gives her:

| Call | What it does |
| --- | --- |
| `project.project` `search_read` with `[["is_template", "=", false], ["last_update_status", "!=", "done"]]` | The active projects. Remodel projects have `mansa_order_id`; the snapshot works for any project, with no promised end when it has no order |
| `sale.order` `mansa_potential_projects` (limit=15, days=90) | Recent quotations and confirmed orders with no project: id, name, customer, state, confirmed, amount, currency, date, start, and how many products need work on site. Those with such products first |
| `project.project` `mansa_snapshot` (ids) | Per project: order, customer, address, start, end, target days, health, progress (done of total), and lists of late, ready, unscheduled and next-7-days tasks, each with dates, vendor, assignees and purchase order, plus the open activities. Also `promised_end`, `forecast_end`, `slip_days` and `critical`: the forecast from today through the task dependencies, and the chain of tasks that decides it |
| `project.project` `mansa_followups` (ids) | Runs the follow-up check now. Returns how many activities it opened and closed |
| `project.project` `action_mansa_reschedule` (ids) | Recalculates the dates from the order's start date |
| `sale.order` `action_mansa_create_project` (id) | Creates the project for an order |
| `sale.order` `mansa_preview_project` (id) | What the project would be, without creating it: work kept and left out, products with no task, task count, days on site against the target, end date |
| `project.project` `mansa_apply_updates` (id, updates) | Writes a batch of task updates in one transaction, all or nothing: `state` (`done` or `in_progress`), `date_deadline`, `planned_date_begin`, and a note with photos (base64) on the task |
| `project.project` `mansa_record_decision` (id, summary, details) | Posts a note on the project and schedules a to-do for its manager |

To record the project manager's answers she uses Odoo's standard methods on `project.task`:

- `write`: `state` (`1_done`, `01_in_progress`, `1_canceled`), `date_deadline`, `planned_date_begin`, `mansa_vendor_id`, `user_ids`. Writing these triggers the same purchase orders and invitations as a person editing the task.
- `message_post` for notes and photos.
- `activity_schedule` and `action_feedback` on `mail.activity` for her own reminders.

`mansa_snapshot` returns plain data and changes nothing, so she can call it as often as she needs. Her writes follow the same rule as Pablo's: plan, then write on approval, as described in [Platform](../../platform.md). What she does with this is on her [technical page](../../agents/projects/technical.md).

## Maintaining it

| To change | Where |
| --- | --- |
| Which work a product needs | The *Task key* on its category or product, in Odoo. No code |
| The template's tasks, durations, default vendors and dependencies | The template project, in Odoo. No code. `data/remodel_template.json` only builds the template in an empty database |
| The schedule and forecast rules (working hours, just in time, on site) | `models/schedule.py`, used by `_mansa_schedule` and `_mansa_forecast` |
| What triggers invitations and purchase orders | `models/project_task.py`, `write` |
| The follow-up activities | `FOLLOWUP` and `mansa_followups` in `models/project_project.py` |
| The CRM rules | `models/sale_order.py` |
| What the install takes over | `hooks.py` |

Every change: a test in `tests/test_mansa.py`, a version bump in `__manifest__.py`, a pull request to `staging`, then to `master`. See [Odoo modules](index.md).

## Open decisions

These come from the odoo-config build spec and still keep the old behaviour:

- **Invitation timing.** Vendors are invited as soon as a task has a vendor and a start date, so a new project invites the template's default vendors at once, with dates that may still move. The alternative is to invite only once everything before the task is done.
- **A vendor declines.** Today nothing happens beyond the event's status. It could move the task back to *Por programar* and notify the project manager.
- **One task per furniture line** instead of one per type (Mansa or made to measure).
