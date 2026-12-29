# The digital office

Gabriel Kardonski, Mansa Furniture. Started Dec 8, 2026.

Mansa's team gets an office of AI agents they reach on WhatsApp. Each agent helps one role do its job correctly and faster, and everything it learns or does is recorded in Odoo.

## What the digital office does

The digital office is a team of AI agents that works alongside Mansa's people. Each agent backs one role: it reminds, checks, prepares and records, so the person can spend the day on the work only a person can do.

Mansa is a small team where one person often covers a whole department. Much of that person's day goes to chasing updates, typing into Odoo and remembering what is pending. The agents take that load:

- **Nothing is forgotten.** Every step that has not been validated gets a reminder: a delivery, an invoice, a quotation follow-up, an inspection.
- **Odoo stays up to date.** A photo, a voice note or a short WhatsApp message becomes the right record in Odoo, with no new screens to learn.
- **Problems surface early.** Late deliveries, orders without invoice, projects behind schedule and cash gaps are reported while there is still time to act.
- **Everyone sees their numbers.** Each person gets the plan for the day and a clear measure of how the job is going, such as OTIF for logistics.
- **Gabriel stops being the relay.** Agents pass work to each other and bring him only decisions: approve, reject or choose.

People keep what needs judgment and presence: approving, handling surprises, relationships with clients and suppliers, and the physical work.

## The agents and their main jobs

**Six agents, one per role, with people keeping the decisions**

| Agent | Name | Main jobs |
| --- | --- | --- |
| Logistics | Christopher | Pick, pack and deliver reminders. Inspection photos and analysis. Late delivery reports. Daily tasks from sales and projects. OTIF score for the incentive |
| Sales | Pia | Quotation follow-up reminders. Finds new leads on LinkedIn and the web. Stock, delivery and express prices. Keeps the CRM funnel up to date. Unanswered chats and promises. Promo outreach to past quotes |
| Projects | Elizabeth | Calendar plan for each project. Schedules providers and trades. Inspection reminders and data. Reschedules when plans change. Client progress reports. Shopping lists and cost per project |
| Accounting | Kenya | Bank reconciliation. Expenses from invoice photos. Purchases without a bill. Orders without a fiscal invoice. Weekly report with feedback. Bank payments for approval |
| Finance | Finbert | Sales and cash projections. Quotation closing rate and time. Cash optimization advice. Cost review of subscriptions and ads. Insights for Gabriel |
| Website | Ariel | Reads Google Analytics and PostHog. Suggests website changes. Opens GitHub issues for the sprint. Gabriel approves, then merge |

All six work with Gabriel and the team on WhatsApp. People keep: approving, handling surprises, client and public relations, physical work.

The six agents from the mind map come first, each with the jobs that matter most. Marketing, purchasing and the blog writer join later, and the full task list for every agent is in its own section below.

## The team and their agents

Each person has one agent as their main contact on WhatsApp, and Gabriel reaches all of them.

| Person | Agent | The person sends | The agent sends back |
| --- | --- | --- | --- |
| Logistics coordinator | Operations (Logística) | Confirmation of each pick, pack and deliver step; inspection photos; incidents | The day's plan, reminders for steps not validated, late reports, the OTIF score |
| Driver and helper | Operations (Logística) | Arrival, delivery photos, the signed order, assembly time | The route with addresses and items, the delivery checklist |
| Two saleswomen | Sales | Client notes, quotation requests by text or voice, why a quotation was lost | Follow-up reminders with a drafted message, stock and delivery answers, express delivery prices, commission status |
| Saleswoman who also does marketing | Marketing, added later | Campaign ideas, content to schedule | Campaign results, slow stock to promote |
| Accountant and her helper | Accounting | Invoice photos, bank statement files, who paid an unidentified deposit | Orders without invoice, purchases without bill, bank matches to approve, the weekly report |
| Architect, as project manager | Project management (Proyectos) | Daily progress, site photos, changes, inspection results | The calendar plan, inspection reminders, reschedule options, the client progress report, shopping lists |
| Handyman and subcontractors | Project management, through the architect at first | Confirmed dates and finished work | Calendar invites and day-before reminders |
| QC and procurement, in Asia | Purchasing, added later | Inspection photos, production status, shipping documents | Inspection checklists, reorder proposals, order tracking |
| Gabriel | All of them, with Finance and Website directly | Expense photos, plans, approvals, ad hoc tasks | A morning brief, approval requests, cash projections, website proposals as GitHub issues |

The sketch covers six agents: logistics, sales, accounting, finance, projects and website. Those come first. Marketing, purchasing and the blog writer keep their plans below and join later.

## How to read this plan

Nine agents support Mansa's team, each with a mission, a task catalog, and a clear limit on what it can do without approval. Every task below carries a cadence and one of three autonomy levels.

| Autonomy | What the agent does | Example |
| --- | --- | --- |
| Does it | Reads, analyzes, drafts and reports by itself, and logs the result | Daily bank reconciliation report |
| Prepares | Builds the action and waits for a one-click approval | A draft purchase order, a paused ad campaign |
| Recommends | Explains what a person should do and never touches the system | Moving a client's delivery to tomorrow |

Cadence is one of: Live (triggered by an event), Daily, Weekly, Monthly, Quarterly, Per item, or On demand.

Rules every agent shares:

- **Two shared logins.** The agents share two Odoo users, one for finance and one for operations. Each agent keeps its own token and its own list of allowed actions in the module.
- **Code does the math.** Matching, forecasts, routes and reorder points run as code. The agent handles exceptions, explanations and recommendations.
- **Promotion by task.** Every task starts one level more restricted than shown here and moves up after several weeks of correct results.
- **Full log.** Every run records what the agent read, what it concluded and what it did.
- **One brief.** Each agent sends its person a daily or weekly brief on WhatsApp, and urgent items right away.
- **Memory.** Each agent keeps notes on your corrections and decisions, so the same mistake is not repeated.
- **Extracurricular tasks.** Any agent accepts ad hoc tasks by WhatsApp and works them with its own tools and permissions. If the task needs data it cannot reach, it says so.

## Build order

The build order lives in [the roadmap](roadmap.md) (`docs/roadmap.md`), also shown on the Roadmap page of the office app. Work is planned there as numbered sprints, and a sprint can span several agents and the platform. Purchasing goes first: Pablo's purchase order upload is sprints 1 to 6, with the platform pieces each sprint needs.

Code the office relies on but that lives in other repositories has its own pages: the [Asset SDK](modules/external/asset-sdk.md) for product photos and Drive, and Mansa's [Odoo modules](modules/odoo/index.md): the electronic invoice (Digifact) and the Mansa Projects module that runs remodel projects.
