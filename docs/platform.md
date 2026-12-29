# Platform

What every agent is built on: the WhatsApp office, the agent service, the Odoo module, and how agents hand work to each other.

## How it is built

WhatsApp is where people talk to the agents, a small agent service does the work, and Odoo holds every record.

**The team talks on WhatsApp, agents do the work, Odoo keeps the record**

```mermaid
flowchart TB
  team["The team, each in a one-to-one WhatsApp chat<br/>Logistics coordinator · Driver and helper · Saleswomen · Accountant and helper<br/>Architect and subcontractors · QC and procurement in Asia · Gabriel"]
  office["Agent office: one WhatsApp number, one agent per role<br/>Recognizes who is writing, routes to the agent for that role, logs every action<br/>Agents: Logistics, Sales, Accounting, Finance, Projects, Website<br/>Added later: marketing, purchasing, blog"]
  odoo["Odoo: the single record<br/>Sales, CRM, accounting, inventory, purchasing, projects<br/>Agent module: team directory, action log, approvals, KPIs"]
  tools["Other tools<br/>Bank statements, PowerTranz, Digifact<br/>PostHog, GitHub, Analytics, Drive, GPS"]
  team -->|"text, voice notes, photos"| office
  office -->|"plans, reminders, reports, approvals"| team
  office <-->|"reads and writes records"| odoo
  office <-->|"reads data, opens issues"| tools
```

The agent office is the only new piece. WhatsApp and Odoo are already where the team works.

### Four ways people use an agent

| Pattern | What happens | Example |
| --- | --- | --- |
| Capture | A person sends text, a voice note or a photo. The agent turns it into a draft Odoo record and asks for a yes. | A photo of a supplier invoice becomes a draft vendor bill |
| Ask | A person asks a question. The agent answers from Odoo with the figure and a link to the record. | "¿Qué entregas tengo mañana?" |
| Nudge | The agent writes first: the day's plan, a reminder, a step that was skipped. | "Falta validar el packing de un pedido de hoy" |
| Report | The agent sends a summary on a schedule and escalates exceptions to Gabriel. | The weekly accounting report; a delivery running late |

### What lives where

- **WhatsApp.** One new business number for the office, on the WhatsApp Business Platform. Each person chats with it one to one, and each agent signs its messages with its role.
- **Agent service.** A small server beside n8n. It receives each message, recognizes the sender by phone number, hands it to the agent for that role, and runs the scheduled jobs. Voice notes are transcribed and photos are read before the agent answers.
- **Odoo.** The record, and the place where approvals are kept. A small custom module adds a team directory (phone, role, agent, permissions), an action log linked to each record, an approval queue built on Odoo activities, and KPI dashboards such as OTIF. The agents share two Odoo users with limited access.
- **Other tools.** Connected only where Odoo has no data: bank statements, PowerTranz, Digifact, PostHog, GitHub, Google Analytics, Drive, GPS.

### Platform rules that shape the design

| Rule | Effect on the design |
| --- | --- |
| Free-form messages are allowed only for 24 hours after the person's last message. Outside that window only pre-approved templates can be sent ([Meta pricing](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing)). | Messages the agent starts, such as the morning plan or a reminder, are templates. About six cover it: plan, reminder, approval request, report ready, alert, question. Once the person answers, the chat is free-form. |
| Meta bills per delivered message, by category and recipient country. Messages from the person cost nothing, and the first 1,000 service replies per number each month are free ([Meta pricing](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing)). | With about ten people the cost is small. Templates sent outside the window are the billed part. |
| The Groups API is limited to Official Business Accounts, with at most 8 participants per group ([Meta Groups API](https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/)). | Agents work in one-to-one chats. The team's existing groups stay as they are. |
| Since January 15, 2026 the terms bar AI providers from offering a general-purpose assistant as their main service. Meta says businesses using AI to serve their own customers are not affected ([TechCrunch](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform)). | The agents only do Mansa's own work, which is the allowed side. Staff as recipients is not the standard case, so confirm it with a WhatsApp solution provider before building, and keep the channel layer replaceable. |
| Odoo's WhatsApp app works only with Business Platform accounts, not the WhatsApp Business app, and shows incoming messages in Discuss ([Odoo WhatsApp](https://www.odoo.com/documentation/19.0/applications/productivity/whatsapp.html)). | The office number connects straight to the agent service. The sales number that clients use stays on the WhatsApp Business app and joins through coexistence, as the sales agent's setup describes. |
| Odoo's built-in AI agents run on ChatGPT and Gemini models and act through topics and tools inside Odoo ([Odoo AI agents](https://www.odoo.com/documentation/19.0/applications/productivity/ai/agents.html)). | They suit questions asked inside Odoo. Reaching WhatsApp, the bank, PostHog and GitHub needs the outside agent service. |

### What stays with people

Agents prepare, remind, record and report. People keep four things: approving, reacting to surprises, relationships with clients and suppliers, and the physical work.

## The Odoo module

The module is the only door between the agents and Odoo. It is planned, not built, and it is separate from [`mansa_projects`](modules/odoo/mansa_projects.md), which holds Mansa's own business rules in Odoo (remodel projects, vendor work, CRM). Agents call methods of both. Every agent action enters through it, is checked against that agent's permissions, and leaves a log line on the record it touched.

**Every agent action passes through the module before it changes Odoo**

```mermaid
flowchart TD
  msg["A person writes on WhatsApp<br/>Text, voice note or photo to the office number"]
  svc["Agent service<br/>Looks up the sender and picks their agent"]
  ep["Module endpoint in Odoo<br/>Checks the agent token and its allowed actions<br/>Reads the autonomy level set for that action"]
  dec{"Needs approval?"}
  req["Approval request<br/>Sent on WhatsApp, kept as an Odoo activity"]
  own["The owner answers<br/>A button on WhatsApp or on the Odoo record"]
  run["Action runs in Odoo<br/>A draft record, an update or a named query"]
  log["Action log<br/>Agent, requester, action, record and result<br/>A note on the record, then the WhatsApp reply"]
  msg --> svc --> ep --> dec
  dec -->|no| run
  dec -->|yes| req --> own
  own -->|approved| run
  own -->|rejected| log
  run --> log
```

An action marked "Does it" runs at once. An action marked "Prepares" waits for its owner, then runs under the owner's own Odoo user.

### What it is made of

| Part | What it holds | How it is built in Odoo |
| --- | --- | --- |
| Agents | One record per agent: name, role, the Odoo user it writes as, its token, its human owner | A new model with a kanban view, which later becomes the office view |
| Team directory | One record per person: WhatsApp number, role, main agent, language, what they may approve | A new model linked to contacts, so people without an Odoo login are included |
| Action catalog | Every action an agent can ask for, the agents allowed to use it, and its autonomy level | A new model; each action maps to one Python method |
| Action log | Each call: agent, requester, action, record, result, time | A new model, plus a note in the chatter of the record |
| Approvals | Each pending decision: what will run, who decides, the answer and when | A new model shown as an Odoo activity on the record, with approve and reject buttons |
| Task queue | Handoffs between agents and ad hoc tasks from people | A new model with states: new, in progress, waiting, done |
| Fields on existing records | Delivery type, reschedule count, day-7 deadline, OTIF results, assembly minutes, project tag, verified bank account | Extra fields on transfers, sales orders, products and vendors |
| Dashboards | OTIF, open approvals, unmatched bank lines, quotation conversion | Standard pivot and graph views over the log and the new fields |
| WhatsApp on the record | The client conversation and two send buttons on contacts, opportunities and quotations | A new model for messages, shown as a tab, plus two buttons; the agent service writes to it |

### The three doors

- **In: actions.** The agent service calls one endpoint per action, such as "create draft vendor bill" or "mark delivery step done", with that agent's token. Agents never get free access to Odoo's data.
- **In: questions.** Reads go through named queries, such as "orders without invoice" or "deliveries for a date", so each agent sees only what its role needs.
- **Out: events.** Automation rules send a webhook to the agent service when something changes: a new draft bill, a transfer validated, a quotation confirmed, a task that slipped, an approval answered ([Odoo webhooks](https://www.odoo.com/documentation/saas-19.1/applications/studio/automated_actions/webhooks.html)). Scheduled actions send the time-based ones, such as the morning plan and the weekly payment day.

The handoff from one agent to another uses the same doors. The project agent saves a draft bill through an action, the automation rule fires, and the accounting agent wakes up.

### Odoo users

The agents need two Odoo users, not nine. The module checks each agent's own permissions, so the Odoo user only sets the outer limit of what a group of agents can touch.

| Odoo user | Agents that share it | Access in Odoo |
| --- | --- | --- |
| Agents, finance | Accounting, Finance | Invoicing and accounting drafts; read-only on sales and purchases |
| Agents, operations | Operations, Sales, Project management, Purchasing, Marketing | Sales, CRM, inventory, projects and purchases; no accounting |
| None | Website analyst, Blog writer | They work in PostHog, Analytics, GitHub and the site; stock and price checks use a named query |

- **Low rights are enough.** An approved action runs under the approver's own user, so neither agent user needs the right to post, confirm or validate.
- **One user is possible.** It is cheaper still, but a single leaked token or bug would then reach both the money and the operations.
- **Field staff need no login.** The driver, helper, handyman and subcontractors work through WhatsApp.
- **To confirm with Odoo.** Odoo's agreement counts each active account that can create or edit records ([subscription agreement](https://www.odoo.com/terms)). Ask how the newer "Light User" category treats employee records without a login. Until then the team directory stays on contacts, not on employee records.

## Handoffs between agents

Agents do not chat freely. Each writes its outputs to a shared record and the others read what they need, so every handoff can be audited.

| From | To | What is handed over | When |
| --- | --- | --- | --- |
| Accounting | Finance | Reconciled cash, receivables and payables | Daily |
| Accounting | Operations | Orders paid in full and cleared for delivery | Daily |
| Operations | Accounting | Delivered orders ready to invoice; returns received | Daily |
| Operations | Purchasing | Receiving discrepancies and damage photos | Per container |
| Operations | Finance | Delivery cost per order | Monthly |
| Purchasing | Finance | Order plan with payment dates | Weekly |
| Finance | Purchasing | Open-to-buy budget | Monthly |
| Finance | Marketing | Ad budget ceiling; list of stock with cash tied up | Monthly |
| Purchasing | Marketing | Arrivals calendar, slow movers, discontinue list | Weekly |
| Marketing | Purchasing | Campaign calendar, for demand uplift | Monthly |
| Marketing | Blog writer | Campaign themes | Monthly |
| Blog writer | Marketing | New articles and their social versions | Per article |
| Website analyst | Marketing | Landing page results, abandoned carts | Weekly |
| Website analyst | Blog writer | Search terms and pages that need content | Weekly |
| Website analyst | Purchasing | Products searched for that Mansa does not carry | Monthly |
| Project management | Operations | Dates when furniture and equipment must be on site | Daily |
| Operations | Project management | Delivery and installation confirmations | Daily |
| Purchasing | Project management | Arrival dates for equipment and made-to-order items | Weekly |
| Project management | Accounting | Projects handed over and ready for the final invoice | Per project |
| Project management | Finance | Forecast handover dates; quoted against actual cost | Weekly |
| Sales | Finance | Quotation conversion rate, average time to close, open pipeline | Weekly |
| Sales | Operations | New orders with their delivery type, standard or express | Daily |
| Operations | Sales | Late reports, delivery status, express prices | Daily |
| Accounting | Sales | Payments received per saleswoman, for commissions | Weekly |
| Project management | Accounting | Supplier invoices for project materials, as draft bills tagged with the project | Per item |
| Marketing | Sales | Promotion calendar: items, prices and dates | Per promotion |
| Purchasing | Sales | Arrivals, items back in stock, and slow movers to push | Weekly |
| Sales | Marketing | Lead source per client and the reasons quotations are lost | Weekly |

### Work no agent covers yet

- **Customer service.** Order status questions and post-delivery issues, today split between operations and the sales team.
- **People and admin.** Attendance, payroll inputs, contracts, hiring.
- **Chief of staff.** One morning brief that combines all nine agents and routes extracurricular tasks to the right one.

## What each agent needs before it starts

Each agent is blocked until these inputs exist. The bank feed and the GPS feed are the two that depend on outside providers.

| Agent | Inputs needed from you |
| --- | --- |
| Accounting | A way to get bank statements out automatically (which bank, which export format); PowerTranz settlement reports; Banco General's ACH file service activated, with its file layout; the external accountant's month-end checklist; a rule for how Panama and Miami books are kept apart |
| Finance | Fixed cost and payroll list; loan and lease schedules; target margin per category; minimum cash you want on hand |
| Operations | Skydata's webhook pointed at the agent service, and a Skydata API key limited to the calls the agent makes; a Google Maps Platform key for routing; crew roster and truck capacity; assembly time per product type; delivery zones and cutoff times; the rates for the express price calculator; a WhatsApp API number for customer messages |
| Marketing | Write access to the ad accounts; monthly budget; target cost per sale; brand rules for copy and imagery |
| Purchasing | Lead time and minimum per supplier; carton volume per SKU; target weeks of cover; which SKUs are core and must never run out |
| Blog writer | Your idea plan; the existing articles in both languages; the Spanish glossary; where drafts are stored on the site |
| Website analyst | PostHog installed on the site; read and branch access to the repository; Analytics and Search Console access |
| Project management | Each project manager's name and WhatsApp number; the project template with standard durations per task; the daily cutoff time for answers; who receives escalations |
| Sales | Follow-up rules, such as days between contacts; the list of reasons a quotation is lost; who approves discounts; the customer WhatsApp number connected through a solution provider; sample messages from each saleswoman for tone; the promotion calendar; the target profile for B2B projects; a Sales Navigator seat used by a person |

Open questions:

- [ ] Besides Banco General, does Mansa use other banks, and can each export a daily statement file?
- [ ] Is the ACH file upload already active on Mansa's Banco General account, and who are the signers?
- [ ] Does a file uploaded by the accountant wait for Gabriel's authorization, or must Gabriel upload it himself?
- [ ] Does Banco General offer a host-to-host or API channel for business payments?
- [ ] Which Isuzu model is the truck, and is its electrical system 12 V or 24 V?
- [ ] Should the agents cover Miami from the start or Panama only?
- [ ] Who besides you can approve agent actions, and for which agents?
- [ ] Should the project agent message subcontractors directly, or only through the architect?
- [ ] Will the office use one WhatsApp number for all agents, or one number per agent?
- [ ] From which moment do the 7 business days count, order confirmation or full payment, and do they apply only to items in stock?
- [ ] What applies after the second reschedule, and what are the delivery terms outside Panama City?
- [ ] Is the $1,000 OTIF incentive per month, and per person or shared by the team?
- [ ] Does the website checkout keep letting the customer pick a delivery date, or does that choice become the paid express option?
- [ ] Does the team use broadcast lists or WhatsApp for Windows on the customer number? Both stop working once the number is connected to the API.
- [ ] Who sends the first contact to B2B prospects: Gabriel, a saleswoman, or both?
- [ ] Do quotations and the website ask clients to agree to receive promotions?
- [ ] On the shared sales number, how does a new chat get its saleswoman: whoever answers first, or by turn?
- [ ] Are the waiting times right: 3 silent days before Diferido, and 7 silent days after the 30-day message before Lost?
- [ ] Which coexistence provider passes the five checks, and can the number move later without leaving the app?
