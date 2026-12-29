# Elizabeth: how it is built

Elizabeth is a conversation in the agent service, like Pablo's, over the [Mansa Projects module](../../modules/odoo/mansa_projects.md) in Odoo. The rule is the same: Claude reads, code decides. Claude turns the project manager's words into task updates and drafts recovery options; the schedule, the forecast and every write are plain code, and each write waits for a button press.

## The pieces

| Piece | Where | What it does |
| --- | --- | --- |
| Conversation | `service/src/mansa_agents/projects/chat.py` | Routes each message and button, keeps the cards and the conversation state |
| Odoo calls | `projects/odoo_projects.py` | Reads snapshots and orders, previews and creates projects, applies updates, records decisions |
| Status | `projects/status.py` | The status card and the plain-text summary used for the email |
| Claude calls | `claude/projects.py` | `read_updates` and `recovery_options`, both with structured output |
| Morning status | `main.py`, `send_project_status` | Posts the status once a day |
| Cards | `components/ConversationChat.tsx` | `project_status`, `project_orders`, `task_updates`, `project_preview`, `recovery_options` |
| Odoo side | torus-odoo, `mansa_projects/models/project_project.py`, `sale_order.py`, `schedule.py` | Snapshot, forecast, preview, the write methods |

## How a message is routed

Every turn first checks, once, that Odoo has `mansa_projects` installed (`require_module`, a read on `ir.module.module`). Without it Elizabeth answers that the module is missing and calls nothing else; the morning status is skipped with a log line.

`on_text` in `chat.py` then decides without Claude:

1. An order number (`S` and four or more digits) → `mansa_preview_project`, shown as a `project_preview` card.
2. Order words (`órdenes`, `potencial`, `nuevo proyecto`, `orders`…) → `mansa_potential_projects`, shown as a `project_orders` card. Its **Set up project** button sends `preview_order` with the order name.
3. Short status words (`estado`, `cómo vamos`, `status`…) → snapshots of every active project (not a template, last update not *done*), worst first, shown as a `project_status` card.
4. Anything else → `read_updates`.

Photos sent with a message are optimised and kept in `state["photos"]` until an update uses them.

## Reading updates

`read_updates` gets the message, the open tasks of every active project (late, ready, next 7 days and on the critical chain, deduplicated by `open_tasks`), the photo names and today's date. It returns, for each update, the project and task ids, the new state (`done` or `in_progress`), a new end date, a note, the photos and the quote it comes from, plus questions for what it could not place. Code then drops any update whose task id is not in the list it was given, so Claude cannot touch a task it was not shown.

The card keeps the updates in `state["updates"]`. `confirm_updates` with the ticked ids groups them by project and calls `mansa_apply_updates` once per project; Odoo applies a project's updates all or nothing. A date becomes the task's `date_deadline` at 18:00 Panamá.

## New projects

`mansa_potential_projects` lists the quotations and confirmed orders of the last 90 days with no project: those with products that have a task key first, then confirmed before quotations, newest first, 15 at most.

`confirm_project` calls `action_mansa_create_project` on the order kept in `state["preview"]`. Only a confirmed order can become a project: for a quotation the preview card stays closed and the action is refused. The preview and the creation share the same pruning and schedule code in Odoo (`schedule.pruned`, `schedule.plan`), and a module test checks they agree.

## Delays and recovery options

Lateness is computed in Odoo, not by Claude. `_mansa_forecast` walks the task graph from today: a done task ended when it ended, an open one starts at the latest of today, its planned start and the end of what it waits for, and a deadline still ahead (a date the vendor gave) is the earliest it ends. The snapshot returns `promised_end` (order start plus target days), `forecast_end`, `slip_days` and the `critical` chain.

`recovery` sends one project's snapshot to `recovery_options`, which returns the cause and two to four options with days saved, cost and risk, in Spanish. `choose_option` calls `mansa_record_decision`: a note on the project and a to-do for its manager. No date changes.

## Morning status

`_status_forever` checks every 15 minutes. From `PROJECTS_STATUS_HOUR` in Panamá, once a day (`state["status_sent"]`), it posts "Good morning" with the status card in Elizabeth's latest conversation, starting one if there is none, and emails the summary to `PROJECTS_EMAIL_TO`, or to the usual recipient when that is empty.

## Settings

| Setting | Default | What |
| --- | --- | --- |
| `PROJECTS_STATUS_HOUR` | `7` | Hour in Panamá for the morning status |
| `PROJECTS_EMAIL_TO` | empty | Who gets the morning email; empty sends to the usual recipient |

She uses the service's Odoo connection and Claude model. Her own Odoo user and API key are still to do.

## Tests

- `service/tests/test_projects.py`: the missing-module message, potential projects then set up, the status card and text, a site update confirmed then written, a project from an order, recovery options recorded and nothing applied, the morning status sent once a day. Odoo and Claude are fakes.
- `mansa_projects/tests/test_mansa.py` in torus-odoo: potential projects, the health of a project with no order, preview against creation, the forecast of a late project, `mansa_apply_updates`, `mansa_record_decision`, and the schedule functions.

## Still to build

- Her Odoo user (operations group) and API key.
- WhatsApp to the project manager, reminders at the cutoff and escalation.
- The rest of the job, in the order of the [roadmap](../../roadmap.md#elizabeth-projects).
