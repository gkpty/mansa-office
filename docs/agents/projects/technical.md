# Elizabeth: how it is built

The agent is not built yet. What it needs before it starts is in [Platform](../../platform.md#what-each-agent-needs-before-it-starts), and when it is scheduled is on the [roadmap](../../roadmap.md).

## Odoo: the Mansa module

Her side of Odoo is built: the [Mansa module](../../modules/odoo/mansa_odoo.md) (`mansa_odoo`, in torus-odoo) runs the remodel projects, so Elizabeth reads and updates them through the JSON-2 API instead of pasted server actions.

| Elizabeth's job | Module call |
| --- | --- |
| Read every active project each morning | `project.project` `search_read` with `[["mansa_order_id", "!=", false], ["is_template", "=", false]]`, then `mansa_snapshot` on their ids |
| Status per project: on track, at risk or late | `health` in the snapshot |
| Tasks due, late, or ready to start | `late`, `ready`, `unscheduled` and `next_7_days` in the snapshot |
| Record the project manager's answers | `write` on `project.task`: `state`, dates, `mansa_vendor_id`, `user_ids`; `message_post` for notes and photos |
| Recalculate the end date after a change | `action_mansa_reschedule` |
| Set up a new project from a confirmed order | `sale.order` `action_mansa_create_project` |
| Reminders on late and unscheduled tasks | The module's daily follow-up activities; `mansa_followups` runs the check on demand |

Vendor invitations and purchase orders follow from her task writes, exactly as when a person edits the task. Writes go through her usual plan-then-approve step, like Pablo's.

## Still to build

- Her Odoo user (operations group) and API key.
- The daily loop in the agent service: read the snapshots, ask the project manager on WhatsApp, write the answers, report.
- The status report and recovery recommendations, from the snapshot and the task dependencies.
