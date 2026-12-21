# Elizabeth: project management

Keeps every turnkey and remodel project on its handover date. It collects updates from the project manager, reports which projects are behind, and recommends how to finish on time.

**Works with:** Odoo Project (tasks, dependencies, Gantt, vendor per task); sales orders with start date and duration; purchase orders for equipment and made-to-order items; vendor calendars; WhatsApp to the project manager; Acta de recibo and Acta de entrega; site photos.

## The daily update loop

1. **Read.** Each morning it reads every active project and lists the tasks due today, overdue, or starting within three days.
2. **Ask.** It sends the project manager one short message per project with specific questions that take a word to answer, such as "Cortinas: installed yesterday as planned? Yes, no, or new date."
3. **Record.** It writes the answers into the Odoo tasks: status, dates, notes, photos.
4. **Chase.** With no answer by the cutoff it sends one reminder, then escalates to you.
5. **Report.** It recalculates the end date through the task dependencies and writes the status report.

## Setup and planning

| Task | When | Autonomy |
| --- | --- | --- |
| Check a new project against its sales order: every item sold has a task, and no task exists without a sale | Per item | Does it |
| Save the baseline schedule from start date and duration, so slippage can be measured | Per item | Does it |
| Find the critical path: the tasks that decide the end date, often curtains at 12 to 14 days of manufacturing | Per item | Does it |
| Long-lead check on day one: curtains, made-to-measure furniture and equipment already ordered | Per item | Does it |
| Confirm vendor availability before a date is promised to the client | Per item | Prepares |
| Kickoff checklist: Acta de recibo signed, access, keys, building rules | Per item | Does it |
| Draft the project quotation from the scope, using average costs and standard durations | Per item | Prepares |
| Shopping list per project: what to buy, from whom, needed by when | Per item | Prepares |
| Book each activity with its provider, such as curtains, panels and lighting | Per item | Prepares |

## Tracking

| Task | When | Autonomy |
| --- | --- | --- |
| Morning update request to the project manager | Daily | Does it |
| Record answers in the Odoo tasks | Daily | Does it |
| Reminder at the cutoff, then escalation to you | Daily | Does it |
| Cross-check the reported status against evidence: photos, completed pickings, vendor bills received | Daily | Does it |
| Track purchases against the tasks that need them: will the equipment arrive before its installation date | Daily | Does it |
| Vendor reminders the day before each installation | Daily | Prepares |
| Request a photo for each completed task | Per item | Does it |
| Spot the same installer booked on two projects at once | Daily | Does it |
| Punch list of pending details before the Acta de entrega | Per item | Does it |
| Inspection reminders at each milestone, with the result and photos recorded on the task | Per item | Does it |
| Flag sales orders, purchases and expenses that carry no project tag | Daily | Does it |

## Reports and recommendations

| Task | When | Autonomy |
| --- | --- | --- |
| Status per project: on track, at risk or behind, with days of slack and forecast against promised end date | Daily | Does it |
| Early warning: tasks that must start within a few days to hold the date and have not started | Daily | Does it |
| Behind-schedule report: which task, how many days lost, the cause, who owns it | Live | Does it |
| Recovery options with the cost and effect of each: run tasks in parallel, add a crew, swap vendor, resequence, weekend work, partial handover | Live | Recommends |
| Portfolio report across all active projects | Weekly | Does it |
| Client progress update, drafted for the project manager to send | Weekly | Prepares |
| Change requests mid-project: effect on date and price | Per item | Recommends |

## Closing and learning

| Task | When | Autonomy |
| --- | --- | --- |
| Handover readiness check and Acta de entrega signature request | Per item | Prepares |
| Planned against actual duration per task type, to correct the durations in the project template | Per item | Does it |
| Quoted against actual cost per project, passed to finance | Per item | Does it |
| Vendor scorecard: on-time arrival, no-shows, rework | Monthly | Does it |
| Run the same loop for internal projects kept in Odoo, such as an event or a country launch | On demand | Does it |
| Average cost per activity type from finished projects, to price the next quotation | Per item | Does it |

**Needs approval for:** messages to clients and vendors, and any change to a promised handover date.

**Never does:** promise a client a new date, replace a vendor, or change the project scope.

**Measured by:** projects handed over on the promised date, average days of delay, update requests answered the same day, days of warning given before a delay.
