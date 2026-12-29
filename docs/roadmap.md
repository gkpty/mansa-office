# Mansa Office roadmap

What each agent does today and what comes next. Tick a box when its feature is live. The roadmap page in the office app reads this file, and each agent's page under `docs/agents/` describes its features in full.

- `## Name: id` is an agent. The id matches `lib/agents.ts`. `## Platform` is the foundation every agent shares.
- `### Epic` is one area of the agent's job, named like its section in the agent's guide.
- `#### Sprint N: name` is a milestone: the features that ship together. N is the build order, and one sprint can span several agents and the platform.
- `- [ ]` is a planned feature and `- [x]` is a live one. A feature belongs to the nearest heading above it.
- Features directly under an epic, or under `#### Backlog`, are not scheduled. To schedule them, move them under a new `#### Sprint N: name` heading.
- A paragraph under a heading is its description.
- Status is never written by hand. A sprint, an epic or an agent is live when all its boxes are ticked, in progress when some are, and planned when none are.

## Platform

### Office app

The Next.js app on Vercel: the office view, each agent's panel, approvals and this roadmap.

#### Sprint 0: Office front end

- [x] Office view with the nine agents at their desks, a hover card, and a panel with tasks and a chat
- [x] API routes with mock replies, behind one function to swap for the agent service

#### Sprint 1: Pablo's first run

- [ ] Sign-in, so only Gabriel can open the office
- [ ] Upload a file in an agent's chat
- [ ] The office app calls the agent service in place of the mock
- [ ] Plan view: what the agent proposes to do, with its questions
- [x] Roadmap page that reads this file

#### Sprint 2: Approvals

- [ ] Approve, reject or correct a plan from the agent's panel
- [ ] Run status and results in the panel, with links to the Odoo records

#### Backlog

- [ ] Run history per agent, in place of the static task list
- [ ] One-off tasks assigned to any agent from its chat
- [ ] Each agent's numbers in its panel, from "Measured by" in each agent's guide

### Agent service

The Python service that runs the agents. The office app and WhatsApp both talk to it.

#### Sprint 1: Service skeleton

- [x] Python service with FastAPI, settings from environment variables, tests and linting
- [ ] Runs stored in Postgres: agent, task, input file, state, plan and result
- [ ] Endpoints to start a run with a file and to read a run
- [x] Shared secret between the office app and the service
- [ ] API schema exported, with TypeScript types generated for the office app

#### Sprint 2: Approvals and execution

- [ ] Endpoint to approve, reject or correct a plan
- [ ] An approved plan runs in the background, step by step, and resumes after a failure
- [ ] Deployed as a container with HTTPS, with separate staging and production settings
- [ ] Errors reported with the run they belong to

#### Backlog

- [ ] Scheduler for the daily, weekly and monthly tasks
- [ ] Free text in a chat routed to the agent's known tasks
- [ ] Handoffs between agents through shared records, as in "Handoffs between agents" in [Platform](platform.md#handoffs-between-agents)

### Odoo layer

Everything the agents read from and write to Odoo passes through here.

#### Sprint 1: Read access

- [ ] Odoo user and API key for the agents, limited to what the live features need
- [ ] Client for Odoo's JSON-2 API, pointed at the staging database by default
- [ ] Lookups: products by internal reference, barcode and vendor code, plus vendors, categories, kit BoMs and packagings

#### Sprint 2: Writing safely

- [ ] Dry-run mode: every write can report what it would do without doing it
- [ ] The same input never creates a record twice
- [ ] Every write leaves a note on the record with the run that made it
- [ ] Create products, vendor price lines, kit parts, kit BoMs and packagings

#### Sprint 3: Orders and images

- [ ] Create purchase orders in draft
- [ ] Set product images

#### Backlog

- [ ] Agent office module in Odoo: team directory, action log, approvals and KPIs, as in "The Odoo module" in [Platform](platform.md#the-odoo-module)
- [ ] Autonomy level per action: does it, prepares, recommends
- [ ] Approved actions run under the approver's own Odoo user
- [ ] Publish the asset SDK to PyPI as `mansa-asset-sdk`, then use it in the service in place of Pablo's own photo optimiser ([steps](modules/external/asset-sdk.md#publishing-to-pypi))

### Claude layer

The calls to Claude that read files and turn them into structured data.

#### Sprint 1: Reading files

- [ ] Anthropic client with the model, tokens and cost logged per run
- [ ] Answers returned as structured data and checked against a schema
- [ ] PDF files sent to Claude as documents
- [ ] Excel files parsed in code and sent to Claude as text
- [ ] Prompts and schemas kept in the repo, each with test files

#### Backlog

- [ ] Photos and voice notes as input
- [ ] Each agent's own instructions, limits and tone

### Google layer

Sheets, Drive and photo handling, through the asset_pipeline library.

#### Sprint 1: Package and Sheets

- [ ] asset_pipeline packaged as an installable library with versions, holding no ids or secrets
- [ ] Installed in the agent service from the private repo at a tagged version
- [ ] Read the purchasing sheet: products, shipments and multibox products tabs

#### Sprint 3: Drive and photos

- [x] Find a SKU's photo folder under the supplier folders in Drive (the service's `google_drive.py`, for now)
- [ ] Optimise a photo for Odoo

#### Backlog

- [ ] Published to a package index, if installing from the repo becomes a limit

### WhatsApp channel

The office number the team writes to, as in "How it is built" in [Platform](platform.md#how-it-is-built).

- [ ] Office WhatsApp number on the WhatsApp Business Platform
- [ ] Each person's messages routed to the agent for their role
- [ ] First message templates approved by Meta
- [ ] Approvals answered with a button on WhatsApp
- [ ] The four patterns live on WhatsApp: capture, ask, nudge, report

## Pablo: purchasing

Keeps best sellers in stock and keeps products nobody wants out of the next container.

### Purchase order upload

Gabriel opens Pablo in the office and says he wants to upload a new order for a supplier (for example S4) into Odoo. Pablo asks for the proforma invoice and any reference files (container loading list, order sheet), then walks through six steps, waiting for Gabriel's answer at each. The purchasing sheet is the source of truth: Pablo fixes it first, then uploads from it.

1. **Match**: line up the documents with the purchasing sheet by supplier code and finish; products missing from the sheet are drafted as new rows at the end.
2. **Check the sheet**: list every error and typo with a proposed fix; Gabriel accepts or rejects each; Pablo writes the accepted ones.
3. **Odoo products**: show what will be created (products, vendor prices, kit parts and BoMs, packagings); on confirmation, create them.
4. **External materials**: ask which products used materials bought from other vendors (such as fabric drop-shipped to the factory), with quantities and costs; build their BoMs and the product cost from the supplier's price, the materials and their charges.
5. **Draft purchase order**: from the confirmed proforma invoice.
6. **Landed costs**: ask for shipping, import duties, local charges, handling, transport and any other cost, and add them to the order.

Confirming the bill, the receipt and storage stay with Gabriel in Odoo.

#### Sprint 1: Read order documents and check them

- [x] Take an Excel file or a PDF uploaded in Pablo's chat
- [x] Tell a container loading list, an order sheet and a proforma invoice apart
- [x] Read the header: supplier, reference, date, currency, subtotal, total, deposit, balance, incoterm and delivery
- [x] Extract every line: supplier code with its finish suffix, name, description, quantity, both prices, product size, and every carton size
- [x] Work out multibox products and cartons holding several pieces from the carton rows
- [x] Check the arithmetic: line totals, the subtotal, charges against the total, and the deposit against the payment terms
- [x] Line a document up with the purchasing sheet by supplier code and finish, and ask when the codes cannot tell one model's finishes apart
- [x] Pair one model's finishes with document lines by their fabric and name when the sheet's codes lack the finish suffix
- [x] Report the differences: lines new to the sheet, sheet rows missing from the document, sizes, prices and finish codes
- [x] PMA order 3 (container loading list, order sheet, PI 002433) runs as test files, with the expected findings saved

#### Sprint 2: The purchasing sheet is right

- [x] Rule checks with a proposed fix: duplicate SKUs and barcodes, category spellings, subcategory against the SKU prefix, the product noun in the name, a sibling's material left in a name, shared supplier codes, sizes and prices against the document, product cost against factory cost plus fabric, cartons against the multibox tab, the external fabric flag against its amount and cost
- [x] Spelling and wording check by Claude on names and fabric names, checked against the rows before it is shown
- [x] Google service account for the service, with edit access to the purchasing sheet
- [x] Read the supplier's rows and the multibox tab straight from the sheet
- [x] Write the fixes Gabriel accepts, cell by cell, and re-check; a rejected fix is not asked again
- [ ] From a container loading list or PI, draft a row for each product not yet in the sheet and append it at the end
- [ ] Draft SKUs, names and barcodes by Mansa's rules: category prefix, collection, material and finish; barcode from the SKU's abbreviations
- [ ] Map supplier material codes to Mansa material names, such as GENUS #4271 to Nebbia tan leather
- [ ] Generate the order sheet for the supplier from the approved rows

#### Sprint 3: Products into Odoo

- [x] Plan from the sheet rows with nothing written: each step says create, exists or question
- [x] Products with name, internal reference, barcode, category (learned from the products already in Odoo) and cost; kit parts not sold or bought alone; kit BoMs; "Box of N" packagings
- [x] Vendor price line: supplier, full vendor code, price and currency
- [x] Product photo: the first photo in Drive at `products/<supplier>/<sku>/photos`, also added to products created without one; a photo already in Odoo is kept
- [x] Hold a step back with its reason: duplicate barcode, box count against the multibox tab, missing vendor, category or Manufacturing app
- [x] Running the same plan twice creates nothing twice, and every new record gets a note with its run
- [ ] Run it on the staging database, then production
- [ ] Report what was created, what already existed and what was held, with links

#### Sprint 4: External materials and product cost

The sheet's fabric amount and cost are only an entry; the real cost comes from the documents. Pablo asks for them and works it out.

- [x] Ask which products used fabric or other materials bought separately, including every product whose "External fabric" flag is blank
- [x] Ask for the factory's fabric consumption per product, the fabric supplier's order (amount sent to each factory and its cost), the fabric's shipping invoice and its import duties, and read them; corrections in plain words go into Pablo's notes and he matches again
- [x] Landed cost per metre or square foot of each fabric: price, plus shipping spread per unit across the shipment (as the external fabrics tab does), plus duties and other charges spread by value
- [x] Fabric cost per product: consumption × landed cost, so products pay only for what they use
- [x] Ask about each fabric with leftover: keep it as stock, or spread its cost over the products that use it (the factory may keep it, or the pieces may be unusable)
- [x] Flag shortages (the order needs more than was sent), fabrics with no order, and consumption in a different unit from the purchase
- [x] Propose fixes to the sheet's fabric amount, fabric cost, External fabric flag and Product Cost from the worked-out costing
- [x] Units: fabric stocked in m² (a roll metre = its width, 1.40 m unless the invoice says), leather in ft² (m² converted)
- [x] New material vendors and materials as rows in the suppliers and upholstery tabs
- [x] In Odoo: units, material vendors, a product per material with its vendor price, a draft purchase order per material invoice dropshipped to the factory
- [x] Subcontracting BoM in Odoo: the supplier assembles, the fabric is a component supplied to them; product cost = supplier price + fabric at landed cost
- [x] Kits: each part bought from the factory at its share of the kit's price, with its share of the material in a subcontracting BoM (split like the price, or by the multibox tab's optional "fabric share" column)
- [x] Show the cost build-up per product before writing anything

#### Sprint 5: Draft purchase order and landed costs

- [x] A kit with bought material is ordered from the factory as its parts, not the kit: Odoo receives a kit as its parts but starts no subcontracting for them (tested on staging, P00033), while a part ordered directly does (P00034)
- [x] Create the purchase order in draft from the confirmed proforma invoice: supplier, reference, currency, every line, and the extra charges as notes
- [x] Reply with the link to the draft order, and its total against the supplier's total
- [x] Estimate the landed costs from the forwarder's freight quotation and the duty and ITBMS rates Gabriel gives for the order, by kind of cost and per product
- [x] Write the estimate as a draft landed cost on the order's receipt, on Mansa's landed-cost products
- [x] Read booking confirmations, bills of lading and arrival notices; set the order's expected arrival
- [x] Reminders in the chat and by email: draft order not confirmed, two weeks, one week and two days before arrival, on the day, and bills missing after arrival
- [x] Replace the estimates with the real bills (duties, customs, transport, handling) as they come, in any currency at the bill's date
- [ ] Try the purchase order, arrival and landed-cost steps on staging with a real order
- [ ] Use the packaging on the lines bought by the carton (Odoo 19 has no packaging on purchase lines; find its replacement)

#### Sprint 6: The conversation in the office

- [x] Pablo's chat in the office talks to the service: messages, file uploads and the current step
- [x] Fix lists and plans shown as cards Gabriel accepts or rejects line by line
- [x] The order's state is kept between messages, so Gabriel can stop and come back
- [x] Find each new product's photo folder in Drive and set the main photo in Odoo
- [x] Sort a shared folder of photos into each SKU's folder: by file or folder name, else by looking at the photo; originals to og-photos, optimised copies to photos
- [ ] Save optimised copies in Drive: needs the products folder in a shared drive, or domain-wide delegation for Pablo's service account

#### Backlog

- [ ] Take the same files from WhatsApp or email
- [ ] Check the whole sheet on a schedule, not only an order's rows

### Demand

- [ ] Sales velocity per SKU, with best-seller and slow-mover rankings
- [ ] Weeks of cover and forecast stockout date per SKU
- [ ] Reorder proposals: what, how many, and the order-by date given production and transit time
- [ ] Lost-sales log: products customers asked for while out of stock
- [ ] Demand uplift from the marketing calendar and seasonality
- [ ] New product sell-through at 30, 60 and 90 days after arrival
- [ ] Discontinue candidates, passed to marketing for clearance or a drop

### Orders

- [ ] Draft orders by supplier in the purchasing sheet format, respecting minimums
- [ ] Container fill: the SKU mix that fills a container by volume
- [ ] Cash check with finance: does the order fit this month's open-to-buy
- [ ] Supplier emails: quote requests, confirmations, follow-ups
- [ ] Order tracking: production status, departure and arrival dates; update the expected arrival in Odoo
- [ ] Check the supplier's invoice and packing list against the order: quantities, prices, cartons
- [ ] Damage and shortage claims drafted to the supplier from operations' receiving log
- [ ] Made-to-order purchases: confirm the weekly grouped orders went out and chase vendors

### Suppliers and cost

- [ ] Supplier scorecard: on-time rate, quality claims, real against promised lead time, price changes
- [ ] Landed cost per SKU: factory cost, freight, duty; margin impact passed to finance
- [ ] Freight quote comparison
- [ ] Negotiation brief: price comparison across suppliers for similar pieces
- [ ] Test-order sizing for new designs, below minimum where possible
- [ ] New supplier research from trade fair exhibitor lists
- [ ] Sample tracking: requested, received, verdict

### Assortment

- [ ] Assortment gaps from site searches and customer requests
- [ ] Stock split between Panama and Miami for each shipment
- [ ] Showroom display rotation proposals

## Kenya: accounting

Keeps Odoo's books complete and matched to the bank, and reports every day what does not add up.

### Order to cash

- [ ] Check every confirmed sales order has an invoice; flag delivered but not invoiced, and invoiced but not delivered
- [ ] Check every invoice has its Digifact fiscal invoice and that totals match
- [ ] Match bank deposits, transfers and card settlements to Odoo payments
- [ ] Reconcile PowerTranz: each ecommerce charge against the Odoo payment, the settlement deposit and the gateway fee
- [ ] Check ecommerce orders and invoices carry the price the customer actually paid
- [ ] Track abonos: orders with a deposit, balance due, and whether the balance is paid before delivery
- [ ] Identify unknown deposits and ask the sales team who paid
- [ ] Receivables aging, with collection reminders drafted for the sales team to send
- [ ] Check every return has its credit note, refund and stock return

### Procure to pay

- [ ] Read vendor bills and expense receipts from a WhatsApp photo, email or Drive and create the draft in Odoo
- [ ] Three-way match: purchase order, receipt and bill
- [ ] Detect duplicate bills and unusual amounts
- [ ] Build the weekly payment batch for external providers, with its Banco General ACH file
- [ ] Track supplier advances on import orders: paid, shipped, balance pending
- [ ] Check freight, duty and customs costs are assigned to each shipment as landed cost
- [ ] Compare contractor installation bills with the amount charged to the client on each remodel
- [ ] Flag goods and services received with no vendor bill

### Bank and cash

- [ ] Full reconciliation of each bank account
- [ ] Code bank fees, card commissions and interest
- [ ] Compare cash sales and petty cash counts with Odoo
- [ ] Reconcile company card statements and chase missing receipts

### Month-end and compliance

- [ ] Run the month-end checklist: accruals, prepaid expenses, depreciation, cutoff
- [ ] ITBMS working papers for the external accountant: sales tax and purchase tax per period
- [ ] Compare inventory valuation with the general ledger
- [ ] Calculate sales commissions under the scheme: $50,000 team minimum, 3% and 5% rates, net of ITBMS, returns deducted
- [ ] Data hygiene: duplicate contacts, missing RUC, wrong tax on a line, wrong journal
- [ ] Assemble document packs for the accountant or an audit
- [ ] Weekly report to the accountant and to Gabriel: what was matched, what is missing, what needs a decision, with her feedback recorded

### Bank payments

- [ ] Payment checks: payee account taken from Odoo, new or changed accounts held for a phone check, duplicates blocked, every bill tied to a purchase order or a project budget line
- [ ] Approval request to Gabriel that releases the payment file to the accountant
- [ ] Bank statement matched to each paid batch

## Christopher: logistics

Gets every order delivered on the promised day in good condition, and warns early when that will not happen.

### Planning

- [ ] Delivery board for tomorrow and the week, built from pickings by scheduled date
- [ ] Route plan: stop order, time windows, crew, load by volume, assembly time per product
- [ ] Capacity check when sales promises a date: is that day already full
- [ ] Customer confirmation the day before: time window, address, building rules, elevator
- [ ] Readiness check: tomorrow's orders picked, packed and quality-checked by the cutoff
- [ ] Multibox check: every box of a product is present before dispatch
- [ ] Zone grouping: Panama City, Panamá Oeste, carrier handoffs for other provinces
- [ ] Spot days with no deliveries and offer them to the moving service

### Live delivery

- [ ] Track GPS against the plan and keep an ETA per stop
- [ ] Late alert to you with options and the cost of each: resequence, call the client, move the last stop to tomorrow
- [ ] "On the way" and delay messages to the customer
- [ ] Detect long stops, idle time and off-route driving
- [ ] Check proof of delivery the same day: before and after photos, signed "Recibido satisfactorio"
- [ ] Close the delivery in Odoo once proof is complete
- [ ] Satisfaction follow-up and review request after delivery

### Warehouse

- [ ] Propose a "Transfer to showroom" when a display item sells
- [ ] Flag stuck pickings, negative stock and reserved items that are not available
- [ ] Cycle count plan, and comparison of counts with Odoo
- [ ] Inbound containers: arrival date, unloading crew, putaway plan
- [ ] Compare received goods with the packing list; log damage with photos for purchasing
- [ ] Cleanliness and organization audit from a weekly photo checklist

### Returns, warranty and installations

- [ ] Returns and exchanges: schedule the pickup and give the correct Odoo steps for the order's state
- [ ] Warranty claims: intake, photos, check against the warranty policy, proposed resolution
- [ ] Remodel projects: deliver and install furniture and equipment on the dates set by the project management agent

### Performance

- [ ] Scorecard per driver and crew: on-time rate, time per stop, proof completeness, damage, fuel
- [ ] Incentive amounts under the OTIF plan, calculated from the scorecard
- [ ] Fuel use against kilometres driven from GPS
- [ ] Vehicle maintenance schedule and expiry dates for insurance and permits
- [ ] Delivery cost per order, passed to finance

### GPS and route comparison

- [ ] Planned route line and drive time between stops, from a traffic-aware routing service
- [ ] Detours: positions far from the planned line for several minutes
- [ ] Time on site at each stop against the standard assembly time
- [ ] Traffic rechecked when a leg runs long, so a jam is not counted as a driver delay
- [ ] Exceptions sent to the coordinator as they happen, totals kept for the weekly scorecard

### Setup: Skydata live feed

- [ ] Two Skydata API keys: a setup key, and a read-only key for the agent
- [ ] The truck's unit id saved on its record in Odoo
- [ ] Webhook endpoint that stores every event and answers at once
- [ ] Objects drawn around Bodega Mañanitas and the showroom
- [ ] Endpoint registered for packs 1, 3, 21 and 26
- [ ] Arrival and departure times written on each delivery in Odoo
- [ ] Feed watch: alert after 10 minutes of silence during a route
- [ ] Each day closed from Skydata's list of stops and trips

### Delivery policy

- [ ] Give each new order a delivery day inside the 7 business days, grouping addresses by zone to fill each route
- [ ] Count the business days left per order and warn before any order passes day 7
- [ ] Draft the message that tells the customer their day and time window
- [ ] Count reschedules per order and flag the third request
- [ ] Price an express request and add the delivery line to the quotation
- [ ] Check the requested express slot against that day's route before the price is offered
- [ ] Report the share of express orders, express income against delivery cost, reschedules, and orders past day 7

### Express price calculator

- [ ] Express price as a delivery method in Odoo: base, kilometres, loading time and assembly time
- [ ] Rates proposed by finance from the real fuel, crew and truck cost per delivery
- [ ] The same price returned in quotations, the website checkout and the agents

### OTIF and the incentive plan

- [ ] Remind the coordinator to validate each pick, pack and deliver step in Odoo
- [ ] Check that inspection photos exist for every item, and flag visible damage or a missing box
- [ ] OTIF per delivery, week and month, naming the stage that failed and why
- [ ] Deliveries per day against last year's average, for the second incentive
- [ ] Collect assembly times on new furniture until each product has a standard time
- [ ] QR code and serial number per product, linking purchase date, inspections, returns and incidents
- [ ] Planning loop: send each collaborator the plan, collect their observation, and pass it to the coordinator to approve or adjust
- [ ] Late report to sales and projects
- [ ] Add tasks tagged logistics on sales orders and projects to the day plan

## Pia: sales

Keeps the Odoo CRM up to date, makes sure no client or quotation goes cold, turns promotions and stock into targeted outreach, and finds new projects for Mansa to furnish.

### The CRM funnel

- [ ] Seven columns created in Odoo CRM, with Ganado as the won stage
- [ ] Lost reasons loaded
- [ ] "Days to rot" set per column
- [ ] Opportunity fields added: check-in number, next contact date, date it entered Diferido, source
- [ ] Board loaded once from the last 3 months of quotations and chats
- [ ] Second pipeline for B2B projects
- [ ] Create the contact and the opportunity when a new client writes, with the source and the saleswoman
- [ ] Move the card when the evidence is clear: first reply sent, quotation sent, order confirmed, payment registered
- [ ] Ask the saleswoman when it is not clear, with one-tap answers: "Laura says she will decide in January. Move her to Cliente decidiendo until January 10?"
- [ ] Link each quotation to its opportunity, and create the opportunity when a quotation has none
- [ ] Move silent cards on schedule: to Diferido after the check-ins, to Lost after the 30-day message
- [ ] Keep a next step and a date on every open card
- [ ] Log the conversation on the card: client messages, replies from the phone and agent messages
- [ ] Update a card from a text or voice note: "mark the Pérez sofa as won"
- [ ] CRM check: cards with no next step, cards past their column's limit, quotations with no opportunity

### Quotations

- [ ] Morning list of open quotations per saleswoman, by age and value
- [ ] Create a quotation in Odoo from a text or voice note
- [ ] Answer stock, delivery date and express price questions while a quotation is being made
- [ ] Save a new contact from a chat into the CRM
- [ ] Flag open quotations affected by a price change, a stockout or an expiry date
- [ ] Ask why a quotation was lost and record the reason
- [ ] Turn abandoned website carts into leads for the team
- [ ] After delivery: thank-you, review request, and a prompt for the next purchase

### Follow-ups

- [ ] Unanswered chats: every client conversation where the client wrote last and nobody replied, oldest first
- [ ] Pending promises: when a client says "I will let you know next week", or the saleswoman promises to send something, set a dated reminder in Odoo and bring the case back on that day
- [ ] Quotations and proposals with no reply: a check-in drafted at 3, 7 and 14 days, each with a different angle
- [ ] Design help: when the client sends measurements, photos or a colour palette, check that the pieces fit and propose the piece, fabric and colour
- [ ] After the third check-in with no answer: move the card to Diferido, draft one more message 30 days later, and mark it Lost if that gets no reply

### Promotions and stock to push

- [ ] Promotion list: every client with a quotation from the last 3 months up to yesterday that includes a promoted item
- [ ] One personal message per client, naming the piece they asked about and its promotion price
- [ ] Promotion results: clients contacted, replies, quotations reopened and sales won
- [ ] Stock to push: items with high stock and no recent sales, each with the reason and the clients or open quotations it fits
- [ ] In-stock alternative: when a quotation includes a piece that is out of stock or made to order, suggest a similar piece that can deliver now
- [ ] Arrivals: when a container lands, list the clients who asked for those pieces or were quoted them while out of stock
- [ ] Last units: tell the saleswoman when a piece in an open quotation is down to its last units
- [ ] Win-back: lost quotations whose reason was price when the piece goes on promotion, or delivery time when it is back in stock

### Service and repeat business

- [ ] Speed to lead: alert when a new inquiry from the website or WhatsApp has waited more than 15 minutes during opening hours
- [ ] Product answers for the saleswoman: dimensions, materials, care, warranty and lead time, with photos and spec sheets from Drive
- [ ] Quotation check before it goes out: prices, stock, delivery type and fee, assembly, missing client data
- [ ] Complete the room: pieces that go with the quotation, such as chairs for a table, a rug, lighting or a side table
- [ ] Showroom appointments: propose times, confirm, draft the day-before reminder, and brief the saleswoman on the client's history
- [ ] Showroom visitors who signed in to the store Wi-Fi and agreed to be contacted become leads, each with a first message drafted
- [ ] Past clients: 6 and 12 months after a purchase, a reason to write, such as new arrivals that match what they bought or a referral ask
- [ ] Designers and architects: trade clients with no order in 90 days, with a new-arrivals note drafted for them
- [ ] Coaching note per saleswoman: the quotations most likely to close this week and the next step for each
- [ ] Lead source: record how each client found Mansa, passed to marketing

### B2B prospecting

- [ ] Scan for new developments, hotels, offices and furnished-rental projects that fit turnkey furnishing
- [ ] Project brief: developer, units, stage, delivery date, why it fits, and a score
- [ ] Target lists from web search: interior designers, architects, developers, hotels
- [ ] People in charge of each project from public sources, with the Sales Navigator search criteria and a shortlist to review
- [ ] Warm paths: names and companies matched against Odoo contacts, past clients and quotations
- [ ] Drafted first contact: LinkedIn invitation note, email or WhatsApp message asking for a meeting
- [ ] Research on a company or contact before a meeting
- [ ] Meeting kit: the turnkey presentation, similar past projects, and a first package idea for the building
- [ ] Follow-up reminders on every prospect, and an alert when a building nears delivery
- [ ] Log every prospect and conversation in the CRM

### Numbers

- [ ] Quotation conversion rate and average time to close, per saleswoman, channel and product, passed to finance
- [ ] Pipeline report for Gabriel: open value, expected closings, stuck quotations
- [ ] Team sales against the $50,000 commission minimum, and each saleswoman's commission so far
- [ ] End-of-day showroom log: visitors, interests, leads created
- [ ] Follow-up coverage per saleswoman: chats unanswered, promises due, and quotations past 3 days without contact
- [ ] First response time to new inquiries
- [ ] B2B pipeline: projects found, contacts made, meetings and proposals

### Setup: the sales number on coexistence, linked to Odoo

- [ ] Coexistence provider chosen against the five checks
- [ ] Receiver live on the agent service: stores every event and answers at once
- [ ] Sales number connected, with contacts and chat history synced
- [ ] Three directions tested: a client message, a reply from the phone, a message sent through the API
- [ ] Templates approved by Meta: check-in, 30-day message, quotation with its PDF, appointment reminder, promotion
- [ ] Phone numbers in Odoo cleaned to international format
- [ ] WhatsApp tab on the contact, the opportunity and the quotation
- [ ] "Write on WhatsApp" button that opens the chat with the draft ready
- [ ] "Send by WhatsApp" button that delivers the quotation PDF
- [ ] Funnel rules switched on from chat events

## Elizabeth: projects

Keeps every turnkey and remodel project on its handover date. It collects updates from the project manager, reports which projects are behind, and recommends how to finish on time.

### Odoo: the Mansa Projects module

The [Mansa Projects module](modules/odoo/mansa_projects.md) replaces the manual setup in odoo-config.

- [x] One module, `mansa_projects`, in torus-odoo: remodel projects from a sales order, vendor purchase orders and invitations, actas, CRM rules, showroom MTO, with tests in CI
- [x] Studio values copied into module fields on install; old rules archived
- [x] Daily follow-up activities on late and unscheduled tasks, and `mansa_snapshot` for Elizabeth
- [x] WhatsApp rules in `mansa_projects_whatsapp`, which installs itself with the WhatsApp app
- [ ] Install on staging and run the checklist, including the WhatsApp rules (Enterprise, not covered by CI)
- [ ] Task keys on the product categories
- [ ] Install Field Service and Sign; build the worksheet and Sign templates
- [ ] Install on production; after a quiet period, remove the old Studio fields and archived rules
- [ ] Decide invitation timing and what a vendor's decline does

### Setup and planning

- [x] Check a new project against its sales order: every item sold has a task, and no task exists without a sale
- [ ] Save the baseline schedule from start date and duration, so slippage can be measured
- [ ] Find the critical path: the tasks that decide the end date, often curtains at 12 to 14 days of manufacturing
- [ ] Long-lead check on day one: curtains, made-to-measure furniture and equipment already ordered
- [ ] Confirm vendor availability before a date is promised to the client
- [ ] Kickoff checklist: Acta de recibo signed, access, keys, building rules
- [ ] Draft the project quotation from the scope, using average costs and standard durations
- [ ] Shopping list per project: what to buy, from whom, needed by when
- [ ] Book each activity with its provider, such as curtains, panels and lighting

### Tracking

- [x] Morning status in the office app and by email
- [x] List the sales orders that could become projects, and set one up from the list
- [ ] Morning update request to the project manager
- [x] Record answers in the Odoo tasks (from the office app; WhatsApp still to do)
- [ ] Reminder at the cutoff, then escalation to you
- [ ] Cross-check the reported status against evidence: photos, completed pickings, vendor bills received
- [ ] Track purchases against the tasks that need them: will the equipment arrive before its installation date
- [ ] Vendor reminders the day before each installation
- [ ] Request a photo for each completed task
- [ ] Spot the same installer booked on two projects at once
- [ ] Punch list of pending details before the Acta de entrega
- [ ] Inspection reminders at each milestone, with the result and photos recorded on the task
- [ ] Flag sales orders, purchases and expenses that carry no project tag

### Reports and recommendations

- [x] Status per project: on track, at risk or behind, with days of slack and forecast against promised end date
- [ ] Early warning: tasks that must start within a few days to hold the date and have not started
- [ ] Behind-schedule report: which task, how many days lost, the cause, who owns it
- [x] Recovery options with the cost and effect of each: run tasks in parallel, add a crew, swap vendor, resequence, weekend work, partial handover (the chosen one is recorded, not applied)
- [ ] Portfolio report across all active projects
- [ ] Client progress update, drafted for the project manager to send
- [ ] Change requests mid-project: effect on date and price

### Closing and learning

- [ ] Handover readiness check and Acta de entrega signature request
- [ ] Planned against actual duration per task type, to correct the durations in the project template
- [ ] Quoted against actual cost per project, passed to finance
- [ ] Vendor scorecard: on-time arrival, no-shows, rework
- [ ] Run the same loop for internal projects kept in Odoo, such as an event or a country launch
- [ ] Average cost per activity type from finished projects, to price the next quotation

## Finbert: finance

Forecasts how much cash Mansa will have each week for the next 13 weeks, and recommends what to do to have more. Finance is advisory: it executes nothing in any system.

### Cash

- [ ] Cash position across all accounts
- [ ] Rolling 13-week cashflow forecast: customer balances due, deposits, supplier payments, payroll, rent, taxes, ads
- [ ] Forecast against actual, with the reason for each miss
- [ ] Low-cash alert naming the week and the cause
- [ ] Scenarios: a container delayed, a slow month, an order brought forward, a new hire
- [ ] Which supplier payments to schedule in which week
- [ ] Sales projection: active quotations multiplied by the closing rate, set against current sales

### Working capital

- [ ] Cash conversion cycle: days of inventory, days receivable, days payable
- [ ] Cash tied up in stock with no sales in 90 and 180 days, passed to marketing as a clearance list
- [ ] Open-to-buy: how much purchasing can commit each month
- [ ] Ad budget ceiling for marketing, based on cash and margin
- [ ] Check customer deposits cover the cost of made-to-order purchases
- [ ] Supplier terms review: who takes 100% in advance, where a deposit and balance split is worth negotiating
- [ ] Size a credit line or other financing against the forecast

### Profitability

- [ ] Monthly profit and loss pack with plain-language commentary
- [ ] Margin by product, category, supplier and channel (showroom, ecommerce, projects, Miami), using landed cost
- [ ] Turnkey project profitability: quoted against actual cost per project
- [ ] Promotion impact for drops and seasonal sales: margin given up against sales gained
- [ ] Pricing review: products whose landed cost rose or whose margin fell below target
- [ ] Delivery cost per order: fuel, crew, truck
- [ ] Profitability of service lines: remodeling spread, moving, cleaning
- [ ] Break-even tracking: fixed costs against gross margin, month to date

### Planning

- [ ] Annual budget draft and monthly budget against actual
- [ ] Cost review with recommendations: subscriptions, salaries, marketing spend, hosting, any line growing faster than sales
- [ ] Launch model for a new country: cost to enter and payback period
- [ ] Investment cases: a second truck, a hire, a showroom change
- [ ] KPI scorecard for the partners

## Ariel: website

Finds where visitors get stuck or leave on mansafurniture.com and proposes specific changes that can be tested.

### Behaviour

- [ ] Traffic and conversion report by source, device, language and country
- [ ] Funnel drop-off: landing, product page, add to cart, checkout, payment
- [ ] Product pages with many views and few cart adds or WhatsApp taps
- [ ] Session recording review: rage clicks, dead clicks, scroll depth
- [ ] On-site searches, including those with no result
- [ ] Cart abandonment: step, value, list passed to marketing
- [ ] WhatsApp button taps against chats actually started
- [ ] Payment failures by card type and error
- [ ] Mobile against desktop, and English against Spanish pages

### Proposals

- [ ] UI change proposals, each with evidence, a mockup, expected impact and effort
- [ ] Code change on a branch with a preview link
- [ ] A/B test design and results readout
- [ ] Headline and button copy tests with the blog writer
- [ ] Check each proposal against the site's design direction
- [ ] Before and after measurement of every shipped change
- [ ] Open each accepted proposal as a GitHub issue in the current sprint, for Gabriel to approve and merge

### Technical health

- [ ] Checkout smoke test and uptime check
- [ ] Broken links, 404 pages and browser errors
- [ ] Stock and price consistency between the site and Odoo
- [ ] Page speed and image weight per page
- [ ] Tracking audit: events firing and conversions reaching Google Ads and Meta
- [ ] Technical search audit: indexing, sitemap, language tags for English and Spanish, structured data
- [ ] Hosting cost and usage watch
- [ ] Accessibility check
- [ ] Reference site watch for new patterns worth adopting

## Camila: marketing

Turns ad spend into sales verified in Odoo, and moves stock that is not selling.

### Analysis

- [ ] Spend and results check, with anomalies flagged
- [ ] Campaign review: spend, cost per result and Odoo-verified revenue per ad set
- [ ] Attribution chain: ad, then WhatsApp chat or site order, then Odoo quotation, then sale
- [ ] Lead quality: chats that became quotations against chats that only asked
- [ ] Creative fatigue and winning creatives
- [ ] Performance by country and channel
- [ ] Competitor ad watch
- [ ] Tracking audit: UTMs, pixel and conversion events reaching Meta and Google
- [ ] Monthly marketing report against budget

### Campaigns

- [ ] Slow-stock campaigns: pick products with stock and low sales, build paused ad sets with photos from Drive
- [ ] Pause ads for products that ran out of stock
- [ ] New-arrivals campaign when a container lands
- [ ] Budget shifts between ad sets and channels
- [ ] Retargeting audiences: site visitors, abandoned carts, past customers
- [ ] Google Search upkeep: keywords, negative keywords, wasted search terms
- [ ] Product feed health for catalog ads
- [ ] Drop campaigns: plan, countdown, ads, results readout
- [ ] Seasonal calendar with a proposal six weeks before each date
- [ ] Paid promotion for blog articles that perform

### Content and channels

- [ ] Instagram calendar, captions and best posting times
- [ ] Ad copy variants and creative briefs in brand voice, English and Spanish
- [ ] Email and WhatsApp broadcasts to customers and store Wi-Fi sign-ups
- [ ] Customer segments from Odoo: repeat buyers, project clients, lapsed customers
- [ ] Outreach sequences for interior designers and architects
- [ ] Google Business Profile posts and review replies
- [ ] Results per influencer or collaboration
- [ ] Event plans and results

## Lucius: blog

Publishes articles that read like the ones you wrote and bring search traffic. It starts from your idea plan and your existing articles, then proposes its own ideas.

### How it grows into the role

- [ ] Style guide written from the existing articles and corrected once by Gabriel
- [ ] Articles written from Gabriel's idea list, in his order
- [ ] Proposals weighted toward the articles that bring traffic and sales

### Writing

- [ ] Article draft in house style, English
- [ ] Spanish version written with the glossary, not translated word for word
- [ ] Diagrams: brief and drawn version for each technical concept
- [ ] Fact-check of every technical claim, with sources listed for you
- [ ] Search package: title, description, URL, headings, structured data, image alt text
- [ ] Internal links to products, material pages and related articles
- [ ] Photo selection from the product folders in Drive
- [ ] Upload to the site as a draft, published only after approval

### Planning and upkeep

- [ ] Monthly idea proposal, as described above
- [ ] Editorial calendar
- [ ] Refresh older articles that are losing traffic
- [ ] Flag articles that mention discontinued products
- [ ] Broken link check
- [ ] Report per article: traffic, ranking, sales it assisted

### Beyond the blog

- [ ] Turn each article into an Instagram carousel, a reel script and a newsletter, handed to marketing
- [ ] Guide articles for mueblespanama.com
- [ ] Product descriptions and catalog copy in the same register
- [ ] Buying guides, care cards, FAQ and service page copy
