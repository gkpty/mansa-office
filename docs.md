# Digital Mansa: plan for each AI agent

Gabriel Kardonski, Mansa Furniture. Started Dec 8, 2026.

Exported on Dec 15, 2026 from the Claude Doc at <https://claude.ai/artifact/TVe9KvnJp7Pz2HpZ9gxHc5>.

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

The module is the only door between the agents and Odoo. Every agent action enters through it, is checked against that agent's permissions, and leaves a log line on the record it touched.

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

## Build order

Each step adds one agent on top of a foundation that is built once.

1. **Foundation.** The office WhatsApp number, the agent service, the Odoo module (directory, log, approvals), and the first templates approved by Meta. Tested with Gabriel alone.
2. **Accounting capture and checks.** Invoice photos into draft bills, orders without invoice, purchases without bill, the weekly report. It is the lowest-risk way to prove the capture pattern.
3. **Logistics.** The delivery policy and express price calculator in Odoo, the day plan, step reminders, inspection photos, then the OTIF score. Measure OTIF for a month before paying the incentive on it.
4. **Sales.** The CRM funnel kept current by the agent, coexistence on the sales number, follow-ups and conversion figures.
5. **Projects.** The daily update loop, inspection reminders, the client progress report, costs by project tag.
6. **Finance.** Projections from active quotations and the closing rate, and the cost review. It needs accounting and sales running first.
7. **Website.** PostHog findings turned into GitHub issues.
8. **Later.** Marketing, purchasing, the blog writer, and the office view that shows the agents as people.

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

## Accounting agent

Keeps Odoo's books complete and matched to the bank, and reports every day what does not add up.

**Works with:** Odoo Sales, Invoicing, Accounting and Inventory valuation; bank statements; PowerTranz settlement reports; Digifact; vendor bills and receipts arriving by WhatsApp photo, email or Drive; the sales commission scheme.

### Order to cash

| Task | When | Autonomy |
| --- | --- | --- |
| Check every confirmed sales order has an invoice; flag delivered but not invoiced, and invoiced but not delivered | Daily | Does it |
| Check every invoice has its Digifact fiscal invoice and that totals match | Daily | Does it |
| Match bank deposits, transfers and card settlements to Odoo payments | Daily | Does it (proposes), Prepares (registers) |
| Reconcile PowerTranz: each ecommerce charge against the Odoo payment, the settlement deposit and the gateway fee | Daily | Does it |
| Check ecommerce orders and invoices carry the price the customer actually paid | Daily | Does it |
| Track abonos: orders with a deposit, balance due, and whether the balance is paid before delivery | Daily | Does it |
| Identify unknown deposits and ask the sales team who paid | Daily | Does it |
| Receivables aging, with collection reminders drafted for the sales team to send | Weekly | Prepares |
| Check every return has its credit note, refund and stock return | Weekly | Does it |

### Procure to pay

| Task | When | Autonomy |
| --- | --- | --- |
| Read vendor bills and expense receipts from a WhatsApp photo, email or Drive and create the draft in Odoo | Daily | Prepares |
| Three-way match: purchase order, receipt and bill | Per item | Does it |
| Detect duplicate bills and unusual amounts | Daily | Does it |
| Build the weekly payment batch for external providers, with its Banco General ACH file | Weekly | Prepares |
| Track supplier advances on import orders: paid, shipped, balance pending | Weekly | Does it |
| Check freight, duty and customs costs are assigned to each shipment as landed cost | Per item | Prepares |
| Compare contractor installation bills with the amount charged to the client on each remodel | Weekly | Does it |
| Flag goods and services received with no vendor bill | Weekly | Does it |

### Bank and cash

| Task | When | Autonomy |
| --- | --- | --- |
| Full reconciliation of each bank account | Daily | Does it (proposes), Prepares (posts) |
| Code bank fees, card commissions and interest | Monthly | Prepares |
| Compare cash sales and petty cash counts with Odoo | Weekly | Does it |
| Reconcile company card statements and chase missing receipts | Monthly | Does it |

### Month-end and compliance

| Task | When | Autonomy |
| --- | --- | --- |
| Run the month-end checklist: accruals, prepaid expenses, depreciation, cutoff | Monthly | Prepares |
| ITBMS working papers for the external accountant: sales tax and purchase tax per period | Monthly | Does it |
| Compare inventory valuation with the general ledger | Monthly | Does it |
| Calculate sales commissions under the scheme: $50,000 team minimum, 3% and 5% rates, net of ITBMS, returns deducted | Monthly | Prepares |
| Data hygiene: duplicate contacts, missing RUC, wrong tax on a line, wrong journal | Weekly | Does it (flags), Prepares (fixes) |
| Assemble document packs for the accountant or an audit | On demand | Does it |
| Weekly report to the accountant and to Gabriel: what was matched, what is missing, what needs a decision, with her feedback recorded | Weekly | Does it |

### Bank payments

The agent prepares supplier payments for Banco General and asks Gabriel to approve them. It never logs in to the bank: it builds the payment file, a person uploads it, and Gabriel authorizes it with his token.

| Step | Who | What happens | Triggered by |
| --- | --- | --- | --- |
| 1 | Architect | Sends photos of the supplier invoices on WhatsApp | The purchase |
| 2 | Project agent | Reads each invoice, tags the project, and saves a draft vendor bill in Odoo with the photo attached | The WhatsApp message |
| 3 | Accounting agent | Runs the checks below and adds the bill to the next payment batch | The new draft bill in Odoo |
| 4 | Accounting agent | Builds the Banco General ACH file and sends Gabriel and the accountant a summary: payees, amounts, projects, total | The weekly payment day, or a bill marked urgent |
| 5 | Accountant | Uploads the file in Banca en Línea Comercial | The summary message |
| 6 | Gabriel | Authorizes the upload with his token or from the bank app | The pending authorization at the bank |
| 7 | Accounting agent | Matches the bank statement, registers the payments in Odoo, and tells the architect the suppliers are paid | The next bank statement |

Banco General's Banca en Línea Comercial accepts a comma-separated ACH file of up to 5,000 payments, once the bank has activated the service and set up the company's template ([ACH file guide](https://www.bgeneral.com/wp-content/uploads/2024/12/guia_de_uso_archivo_ACH.pdf)). Its 2018 manual describes users who can only create payments, and signers who approve ([manual](https://www.bgeneral.com/wp-content/uploads/2018/04/Folleto-Manual_de_Banca_en_Linea_Comercial_Avanzada-0717.pdf)). Confirm with the bank that a file uploaded by a non-signer waits for the signer. If it does not, Gabriel uploads and authorizes in one step.

Rules for this flow:

- **No bank login for agents.** No agent holds a bank user, password or token. Anthropic advises against using Claude in Chrome to manage financial accounts ([safety guide](https://support.claude.com/en/articles/12902428-use-claude-in-chrome-safely)), and an invoice is outside content that can carry a false account number.
- **Payee details from Odoo only.** The bank account of each payee comes from the vendor record, never from the invoice.
- **New or changed accounts are held.** A new vendor, or one whose bank account changed, waits until a person confirms the account by phone.
- **No double payment.** A bill with the same vendor, invoice number and amount as a paid one is blocked.
- **Every bill has a reason.** It must match a purchase order or a project budget line, and stay inside it.
- **WhatsApp is not the approval.** A yes on WhatsApp only releases the file. The token at the bank is the approval.

**Needs approval for:** registering payments, posting entries, credit notes, every payment batch.

**Never does:** log in to the bank, authorize or release a payment, emit fiscal invoices, delete entries.

**Measured by:** bank lines unmatched after 3 days, orders without invoice, days to close the month, errors found by the external accountant.

## Finance agent

Forecasts how much cash Mansa will have each week for the next 13 weeks, and recommends what to do to have more. Finance is advisory: it executes nothing in any system.

**Works with:** the accounting agent's reconciled data; the purchasing agent's order plan; payroll and fixed costs; open quotations and orders with balance due; the marketing budget; loan and lease schedules.

### Cash

| Task | When | Autonomy |
| --- | --- | --- |
| Cash position across all accounts | Daily | Does it |
| Rolling 13-week cashflow forecast: customer balances due, deposits, supplier payments, payroll, rent, taxes, ads | Weekly | Does it |
| Forecast against actual, with the reason for each miss | Weekly | Does it |
| Low-cash alert naming the week and the cause | Live | Does it |
| Scenarios: a container delayed, a slow month, an order brought forward, a new hire | On demand | Does it |
| Which supplier payments to schedule in which week | Weekly | Recommends |
| Sales projection: active quotations multiplied by the closing rate, set against current sales | Weekly | Does it |

### Working capital

| Task | When | Autonomy |
| --- | --- | --- |
| Cash conversion cycle: days of inventory, days receivable, days payable | Monthly | Does it |
| Cash tied up in stock with no sales in 90 and 180 days, passed to marketing as a clearance list | Monthly | Does it |
| Open-to-buy: how much purchasing can commit each month | Monthly | Recommends |
| Ad budget ceiling for marketing, based on cash and margin | Monthly | Recommends |
| Check customer deposits cover the cost of made-to-order purchases | Monthly | Does it |
| Supplier terms review: who takes 100% in advance, where a deposit and balance split is worth negotiating | Quarterly | Recommends |
| Size a credit line or other financing against the forecast | On demand | Recommends |

### Profitability

| Task | When | Autonomy |
| --- | --- | --- |
| Monthly profit and loss pack with plain-language commentary | Monthly | Does it |
| Margin by product, category, supplier and channel (showroom, ecommerce, projects, Miami), using landed cost | Monthly | Does it |
| Turnkey project profitability: quoted against actual cost per project | Per item | Does it |
| Promotion impact for drops and seasonal sales: margin given up against sales gained | Per item | Does it |
| Pricing review: products whose landed cost rose or whose margin fell below target | Monthly | Recommends |
| Delivery cost per order: fuel, crew, truck | Monthly | Does it |
| Profitability of service lines: remodeling spread, moving, cleaning | Monthly | Does it |
| Break-even tracking: fixed costs against gross margin, month to date | Weekly | Does it |

### Planning

| Task | When | Autonomy |
| --- | --- | --- |
| Annual budget draft and monthly budget against actual | Monthly | Does it (drafts), you set it |
| Cost review with recommendations: subscriptions, salaries, marketing spend, hosting, any line growing faster than sales | Monthly | Does it |
| Launch model for a new country: cost to enter and payback period | On demand | Does it |
| Investment cases: a second truck, a hire, a showroom change | On demand | Does it |
| KPI scorecard for the partners | Monthly | Does it |

**Needs approval for:** budgets and ceilings, which bind the other agents only once approved.

**Never does:** post, pay or change anything in Odoo or the bank.

**Measured by:** forecast accuracy four weeks out, number of cash surprises, trend of the cash conversion cycle.

## Operations agent

Gets every order delivered on the promised day in good condition, and warns early when that will not happen.

**Works with:** Odoo pickings and scheduled dates for Bodega Mañanitas and the showroom; delivery addresses; the truck GPS feed from Skydata's SkyGlobal platform; the warehouse WhatsApp group; delivery photos and signed orders; crew roster; remodel projects in Odoo.

### Planning

| Task | When | Autonomy |
| --- | --- | --- |
| Delivery board for tomorrow and the week, built from pickings by scheduled date | Daily | Does it |
| Route plan: stop order, time windows, crew, load by volume, assembly time per product | Daily | Prepares |
| Capacity check when sales promises a date: is that day already full | Live | Does it |
| Customer confirmation the day before: time window, address, building rules, elevator | Daily | Prepares |
| Readiness check: tomorrow's orders picked, packed and quality-checked by the cutoff | Daily | Does it |
| Multibox check: every box of a product is present before dispatch | Per item | Does it |
| Zone grouping: Panama City, Panamá Oeste, carrier handoffs for other provinces | Daily | Does it |
| Spot days with no deliveries and offer them to the moving service | Weekly | Does it |

### Live delivery

| Task | When | Autonomy |
| --- | --- | --- |
| Track GPS against the plan and keep an ETA per stop | Live | Does it |
| Late alert to you with options and the cost of each: resequence, call the client, move the last stop to tomorrow | Live | Recommends |
| "On the way" and delay messages to the customer | Live | Prepares |
| Detect long stops, idle time and off-route driving | Live | Does it |
| Check proof of delivery the same day: before and after photos, signed "Recibido satisfactorio" | Per item | Does it |
| Close the delivery in Odoo once proof is complete | Per item | Prepares |
| Satisfaction follow-up and review request after delivery | Per item | Prepares |

### Warehouse

| Task | When | Autonomy |
| --- | --- | --- |
| Propose a "Transfer to showroom" when a display item sells | Daily | Prepares |
| Flag stuck pickings, negative stock and reserved items that are not available | Daily | Does it |
| Cycle count plan, and comparison of counts with Odoo | Weekly | Does it |
| Inbound containers: arrival date, unloading crew, putaway plan | Per item | Does it |
| Compare received goods with the packing list; log damage with photos for purchasing | Per item | Does it |
| Cleanliness and organization audit from a weekly photo checklist | Weekly | Does it |

### Returns, warranty and installations

| Task | When | Autonomy |
| --- | --- | --- |
| Returns and exchanges: schedule the pickup and give the correct Odoo steps for the order's state | Per item | Recommends |
| Warranty claims: intake, photos, check against the warranty policy, proposed resolution | Per item | Recommends |
| Remodel projects: deliver and install furniture and equipment on the dates set by the project management agent | Daily | Prepares |

### Performance

| Task | When | Autonomy |
| --- | --- | --- |
| Scorecard per driver and crew: on-time rate, time per stop, proof completeness, damage, fuel | Weekly | Does it |
| Incentive amounts under the OTIF plan, calculated from the scorecard | Weekly | Prepares |
| Fuel use against kilometres driven from GPS | Weekly | Does it |
| Vehicle maintenance schedule and expiry dates for insurance and permits | Monthly | Does it |
| Delivery cost per order, passed to finance | Monthly | Does it |

### GPS and route comparison

The truck's tracker runs on Skydata's SkyGlobal platform ([SkyGlobal GPS](https://skydatalatam.com/servicios/skyglobal-gps/)). Skydata offers an API at acceso.skydatalatam.com/api and a webhook option, which it calls Opción B, that posts every event to an address Mansa provides as it happens. The webhook is the chosen route: it needs no new hardware and no server for the tracker.

| Way to get the data | What the agent receives | Live |
| --- | --- | --- |
| Skydata's webhook. This is the chosen route | Every position as the tracker reports it, plus ignition on and off, entering and leaving a marked place, and odometer changes | Yes |
| Skydata's API | The truck's current state, the day's stops and trips, engine times and triggered alerts. It also registers the webhook | On request |
| A second tracker, the Teltonika FMC920, reporting to a Traccar server that Mansa runs. This is the fallback | Raw positions as the tracker sends them | Yes |
| SkyGlobal's scheduled reports, sent by email | The day's routes and stops | No, the next day |

SkyGlobal already raises alerts for route deviation, idling and unauthorized stops, so a first version can read those alerts before it computes its own.

How the comparison works:

1. Before departure, the agent asks a traffic-aware routing service for the planned route line and the expected drive time between stops.
2. During the day, it compares each GPS position with that line. A position far from the line for several minutes is a detour.
3. At each stop, it compares the time on site with the standard assembly time for that order.
4. It asks the routing service again when a leg runs long, so a traffic jam is not counted as a driver delay.
5. Exceptions go to the coordinator as they happen. The weekly scorecard uses the totals.

Waze gives ETA and route data only to approved partners, through a mobile SDK ([Waze Transport SDK](https://developers.google.com/waze/intro-transport)). Google's Routes API returns a traffic-aware duration and route line to any developer with a key, and takes its place here ([Routes API](https://developers.google.com/maps/documentation/routes/compute_route_directions)).

### Setup: Skydata live feed

Skydata posts each event from the truck's tracker to an address Mansa provides: one HTTP POST per event, with a JSON body. The agent service receives them, stores them and turns them into delivery facts.

**What arrives**. Skydata calls each kind of event a data pack, and an endpoint receives only the packs it is registered for:

| Pack | Event | Its fields | The agent uses it for |
| --- | --- | --- | --- |
| 1 | Position, sent each time the tracker reports | `lat`, `lng`, `speed` in km/h, `direction` in degrees, `altitude` | Where the truck is, arrivals and departures, detours, speeding |
| 3 | Ignition, sent when the engine is switched on or off | `state`: 1 is on, 0 is off | Engine running while parked at a stop, first start and last stop of the day |
| 21 | Object entered or exited. An object is a place drawn on Skydata's map | `object_id`, `object_name`, `type` (enter or exit), `lat`, `lng` | The exact time the truck leaves and returns to Bodega Mañanitas and the showroom |
| 26 | Odometer, sent when it changes | `odometer` in metres, with the manual entry and the GPS distance since that entry | Kilometres per route and per day, for delivery cost and the express price |
| 22 | Driving behaviour, optional | `type` (acceleration, braking, cornering, crash), `value` | Harsh driving counts for the crew scorecard |
| 55 | Temperature | `tank_id`, `value` | Nothing. Leave it out of the registration |

Every event also carries `id` (unique per event), `car_id` (Skydata's own vehicle number, not the plate), `device_id`, `company_id`, and `gmt`, the time in UTC written as `YYYY-MM-DD HH:MM:SS`.

**Steps.**

1. **Create two API keys.** A company administrator creates them in SkyGlobal. The setup key has access to all vehicles, which registering a webhook requires; Gabriel uses it once and keeps it. The agent's key is limited to the read calls in the table below. The API can also switch the truck's relay and send commands to the tracker, and the agent's key leaves those actions out. Send the key in the `key` header, not in the address, so it stays out of logs.
2. **Find the truck.** `GET unit/list.json` returns every vehicle with its `unit_id`, plate (`number`), position and state. Save the truck's `unit_id` on its record in Odoo, with its plate and capacity. The webhook calls the same vehicle `car_id`: check that the two numbers match on the first event.
3. **Create the endpoint.** A public HTTPS address on the agent service, for example `https://agents.mansafurniture.com/hooks/skydata/<long-random-key>`. It accepts POST with JSON and answers at once with HTTP 200 and the body `{"status":"ok"}`. Skydata sends one event at a time and waits for that answer before it sends the next, so the endpoint saves the event and replies before doing any other work.
4. **Protect it.** Skydata's push documentation shows no signature and no secret header, so the long random key in the address is the protection, over HTTPS only. Drop any event whose `company_id` or `car_id` is not Mansa's.
5. **Store every event as it comes.** One table of raw events keyed by `id`, so an event delivered twice is kept once. `pack_id` says which kind of event it is. Keep `gmt` in UTC and convert to Panama time, five hours behind, only when showing it.
6. **Mark the fixed places.** `POST object/save.json` draws an object, a polygon in WKT format, around Bodega Mañanitas and around the showroom. Pack 21 then reports each time the truck enters or leaves them.
7. **Register the endpoint.** `GET data_forward/list_packs.json` lists the packs Mansa's account can receive. `POST data_forward/save.json` registers the address for the truck with packs 1, 3, 21 and 26, as shown below. If either call answers with error 1013 or 1015, the account lacks the access or the feature, and Skydata registers the endpoint instead. On the first day, count the events per hour and compare the positions with the SkyGlobal screen.
8. **Turn positions into delivery facts.** Each address in the day's plan is geocoded once. The truck has arrived when it stays within about 100 metres of the address, almost stopped, for two minutes. It has left when it moves out of that circle. Both times are written on the delivery in Odoo.
9. **Switch on the live tasks:** late alerts, the arrival estimate for the client, the detour check against the planned route, time on site against the assembly standard, and kilometres per route.
10. **Watch the feed.** If no position arrives for 10 minutes during a route, the agent asks `unit/list.json` for the truck's state. A state of `nodata` or `nogps` means the tracker itself is silent, and the agent tells the coordinator. `data_forward/list.json` shows how many events wait in Skydata's queue. Skydata keeps undelivered events for 12 hours, up to 100,000 of them, and resends them when the endpoint answers again.
11. **Close the day from the API.** After the last delivery, `route/list.json` returns Skydata's own list of the day's stops and trips. The agent matches each stop to a delivery, checks its live arrival and departure times against it, and fills anything the feed missed.

The registration call, sent once with the setup key:

```http
POST https://acceso.skydatalatam.com/api/v1/data_forward/save.json
key: <setup key>
Content-Type: application/json

{
  "data": { "url": "https://agents.mansafurniture.com/hooks/skydata/<long-random-key>" },
  "unit_ids": [<the truck's unit_id>],
  "packs": [1, 3, 21, 26]
}
```

Its answer carries the endpoint's `id`. Sending the same call again with that `id` changes the address or the packs.

**Where it runs.** The endpoint belongs to the agent service. Until that service exists, a single route on Vercel writing to Postgres is enough, since one truck sends a few thousand events a day at most.

**The API calls the agent makes.** The webhook carries the live feed. The API answers questions on request, closes each day and registers the webhook. Every call starts with `https://acceso.skydatalatam.com/api/v1/`.

| Call | When | What comes back |
| --- | --- | --- |
| `GET unit/list.json` with `unit_id` | On demand, and when the feed goes quiet | Position, speed, state (`driving`, `standing`, `nodata`, `nogps`), how long the truck has been in that state, and the time of its last report |
| `GET route/list.json` with `unit_id`, `from`, `till`, `include[]=decoded_route` | End of each day, and after a gap in the feed | The day's stops and trips in order, each with start and end time, address and coordinates. Each trip adds its distance, average and top speed, and the track point by point |
| `GET unit_data/ignitions.json` with `unit_id`, `from`, `till` | End of each day | Every period the engine was on |
| `GET unit_data/history_point.json` with `unit_id`, `datetime`, `include[]=position` | Per item | Where the truck was at a given moment, for example when the crew marked a delivery as done |
| `GET alert/list.json` with `from`, `till`, `unit_id[]`, `include[]=address` | End of each day | Alerts that SkyGlobal raised, such as speeding or a power cut. Alerts do not travel through the webhook |
| `GET object/list.json`, `POST object/save.json` | Setup, and when a fixed place changes | The places drawn on the map, with their ids |
| `GET data_forward/list.json` | Every few minutes during a route | The registered endpoint and the number of events waiting in its queue |

Dates in a request are ISO 8601 in UTC, such as `2026-12-15T13:00:00Z`, and one request covers at most 31 days. Skydata allows 5 requests at the same time, so the agent sends them one after another. An error comes back as `{"error":{"code":1011,"msg":"..."}}`: 1011 means the request limit was reached, 1005 that the key was not found.

The documentation at [acceso.skydatalatam.com/api](https://acceso.skydatalatam.com/api/) matches the public API of Mapon at [mapon.com/api](https://mapon.com/api), which suggests SkyGlobal runs on Mapon's fleet platform. Mapon's examples should then apply.

**Worth adding later:**

- **A live map link for the client.** `POST tracking/create.json` creates a link that shows the truck between two times, and it can switch itself off when the truck enters a given object. The agent could send it with the "we are on our way" message, limited to the last leg so it shows no other client's address. The call returns the link's id only, so the full web address has to come from Skydata.
- **Routes on the driver's phone.** The `routeplanning` calls create a route with its stops, optimise it and send it to the driver app. Packs 502 to 504 then report each new arrival estimate, each stop's status and each photo. This may need a paid add-on.
- **Harsh driving per trip.** `include[]=behaviour_data` on `route/list.json` adds counts of harsh braking, acceleration and cornering.

**To confirm with Skydata:**

- [ ] How often does the tracker report while moving and while stopped?
- [ ] Can Mansa's administrator create API keys in SkyGlobal, or does Skydata issue them?
- [ ] Is the webhook, which the API calls data forwarding, included in Mansa's plan, and does it have a cost?
- [ ] From which addresses does Skydata send the events, so the endpoint can accept only those?
- [ ] What is the full web address of a tracking link, given its id?

### Fallback: own tracker, SIM and Traccar server

This route is on hold now that Skydata offers a live feed. It stays as the fallback if that feed proves too slow, unreliable or costly: a Teltonika FMC920 that reports to a Traccar server Mansa runs.

| Item | What to get | Note |
| --- | --- | --- |
| Tracker | Teltonika FMC920, LATAM version, "Device Only" option ([listing](https://xgpstrackers.com/products/teltonika-fmc920-fleet-management-gps-tracker)) | $68 plus shipping. Unlocked for your own SIM and platform. Runs on 10 to 30 V |
| SIM | Micro-SIM with a data plan and SMS, from +Móvil or Tigo | Tigo's LTE needs Band 28 ([Tigo](https://ayuda.tigo.com.pa/hc/es/articles/4426455590803-Red-Tigo-LTE)), which the LATAM version covers ([quick manual](https://wiki.teltonika-gps.com/images/9/92/Quick-manual-FMC920.pdf)) |
| Fuse | Inline fuse holder with a 3 A fuse | The rating Teltonika recommends |
| Server | Traccar on a small Linux server with a public address | The software is free. A hosted account starts at $9.95 a month ([pricing](https://www.traccar.org/pricing/)) |
| Laptop | Windows x64 laptop and a micro-USB cable | For the Teltonika driver and Configurator |

1. **Install Traccar.**
   - Run Traccar's Docker Compose install on the server ([install guide](https://www.traccar.org/install-vps/)). The web interface answers on port 8082.
   - Open it and register at once: the first user to register becomes the admin ([quick start](https://www.traccar.org/quick-start/)).
   - Open TCP port 5027 in the firewall. Traccar listens there for Teltonika trackers.
   - Serve the web interface over HTTPS ([secure connection guide](https://www.traccar.org/secure-connection/#docker-compose)).
2. **Order the tracker and get the SIM.**
   - At the carrier store, ask for the APN name, and its user and password if there are any.
   - Put the SIM in a phone first and turn off its PIN lock.
   - Prefer a plan that renews by itself. A prepaid line that runs out makes the truck go dark.
3. **Configure the tracker before it goes in the truck** ([first start guide](https://wiki.teltonika-gps.com/view/FMC920_First_Start)).
   - With power disconnected, open the case and insert the SIM, cut corner toward the slot.
   - Install the Teltonika COM driver and Configurator on the laptop. Power the tracker with 10 to 30 V, then connect the USB cable.
   - GPRS tab: enter the APN, then the server Domain (the Traccar address), Port 5027 and Protocol TCP ([GPRS settings](https://wiki.teltonika-gps.com/view/FMC920_GPRS_settings)).
   - Data Acquisition tab, Moving: lower Min Period from its default of 300 seconds to about 30, so detours show clearly.
   - System tab, on a 24 V truck: set Ignition Source to DIN 1 only ([system settings](https://wiki.teltonika-gps.com/view/FMC920_System_settings)). The default reads any supply between 13.2 and 30 V as engine on, and a 24 V truck is always in that range.
   - Press "Save to device". Nothing applies before that.
   - In Traccar, add a device with the tracker's IMEI as its identifier. It should come online within minutes.
4. **Install it in the truck.**
   - Check whether the truck is 12 V or 24 V. Two batteries wired in series means 24 V. Both work without a converter.
   - Disconnect the battery negative, then connect the three wires in the table below.
   - On a 24 V truck, connect red and black across both batteries, never to the cable that joins them.
   - Never take power from the truck's computers or control units.
   - Mount the tracker behind the dashboard, close to the windshield, sticker side facing the sky with no metal above it, and out of the driver's reach. Fix it and its wires with zip ties.
5. **Test.**
   - The LEDs blink once power is on.
   - The truck appears on Traccar's map with a fresh position.
   - Turning the key on and off changes the ignition status in Traccar.
   - A short drive draws a track that follows the streets.
6. **Connect the operations agent.**
   - In Traccar, create a second user for the agent that is not an admin and sees only the truck. Generate a token for it in the web app.
   - The agent service reads positions through Traccar's API with that token ([Traccar API](https://www.traccar.org/traccar-api/)).
   - Add a Google Maps Platform key for the Routes API, which supplies the planned route and expected times.
   - Run the new feed next to Skydata for two weeks before the scorecard relies on it.

Wiring, from Teltonika's guide. An auto electrician can do step 4 from this table.

| Wire | Connect it to |
| --- | --- |
| Red, power | Battery positive, or the main power cable in the fuse box, through the 3 A fuse |
| Black, ground | Battery negative, or a factory ground point on the frame with the paint scraped off |
| Yellow, ignition (DIN 1) | A wire that has power with the key on, keeps it while the engine runs, and loses it with the key off. Not the accessory wire |
| Grey and white | Nothing. Tape the ends. They serve a fuel gauge and an engine cut-off relay |

### Fallback: deploying Traccar at traccar.mansafurniture.com

Traccar runs with Docker on one AWS Lightsail instance (Linux, 2 GB), about $12 a month, created by a small Terraform project. The login portal and the API for the operations agent are both served from https://traccar.mansafurniture.com.

**Terraform project.** One repository holds the whole deployment, so `terraform apply` builds or rebuilds it without manual server work. It creates:

- The Lightsail instance, with a static IP attached so the address never changes.
- The firewall rules: ports 22, 80, 443 and 5027.
- A first-boot script that installs Docker and starts the Compose stack: Traccar, its MySQL database, and Caddy for HTTPS.

Caddy serves the login portal and the API at https://traccar.mansafurniture.com, and the tracker reports to the same name on port 5027. Passwords are passed in as Terraform variables and stay out of the repository. Three things stay manual: the DNS record pointing to the static IP, registering the admin user, and creating the API token for the operations agent. The numbered steps below are what the project automates, and they double as the checklist for writing it.

| Need | Choice | Why |
| --- | --- | --- |
| Host | An AWS Lightsail instance, which is a basic cloud server (VPS) at a fixed monthly price | The tracker connects over a raw TCP port that stays open all day, which serverless hosts like Vercel do not offer |
| Size | 1 vCPU, 2 GB RAM, 50 GB disk, about $12 a month | Traccar's maintainer advises at least 1 GB for a few devices ([forum](https://www.traccar.org/forums/topic/system-requirements-for-traccar-and-scaleability/)). With MySQL on the same machine, 2 GB leaves headroom. The $6, 1 GB size can work with swap enabled |
| Database | The MySQL container in Traccar's own Compose file | Traccar's built-in default database is not meant for production ([Docker page](https://www.traccar.org/docker/)). Supabase is not needed |
| HTTPS | Caddy, as a second container | It fetches and renews the certificate by itself ([secure connection guide](https://www.traccar.org/secure-connection/)) |

1. **Create the server.** Ubuntu LTS, in a US region. Add your SSH key and note the public IP address.
2. **Point the domain.** Where mansafurniture.com's DNS is managed, add an A record: name `traccar`, value the server's IP.
3. **Set the firewall.** Allow only ports 22 (SSH), 80 and 443 (web), and 5027 (the tracker). Port 8082 stays closed to the outside.
4. **Install Traccar.** Run the five commands in Traccar's install guide: Docker, the data folders, the Compose file with MySQL, and start ([install guide](https://www.traccar.org/install-vps/)).
5. **Trim the ports.** In `/opt/traccar/compose.yaml`, publish only 5027 for devices, not the whole 5000 to 5300 range. This saves memory.
6. **Add HTTPS.** Create the Caddyfile with `traccar.mansafurniture.com` proxying to `traccar:8082`, append the Caddy service to the Compose file, and run `docker compose up -d` again. The steps are in the secure connection guide.
7. **Register the admin.** Open https://traccar.mansafurniture.com and register at once. The first user becomes the admin. Then turn off open registration in the server settings.
8. **Create the agent's access.** Add a second user that is not an admin, give it the truck only, and generate its token in the web app.
9. **Turn on backups.** Enable the provider's weekly snapshots for the server.

What each party uses once it is running:

| Who | Address | Access |
| --- | --- | --- |
| Gabriel and the coordinator | https://traccar.mansafurniture.com | Login with email and password |
| Operations agent | https://traccar.mansafurniture.com/api | Bearer token of the agent's user ([Traccar API](https://www.traccar.org/traccar-api/)) |
| The tracker | traccar.mansafurniture.com, TCP port 5027 | Recognized by its IMEI |

### Delivery policy

Standard delivery is free in Panama City and happens on a day Mansa chooses. A customer who wants to choose the day and time pays for express delivery.

| Term | Standard | Express |
| --- | --- | --- |
| Price | Free in Panama City | Paid, priced by the calculator |
| When | Within 7 business days, on the day and window Mansa sets | The day and time the customer chooses |
| Changes | Can be rescheduled up to 2 times | Not defined yet |

| Task | When | Autonomy |
| --- | --- | --- |
| Give each new order a delivery day inside the 7 business days, grouping addresses by zone to fill each route | Daily | Prepares |
| Count the business days left per order and warn before any order passes day 7 | Daily | Does it |
| Draft the message that tells the customer their day and time window | Per item | Prepares |
| Count reschedules per order and flag the third request | Per item | Does it |
| Price an express request and add the delivery line to the quotation | Live | Prepares |
| Check the requested express slot against that day's route before the price is offered | Live | Does it |
| Report the share of express orders, express income against delivery cost, reschedules, and orders past day 7 | Weekly | Does it |

### Express price calculator

The express price is built from three inputs: how much there is to carry, how long assembly takes, and how far the address is.

| Input | Where it comes from |
| --- | --- |
| Products | Number and volume of the items on the order, from Odoo |
| Assembly time | Standard minutes per product, built from the times the crew records on site |
| Distance | Kilometres from Bodega Mañanitas to the delivery address |

Proposed formula:

```math
\text{price} = \text{base} + \text{km} \times \text{rate per km} + (\text{loading time} + \text{assembly time}) \times \text{crew rate per hour}
```

A minimum charge and surcharges, such as no elevator or an evening or weekend slot, can sit on top. The rates are set once: finance proposes them from the real fuel, crew and truck cost per delivery.

The calculator is built once in Odoo as a delivery method, so quotations, the website checkout and the agents all return the same price. The same formula can price the moving service.

### OTIF and the incentive plan

The agent scores every delivery against the three stages of the logistics plan. The plan pays a $1,000 incentive when OTIF reaches 90% or more.

| Stage | A delivery passes when | Evidence in Odoo |
| --- | --- | --- |
| 1. Picking | All items of the quotation, and all quotations of the same client, are picked; items are inspected and in good condition; picking is done on time | Completed picking with no backorder; inspection check with photos |
| 2. Arrival | The order arrives on time and in the right condition | Scheduled date against done date; delivery photos; signed order |
| 3. Installation | The furniture is assembled within the standard time, assembled correctly, and the service is good | Recorded assembly time; after photos; customer rating |

Proposed rule: "on time" means the assigned day for standard delivery, inside the 7 business days, and the chosen time for express. A reschedule the customer asks for does not count against the team. A reschedule Mansa causes does.

| Task | When | Autonomy |
| --- | --- | --- |
| Remind the coordinator to validate each pick, pack and deliver step in Odoo | Live | Does it |
| Check that inspection photos exist for every item, and flag visible damage or a missing box | Per item | Does it |
| OTIF per delivery, week and month, naming the stage that failed and why | Weekly | Does it |
| Deliveries per day against last year's average, for the second incentive | Monthly | Does it |
| Collect assembly times on new furniture until each product has a standard time | Per item | Does it |
| QR code and serial number per product, linking purchase date, inspections, returns and incidents | Per item | Does it |
| Planning loop: send each collaborator the plan, collect their observation, and pass it to the coordinator to approve or adjust | Daily | Prepares |
| Late report to sales and projects | Daily | Does it |
| Add tasks tagged logistics on sales orders and projects to the day plan | Daily | Does it |

**Needs approval for:** route plans, customer messages, same-day changes, points.

**Never does:** reschedule a client without a person deciding, or discipline staff.

**Measured by:** OTIF, orders delivered inside 7 business days, deliveries with complete proof, damage rate, late alerts raised at least one hour ahead, fuel per kilometre.

## Marketing agent

Turns ad spend into sales verified in Odoo, and moves stock that is not selling.

**Works with:** Meta Ads, Google Ads, Google Analytics, Search Console, Instagram, the WhatsApp funnel, Odoo sales and stock, product photos in Drive, the existing n8n publisher and sync pipelines, the ads dashboard.

### Analysis

| Task | When | Autonomy |
| --- | --- | --- |
| Spend and results check, with anomalies flagged | Daily | Does it |
| Campaign review: spend, cost per result and Odoo-verified revenue per ad set | Weekly | Does it |
| Attribution chain: ad, then WhatsApp chat or site order, then Odoo quotation, then sale | Weekly | Does it |
| Lead quality: chats that became quotations against chats that only asked | Weekly | Does it |
| Creative fatigue and winning creatives | Weekly | Does it |
| Performance by country and channel | Monthly | Does it |
| Competitor ad watch | Monthly | Does it |
| Tracking audit: UTMs, pixel and conversion events reaching Meta and Google | Weekly | Does it |
| Monthly marketing report against budget | Monthly | Does it |

### Campaigns

| Task | When | Autonomy |
| --- | --- | --- |
| Slow-stock campaigns: pick products with stock and low sales, build paused ad sets with photos from Drive | Weekly | Prepares |
| Pause ads for products that ran out of stock | Live | Does it |
| New-arrivals campaign when a container lands | Per item | Prepares |
| Budget shifts between ad sets and channels | Weekly | Prepares |
| Retargeting audiences: site visitors, abandoned carts, past customers | Monthly | Prepares |
| Google Search upkeep: keywords, negative keywords, wasted search terms | Weekly | Prepares |
| Product feed health for catalog ads | Weekly | Does it |
| Drop campaigns: plan, countdown, ads, results readout | Per item | Prepares |
| Seasonal calendar with a proposal six weeks before each date | Monthly | Does it |
| Paid promotion for blog articles that perform | Monthly | Prepares |

### Content and channels

| Task | When | Autonomy |
| --- | --- | --- |
| Instagram calendar, captions and best posting times | Weekly | Prepares |
| Ad copy variants and creative briefs in brand voice, English and Spanish | Weekly | Prepares |
| Email and WhatsApp broadcasts to customers and store Wi-Fi sign-ups | Monthly | Prepares |
| Customer segments from Odoo: repeat buyers, project clients, lapsed customers | Monthly | Does it |
| Outreach sequences for interior designers and architects | Monthly | Prepares |
| Google Business Profile posts and review replies | Weekly | Prepares |
| Results per influencer or collaboration | Per item | Does it |
| Event plans and results | Per item | Prepares |

**Needs approval for:** anything that spends money or publishes: new campaigns, budget changes, posts, broadcasts.

**Never does:** exceed the approved monthly budget, or advertise a product that is out of stock.

**Measured by:** Odoo-verified revenue per ad dollar, cost per quotation, units sold of targeted slow stock, share of spend on in-stock products.

## Purchasing agent

Keeps best sellers in stock and keeps products nobody wants out of the next container.

**Works with:** Odoo sales and stock; the purchasing sheet (products, shipments, multibox tabs); supplier lead times, minimums and price lists; packing lists and invoices; the existing sheet-to-Odoo automation.

### Demand

| Task | When | Autonomy |
| --- | --- | --- |
| Sales velocity per SKU, with best-seller and slow-mover rankings | Weekly | Does it |
| Weeks of cover and forecast stockout date per SKU | Weekly | Does it |
| Reorder proposals: what, how many, and the order-by date given production and transit time | Weekly | Prepares |
| Lost-sales log: products customers asked for while out of stock | Weekly | Does it |
| Demand uplift from the marketing calendar and seasonality | Monthly | Does it |
| New product sell-through at 30, 60 and 90 days after arrival | Monthly | Does it |
| Discontinue candidates, passed to marketing for clearance or a drop | Monthly | Recommends |

### Orders

| Task | When | Autonomy |
| --- | --- | --- |
| Draft orders by supplier in the purchasing sheet format, respecting minimums | Per item | Prepares |
| Container fill: the SKU mix that fills a container by volume | Per item | Prepares |
| Cash check with finance: does the order fit this month's open-to-buy | Per item | Does it |
| Trigger the automation that creates products, kit BoMs and the purchase order in Odoo | Per item | Prepares |
| Supplier emails: quote requests, confirmations, follow-ups | Weekly | Prepares |
| Order tracking: production status, departure and arrival dates; update the expected arrival in Odoo | Weekly | Does it |
| Check the supplier's invoice and packing list against the order: quantities, prices, cartons | Per item | Does it |
| Damage and shortage claims drafted to the supplier from operations' receiving log | Per item | Prepares |
| Made-to-order purchases: confirm the weekly grouped orders went out and chase vendors | Weekly | Does it |

### Suppliers and cost

| Task | When | Autonomy |
| --- | --- | --- |
| Supplier scorecard: on-time rate, quality claims, real against promised lead time, price changes | Quarterly | Does it |
| Landed cost per SKU: factory cost, freight, duty; margin impact passed to finance | Per item | Does it |
| Freight quote comparison | Per item | Does it |
| Negotiation brief: price comparison across suppliers for similar pieces | On demand | Recommends |
| Test-order sizing for new designs, below minimum where possible | Per item | Recommends |
| New supplier research from trade fair exhibitor lists | On demand | Does it |
| Sample tracking: requested, received, verdict | Monthly | Does it |

### Assortment

| Task | When | Autonomy |
| --- | --- | --- |
| Assortment gaps from site searches and customer requests | Monthly | Does it |
| Stock split between Panama and Miami for each shipment | Per item | Recommends |
| Showroom display rotation proposals | Monthly | Recommends |

**Needs approval for:** every order and every supplier email.

**Never does:** commit money or confirm an order with a supplier.

**Measured by:** stockout days on the top 20 SKUs, share of inventory older than 180 days, container fill rate, forecast accuracy.

## Blog writer

Publishes articles that read like the ones you wrote and bring search traffic. It starts from your idea plan and your existing articles, then proposes its own ideas.

**Works with:** your initial plan of ideas; the existing articles in English and Spanish as the style reference; the product catalog and photos; the Spanish glossary; Search Console and Analytics; customer questions from WhatsApp.

### How it grows into the role

1. **Learn the style.** It reads the existing articles and writes a one-page style guide: structure, tone, length, how diagrams are used, how each piece closes. You correct that guide once.
2. **Work your list.** It writes the ideas in your plan, in the order you set.
3. **Propose ideas.** Each month it brings about ten new ideas. Each has a working title, the reason it matters now, the search term it targets, the products it links to and where the idea came from. You pick.
4. **Learn from results.** It tracks which articles bring traffic and sales, and weights the next proposals toward what works.

### Where new ideas come from

| Source | What it yields |
| --- | --- |
| Search Console | Searches where the site appears but does not rank well |
| Customer questions | Questions that repeat on WhatsApp and in the showroom |
| Series continuity | Next chapters of the materials series, such as stone, concrete, metal and rope, and the reserved history piece |
| New arrivals | A new collection, designer or material, flagged by purchasing |
| Care and warranty | Care guides per material that also reduce warranty claims |
| Projects | Case studies of finished turnkey apartments |
| Designers | Profiles of the designers behind the pieces |
| Panama context | Humidity, salt air, mold, apartment sizes, local buying habits |
| Services | Moving, cleaning, teak maintenance, remodeling |
| Website analyst | On-site searches with no result and pages people leave quickly |
| Marketing calendar | Seasonal themes and campaign topics |
| Industry | Trade fairs, trends and new materials |

### Writing

| Task | When | Autonomy |
| --- | --- | --- |
| Article draft in house style, English | Per item | Prepares |
| Spanish version written with the glossary, not translated word for word | Per item | Prepares |
| Diagrams: brief and drawn version for each technical concept | Per item | Prepares |
| Fact-check of every technical claim, with sources listed for you | Per item | Does it |
| Search package: title, description, URL, headings, structured data, image alt text | Per item | Does it |
| Internal links to products, material pages and related articles | Per item | Does it |
| Photo selection from the product folders in Drive | Per item | Prepares |
| Upload to the site as a draft, published only after approval | Per item | Prepares |

### Planning and upkeep

| Task | When | Autonomy |
| --- | --- | --- |
| Monthly idea proposal, as described above | Monthly | Does it |
| Editorial calendar | Weekly | Does it |
| Refresh older articles that are losing traffic | Quarterly | Prepares |
| Flag articles that mention discontinued products | Monthly | Does it |
| Broken link check | Monthly | Does it |
| Report per article: traffic, ranking, sales it assisted | Monthly | Does it |

### Beyond the blog

| Task | When | Autonomy |
| --- | --- | --- |
| Turn each article into an Instagram carousel, a reel script and a newsletter, handed to marketing | Per item | Prepares |
| Guide articles for mueblespanama.com | Monthly | Prepares |
| Product descriptions and catalog copy in the same register | On demand | Prepares |
| Buying guides, care cards, FAQ and service page copy | On demand | Prepares |

**Needs approval for:** every publication. Refreshes of already approved articles can become automatic later.

**Never does:** publish a technical claim it could not verify, or invent quotes, test results or customer stories.

**Measured by:** articles published per month, organic visits to the blog, articles in the top 10 for their target search, share of proposed ideas you accept, edits you make per draft.

## Website analyst

Finds where visitors get stuck or leave on mansafurniture.com and proposes specific changes that can be tested.

**Works with:** Google Analytics; Search Console; PostHog for behaviour data and session recordings; the site database (carts, orders); payment results from PowerTranz; the Next.js code repository; hosting usage data.

### Behaviour

| Task | When | Autonomy |
| --- | --- | --- |
| Traffic and conversion report by source, device, language and country | Weekly | Does it |
| Funnel drop-off: landing, product page, add to cart, checkout, payment | Weekly | Does it |
| Product pages with many views and few cart adds or WhatsApp taps | Weekly | Does it |
| Session recording review: rage clicks, dead clicks, scroll depth | Weekly | Does it |
| On-site searches, including those with no result | Weekly | Does it |
| Cart abandonment: step, value, list passed to marketing | Weekly | Does it |
| WhatsApp button taps against chats actually started | Weekly | Does it |
| Payment failures by card type and error | Daily | Does it |
| Mobile against desktop, and English against Spanish pages | Monthly | Does it |

### Proposals

| Task | When | Autonomy |
| --- | --- | --- |
| UI change proposals, each with evidence, a mockup, expected impact and effort | Every two weeks | Recommends |
| Code change on a branch with a preview link | Per item | Prepares |
| A/B test design and results readout | Per item | Prepares |
| Headline and button copy tests with the blog writer | Monthly | Prepares |
| Check each proposal against the site's design direction | Per item | Does it |
| Before and after measurement of every shipped change | Per item | Does it |
| Open each accepted proposal as a GitHub issue in the current sprint, for Gabriel to approve and merge | Per item | Prepares |

### Technical health

| Task | When | Autonomy |
| --- | --- | --- |
| Checkout smoke test and uptime check | Daily | Does it |
| Broken links, 404 pages and browser errors | Daily | Does it |
| Stock and price consistency between the site and Odoo | Daily | Does it |
| Page speed and image weight per page | Weekly | Does it |
| Tracking audit: events firing and conversions reaching Google Ads and Meta | Weekly | Does it |
| Technical search audit: indexing, sitemap, language tags for English and Spanish, structured data | Monthly | Does it |
| Hosting cost and usage watch | Monthly | Does it |
| Accessibility check | Quarterly | Does it |
| Reference site watch for new patterns worth adopting | Quarterly | Does it |

**Needs approval for:** every change to the live site. It can open branches and previews freely.

**Never does:** merge to production or change prices, stock or checkout logic.

**Measured by:** conversion rate from visit to order or WhatsApp chat, checkout completion rate, share of proposals shipped, measured lift of shipped changes, page speed.

## Project management agent

Keeps every turnkey and remodel project on its handover date. It collects updates from the project manager, reports which projects are behind, and recommends how to finish on time.

**Works with:** Odoo Project (tasks, dependencies, Gantt, vendor per task); sales orders with start date and duration; purchase orders for equipment and made-to-order items; vendor calendars; WhatsApp to the project manager; Acta de recibo and Acta de entrega; site photos.

### The daily update loop

1. **Read.** Each morning it reads every active project and lists the tasks due today, overdue, or starting within three days.
2. **Ask.** It sends the project manager one short message per project with specific questions that take a word to answer, such as "Cortinas: installed yesterday as planned? Yes, no, or new date."
3. **Record.** It writes the answers into the Odoo tasks: status, dates, notes, photos.
4. **Chase.** With no answer by the cutoff it sends one reminder, then escalates to you.
5. **Report.** It recalculates the end date through the task dependencies and writes the status report.

### Setup and planning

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

### Tracking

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

### Reports and recommendations

| Task | When | Autonomy |
| --- | --- | --- |
| Status per project: on track, at risk or behind, with days of slack and forecast against promised end date | Daily | Does it |
| Early warning: tasks that must start within a few days to hold the date and have not started | Daily | Does it |
| Behind-schedule report: which task, how many days lost, the cause, who owns it | Live | Does it |
| Recovery options with the cost and effect of each: run tasks in parallel, add a crew, swap vendor, resequence, weekend work, partial handover | Live | Recommends |
| Portfolio report across all active projects | Weekly | Does it |
| Client progress update, drafted for the project manager to send | Weekly | Prepares |
| Change requests mid-project: effect on date and price | Per item | Recommends |

### Closing and learning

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

## Sales agent

Keeps the Odoo CRM up to date, makes sure no client or quotation goes cold, turns promotions and stock into targeted outreach, and finds new projects for Mansa to furnish.

**Works with:** Odoo CRM and Sales (leads, quotations, activities); stock and the delivery calendar; the express price calculator; the commission scheme; client WhatsApp conversations on the sales number, through coexistence; the promotion calendar; product photos and spec sheets in Drive; web search; LinkedIn Sales Navigator, used by a person.

### The CRM funnel

Odoo CRM is the one place where every client and opportunity lives, and the agent keeps it current. Nobody has to drag a card: each chat, quotation and payment moves it.

**A card moves on evidence: a reply, a quotation, a payment, or silence**

```mermaid
flowchart LR
  new["Nuevo (New)<br/>inquiry arrives"] --> conv["En conversación (In conversation)<br/>first reply sent"]
  conv --> quo["Cotización enviada (Quotation sent)<br/>check-ins on days 3, 7 and 14"]
  quo --> pay["Por pagar (Payment due)<br/>client said yes"]
  pay --> won["Ganado (Won)<br/>payment is in"]
  quo -->|"asked for time"| deciding["Cliente decidiendo (Client deciding)<br/>return date set"]
  quo -->|"no reply after day 14"| deferred["Diferido (Deferred)<br/>30-day message"]
  deferred -->|"silent after the 30-day message"| lost["Lost<br/>reason recorded"]
```

The main path runs from Nuevo to Ganado. Cliente decidiendo and Diferido are the two waiting columns. Lost is a closed state with its reason. A reply from the client at any point returns the card to En conversación. A client who says no goes to Lost from any column, with the reason.

The top row is the path to a sale. Cliente decidiendo and Diferido hold the cards that are waiting, so the active columns show only what needs work today.

| Column in Odoo | A card is here when | It leaves when |
| --- | --- | --- |
| Nuevo (New) | An inquiry arrives by WhatsApp, the website, an unpaid cart or a showroom visit, and nobody has answered yet | The first reply is sent |
| En conversación (In conversation) | The saleswoman is answering and finding out what the client needs | A quotation is sent |
| Cotización enviada (Quotation sent) | A quotation is linked and sent. Check-ins run on days 3, 7 and 14 | The client accepts, asks for time, or stays silent 3 days after the last check-in |
| Cliente decidiendo (Client deciding) | The client answered but is undecided or needs time. The card holds the date to write again | That date arrives, or the client decides |
| Diferido (Deferred) | The three check-ins got no reply. One more message goes out 30 days later | The client replies, or stays silent 7 days after that message |
| Por pagar (Payment due) | The client said yes and the order is confirmed, with the payment pending | Accounting registers the payment |
| Ganado (Won) | The payment is in | It stays, as a closed sale |

**Closed means Lost in Odoo.** A card that ends without a sale is marked Lost with a reason, such as no reply, price, delivery time or bought elsewhere. It leaves the board, stays in the reports, and can be restored if the client comes back ([Odoo lost opportunities](https://www.odoo.com/documentation/user/applications/sales/crm/pipeline/lost_opportunities.html)). The reason feeds the win-back tasks.

The clock for a quotation with no reply:

| Day | What happens |
| --- | --- |
| 0 | The quotation is sent and the card enters Cotización enviada |
| 3, 7 and 14 | A check-in each time, drafted by the agent |
| 17 | Still silent: the card moves to Diferido |
| 47 | One more message, 30 days after entering Diferido |
| 54 | Still silent: the card is marked Lost with the reason "sin respuesta" |

A client who answers "not yet" at any point goes to Cliente decidiendo with the date to write again, and the clock stops.

Every card has one saleswoman, for follow-ups and for commission. On the shared sales number the agent gives a new card to whoever says she took the chat, and otherwise assigns by turn.

How the agent keeps the CRM current:

| Task | When | Autonomy |
| --- | --- | --- |
| Create the contact and the opportunity when a new client writes, with the source and the saleswoman | Live | Does it |
| Move the card when the evidence is clear: first reply sent, quotation sent, order confirmed, payment registered | Live | Does it |
| Ask the saleswoman when it is not clear, with one-tap answers: "Laura says she will decide in January. Move her to Cliente decidiendo until January 10?" | Live | Recommends |
| Link each quotation to its opportunity, and create the opportunity when a quotation has none | Live | Does it |
| Move silent cards on schedule: to Diferido after the check-ins, to Lost after the 30-day message | Daily | Does it |
| Keep a next step and a date on every open card | Live | Does it |
| Log the conversation on the card: client messages, replies from the phone and agent messages | Live | Does it |
| Update a card from a text or voice note: "mark the Pérez sofa as won" | Live | Does it |
| CRM check: cards with no next step, cards past their column's limit, quotations with no opportunity | Weekly | Does it |

Set it up in Odoo:

1. Create the seven columns in the order of the table. Mark Ganado as the won stage, and fold Ganado and Diferido.
2. Load the lost reasons: sin respuesta, precio, tiempo de entrega, compró en otro lugar, cambió de planes, sin stock.
3. Set "Days to rot" on the columns so a card that sits too long turns red: 1 day in Nuevo, 3 in En conversación, 3 in Por pagar ([Odoo stages](https://www.odoo.com/documentation/19.0/applications/essentials/stages.html)).
4. Add fields to the opportunity: check-in number, next contact date, date it entered Diferido, and source.
5. Load the board once from the last 3 months of quotations and chats, reviewed by each saleswoman.

B2B projects run on a second pipeline with their own columns: Identificado, Contactado, Reunión, Propuesta, Ganado.

### Quotations

| Task | When | Autonomy |
| --- | --- | --- |
| Morning list of open quotations per saleswoman, by age and value | Daily | Does it |
| Create a quotation in Odoo from a text or voice note | Live | Prepares |
| Answer stock, delivery date and express price questions while a quotation is being made | Live | Does it |
| Save a new contact from a chat into the CRM | Live | Prepares |
| Flag open quotations affected by a price change, a stockout or an expiry date | Daily | Does it |
| Ask why a quotation was lost and record the reason | Per item | Does it |
| Turn abandoned website carts into leads for the team | Daily | Does it |
| After delivery: thank-you, review request, and a prompt for the next purchase | Per item | Prepares |

### Follow-ups

Most lost sales are conversations nobody picked up again. The agent keeps one follow-up list per saleswoman and drafts every message, and she sends it from her own WhatsApp.

| Task | When | Autonomy |
| --- | --- | --- |
| Unanswered chats: every client conversation where the client wrote last and nobody replied, oldest first | Daily | Does it |
| Pending promises: when a client says "I will let you know next week", or the saleswoman promises to send something, set a dated reminder in Odoo and bring the case back on that day | Live | Does it |
| Quotations and proposals with no reply: a check-in drafted at 3, 7 and 14 days, each with a different angle | Daily | Prepares |
| Design help: when the client sends measurements, photos or a colour palette, check that the pieces fit and propose the piece, fabric and colour | Per item | Recommends |
| After the third check-in with no answer: move the card to Diferido, draft one more message 30 days later, and mark it Lost if that gets no reply | Per item | Does it |

**How a follow-up sounds.** It reads like a person offering help, in Spanish and in the saleswoman's own style, learned from messages she has already sent.

- It names the client and the piece, and offers one concrete thing: help with measurements, the colour palette, fabric samples or a visit to the showroom.
- It asks one easy question and adds no pressure.
- Each check-in has a new angle: help choosing, then a photo or a fabric option, then a last note that leaves the door open.
- It never claims urgency, a discount or low stock that is not real.

Two sample drafts, the first check-in and the last:

> Hola Laura, ¿cómo estás? Quería saber si te podemos ayudar con algo de la cotización del sofá. Si tienes las medidas del espacio y tu paleta de colores, con gusto te ayudamos a elegir la pieza y el color correctos.

> Hola Laura, te escribo por última vez para no molestarte. Tu cotización sigue guardada. Si más adelante quieres retomarla o ver otras opciones, aquí estamos para ayudarte.

Each draft arrives with a link that opens the client's chat with the text already typed. She edits it if she wants and taps send ([WhatsApp click to chat](https://faq.whatsapp.com/5913398998672934/)).

**How the agent sees the conversations.** Through the coexistence link on the sales number, described under Setup below. Until that is live, it works from Odoo and from what the saleswoman tells it by text or voice note.

### Promotions and stock to push

When a promotion starts, the clients most likely to buy are the ones who already asked about those pieces. The agent finds them and prepares the outreach.

| Task | When | Autonomy |
| --- | --- | --- |
| Promotion list: every client with a quotation from the last 3 months up to yesterday that includes a promoted item | Per promotion | Does it |
| One personal message per client, naming the piece they asked about and its promotion price | Per promotion | Prepares |
| Promotion results: clients contacted, replies, quotations reopened and sales won | Per promotion | Does it |
| Stock to push: items with high stock and no recent sales, each with the reason and the clients or open quotations it fits | Weekly | Recommends |
| In-stock alternative: when a quotation includes a piece that is out of stock or made to order, suggest a similar piece that can deliver now | Live | Recommends |
| Arrivals: when a container lands, list the clients who asked for those pieces or were quoted them while out of stock | Per container | Prepares |
| Last units: tell the saleswoman when a piece in an open quotation is down to its last units | Daily | Does it |
| Win-back: lost quotations whose reason was price when the piece goes on promotion, or delivery time when it is back in stock | Per item | Prepares |

The promotion list holds one row per client even when several quotations match. It leaves out clients who already bought the piece or asked not to be contacted. Gabriel approves the list and the message before anything goes out.

A stock recommendation reads like this: "Promote item X this week: high stock, no sales in two months, and five open quotations it fits."

Two ways to send a promotion:

| Way | Fits | Cost and limits |
| --- | --- | --- |
| Personal messages, one per client, sent by the saleswoman from a link with the text ready | Short lists, and clients who already know her | Free. One tap per client |
| One approved marketing template sent from the business number | Long lists | Meta bills each message and requires that the client agreed to hear from Mansa. Clients can also stop marketing messages from a business ([Meta opt-in](https://developers.facebook.com/documentation/business-messaging/whatsapp/getting-opt-in)) |

An opt-in line on quotations, the website checkout and the store Wi-Fi sign-up covers future lists.

### Service and repeat business

These tasks raise the share of inquiries that turn into sales and bring past clients back.

| Task | When | Autonomy |
| --- | --- | --- |
| Speed to lead: alert when a new inquiry from the website or WhatsApp has waited more than 15 minutes during opening hours | Live | Does it |
| Product answers for the saleswoman: dimensions, materials, care, warranty and lead time, with photos and spec sheets from Drive | Live | Does it |
| Quotation check before it goes out: prices, stock, delivery type and fee, assembly, missing client data | Live | Does it |
| Complete the room: pieces that go with the quotation, such as chairs for a table, a rug, lighting or a side table | Live | Recommends |
| Showroom appointments: propose times, confirm, draft the day-before reminder, and brief the saleswoman on the client's history | Per item | Prepares |
| Showroom visitors who signed in to the store Wi-Fi and agreed to be contacted become leads, each with a first message drafted | Daily | Prepares |
| Past clients: 6 and 12 months after a purchase, a reason to write, such as new arrivals that match what they bought or a referral ask | Monthly | Prepares |
| Designers and architects: trade clients with no order in 90 days, with a new-arrivals note drafted for them | Monthly | Prepares |
| Coaching note per saleswoman: the quotations most likely to close this week and the next step for each | Weekly | Recommends |
| Lead source: record how each client found Mansa, passed to marketing | Per item | Does it |

### B2B prospecting

The agent looks for projects Mansa could furnish, finds who decides, and prepares the first contact. It reports to Gabriel at first, since the LinkedIn account and many of the relationships are his.

1. **Scan.** Each week it searches the web for new residential towers, hotels, offices and furnished-rental projects in Panama: developer sites, property portals, news and Instagram.
2. **Qualify.** For each project it notes the neighbourhood, developer, number of units, stage and delivery date. It also notes why the project fits: a model apartment, a lobby and amenities, furnished units, or packages for buyers.
3. **Find the people.** It lists who is in charge from public sources: the developer's commercial lead, the architect, the interior designer, the sales office. It also gives the Sales Navigator search to run. A person opens the profiles and sends the invitations, because LinkedIn does not permit bots or software that automate activity on its site ([LinkedIn Help](https://www.linkedin.com/help/linkedin/answer/a1341387)).
4. **Look for a warm path.** It matches those names and companies against Odoo contacts, past clients and old quotations, and flags the ones Mansa already knows.
5. **Draft the first contact.** A LinkedIn invitation note, an email or a WhatsApp message asking for a meeting, written for that project. A person sends it from their own account.
6. **Log and follow up.** The project becomes a CRM opportunity with its contacts and next step. The agent reminds when a follow-up is due and when the building nears delivery.

What reaches Gabriel on WhatsApp reads like this:

> I found a new development: building XYZ in neighbourhood ZXY. I researched who is in charge and found three people. You may know two of them, so it could be worth adding them on LinkedIn. I also found an email address and a WhatsApp number, and I drafted a message asking for a meeting. Want to see it?

| Task | When | Autonomy |
| --- | --- | --- |
| Scan for new developments, hotels, offices and furnished-rental projects that fit turnkey furnishing | Weekly | Does it |
| Project brief: developer, units, stage, delivery date, why it fits, and a score | Per item | Does it |
| Target lists from web search: interior designers, architects, developers, hotels | Weekly | Does it |
| People in charge of each project from public sources, with the Sales Navigator search criteria and a shortlist to review | Per item | Prepares |
| Warm paths: names and companies matched against Odoo contacts, past clients and quotations | Per item | Does it |
| Drafted first contact: LinkedIn invitation note, email or WhatsApp message asking for a meeting | Per item | Prepares |
| Research on a company or contact before a meeting | On demand | Does it |
| Meeting kit: the turnkey presentation, similar past projects, and a first package idea for the building | On demand | Prepares |
| Follow-up reminders on every prospect, and an alert when a building nears delivery | Weekly | Prepares |
| Log every prospect and conversation in the CRM | Per item | Does it |

### Numbers

| Task | When | Autonomy |
| --- | --- | --- |
| Quotation conversion rate and average time to close, per saleswoman, channel and product, passed to finance | Weekly | Does it |
| Pipeline report for Gabriel: open value, expected closings, stuck quotations | Weekly | Does it |
| Team sales against the $50,000 commission minimum, and each saleswoman's commission so far | Weekly | Does it |
| End-of-day showroom log: visitors, interests, leads created | Daily | Prepares |
| Follow-up coverage per saleswoman: chats unanswered, promises due, and quotations past 3 days without contact | Weekly | Does it |
| First response time to new inquiries | Weekly | Does it |
| B2B pipeline: projects found, contacts made, meetings and proposals | Monthly | Does it |

### Setup: the sales number on coexistence, linked to Odoo

The Mansa sales number stays on the WhatsApp Business app and is also connected to the API, which Meta calls coexistence. Clients keep the number, the team keeps the app, the agent service receives every message, and approved messages can go out through the API.

**What changes in the app.** After the number connects ([Meta: onboard Business app users](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users/)):

- One-to-one chats work as before, from the phone and from WhatsApp Web, and stay free.
- Linked devices are unlinked once and can be linked again, except WhatsApp for Windows. Showroom computers use WhatsApp Web.
- Broadcast lists become read-only.
- Disappearing messages, view-once messages and live location are turned off in one-to-one chats.
- The app has to be opened on the main phone at least every 13 days ([360dialog coexistence](https://docs.360dialog.com/docs/resources/phone-numbers/coexistence)).

**The route.** Meta only lets a Solution Partner or a Tech Provider connect a Business app number, so there are three ways in:

| Route | Provider fee | Time | Verdict |
| --- | --- | --- | --- |
| A coexistence provider with plain API access | About $12 to $59 a month for the number | Days | Start here |
| Mansa as its own Meta Tech Provider | None | Weeks: business verification, an app review with two demo videos, and a signup page to build ([Meta: become a Tech Provider](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers)) | Later, if the fee or full control matters |
| The coexistence module on the Odoo app store | One-time purchase | Its page lists a Meta Tech Provider under setup requirements ([module page](https://apps.odoo.com/apps/modules/19.0/whatsapp_coexistence)) | Skip for now |

Choose the provider with five checks:

1. It connects a number that is already on the WhatsApp Business app.
2. It forwards Meta's raw events to Mansa's own address: client messages, replies typed on the phone, contacts and chat history.
3. Its sending API follows Meta's Cloud API format, so the agent service is not tied to it.
4. The WhatsApp account stays in Mansa's own Meta business portfolio.
5. It bills month to month, passes Meta's fees through, and says in writing how the number can move later.

360dialog is the established option: a Meta Solution Partner from €49 per number a month, with phone replies and history sync documented ([pricing](https://360dialog.com/blog/whatsapp-coexistence/), [docs](https://docs.360dialog.com/docs/resources/phone-numbers/coexistence)). Lighter API-first providers exist, such as Dualhook at $12 a month by its own comparison ([Dualhook](https://dualhook.com/best-whatsapp-coexistence-providers)). Run the five checks before trusting one with the sales number.

**What it costs to send.** Meta's fees for messages to Panama numbers, on the rate card effective October 1, 2026 ([rates by country](https://usewhapi.com/whatsapp-api-pricing/)):

| Message | Meta's fee |
| --- | --- |
| Sent from the Business app or WhatsApp Web | Free |
| Agent reply within 24 hours of the client's last message | First 1,000 a month free, then $0.0113 each |
| Utility template, such as "your quotation is ready" | $0.0113 |
| Marketing template, such as a check-in or a promotion | $0.0740 |

The saleswoman's own messages stay the default. The agent sends through the API when that saves her time.

**How it links to Odoo.** The link is a part of the agent office module, with the agent service in the middle:

| In Odoo | What it does | Cost per message |
| --- | --- | --- |
| WhatsApp tab on the contact, the opportunity and the quotation | Shows the whole conversation: client messages, replies from the phone, agent messages | None |
| "Write on WhatsApp" button | Opens the client's chat with the draft typed in, and the saleswoman sends it from the app | Free, at any time, with no template |
| "Send by WhatsApp" button | Sends the message or the quotation PDF from the sales number through the API. A person's click is the approval, and a send the agent starts waits for one. Free text goes within 24 hours of the client's last message, an approved template outside | Meta's fee |

Odoo's own WhatsApp app is left out for now. Its documentation says WhatsApp Business app accounts are not compatible, and it asks for the Meta app's own ID, secret and token, which a provider does not hand over ([Odoo WhatsApp](https://www.odoo.com/documentation/19.0/applications/productivity/whatsapp.html)).

**Sending a quotation PDF from Odoo.** The "Send by WhatsApp" button on a quotation delivers the PDF from the sales number without leaving Odoo:

1. The saleswoman opens the quotation and presses the button. She sees the client's number, the PDF and a short message she can edit. Her click is the approval.
2. Odoo produces the same PDF it attaches to quotation emails and hands it to the agent service.
3. The agent service uploads the file to WhatsApp and sends it as a document message, with the file name and her message as the caption ([Meta: document messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/document-messages)).
4. If the client wrote in the last 24 hours, it goes as a normal message. If not, it goes inside an approved template that carries the PDF in its header, such as "Hola Laura, aquí está la cotización que nos pediste" ([Meta: template components](https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/components)).
5. The client receives it from the same Mansa number, and it also shows in the chat on the Business app, so the conversation continues on the phone.
6. Odoo marks the quotation as sent, logs the message on the quotation and the opportunity, moves the card to Cotización enviada, and starts the check-in clock.

The quotation template is submitted as a utility template, since it answers a request from the client. Meta decides the final category, so the fee outside the 24 hours is $0.0113 as utility or $0.0740 as marketing. The "Write on WhatsApp" button cannot attach a file. For a quotation it carries the link to the online version instead.

**Steps.**

1. **Check the number.** Update the WhatsApp Business app on the main phone to version 2.24.17 or later. Settle the display name. Save the recipients of any broadcast list. Turn off in-app marketing messages and disconnect the number from the Meta Business Suite inbox, since either can block the connection.
2. **Check the Meta side.** Mansa Furniture Inc's business portfolio exists, is verified, has Gabriel as admin and a card on file for Meta's message fees.
3. **Build the receiver first.** The agent service gets a public HTTPS address that stores every event and answers at once. It must be live before connecting, because Meta sends the chat history only once, within 24 hours.
4. **Subscribe to the provider** and point the number's events at the agent service.
5. **Connect, outside showroom hours.** Run the provider's signup, choose the option for a number on the WhatsApp Business app, scan the QR code from the app on the main phone, and agree to share the chat history.
6. **Start the contacts and history sync** right away and keep the app open until it ends. Up to 180 days of one-to-one chats arrive.
7. **Link the devices again**, with WhatsApp Web on the showroom computers.
8. **Test the three directions.** A client message reaches the agent service. A reply typed on the phone arrives too. A message sent through the API shows in the app.
9. **Submit the templates** in Spanish for Meta's approval: check-in, 30-day message, quotation with its PDF, appointment reminder, promotion.
10. **Clean the phone numbers in Odoo.** Every contact's mobile goes to international format, so a chat finds its contact and its opportunity.
11. **Add the WhatsApp tab and the two buttons** to the agent office module, on a staging branch first.
12. **Turn on the funnel rules.** The agent starts creating and moving cards from the chat events.
13. **Tell the team.** From the day it connects, every chat on the sales number is copied to the agent service, so personal chats stay off that number.

To keep it running, the app stays installed and in daily use on the main phone, and the agent alerts Gabriel if replies from the phone stop arriving.

**Needs approval for:** every message to a client, which the saleswoman sends herself or approves for the agent to send, any discount, the client list and message of each promotion, and every first contact with a B2B prospect.

**Never does:** write to a client without approval, change a price, claim urgency or stock that is not real, keep writing to a client who said no, or log in to or automate a LinkedIn account.

**Measured by:** quotation conversion rate, average days to close, quotations with no follow-up after 3 days, open cards with no next step, chats unanswered after one business day, promised follow-ups done on their date, sales won from promotion outreach, new qualified leads and B2B meetings per month.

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
