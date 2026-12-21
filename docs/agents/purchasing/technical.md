# Pablo: how it is built

How the purchasing agent works inside: the pieces, the conversation's stages, what each integration does, and the rules the code keeps. For how to use him, see the [user guide](guide.md).

## The pieces

```mermaid
flowchart LR
  app["Office app (Next.js)<br/>Pablo's chat and cards<br/>components/ConversationChat.tsx"]
  api["App API routes<br/>app/api/agents/[id]/conversations"]
  svc["Agent service (FastAPI, Python)<br/>service/src/mansa_agents"]
  db[("Conversations<br/>SQLite here, Postgres later")]
  claude["Claude API<br/>reads documents and photos"]
  odoo["Odoo 19<br/>JSON-2 API"]
  sheets["Google Sheets<br/>Mansa Purchasing"]
  drive["Google Drive<br/>products/ photos"]
  fx["currency-api<br/>daily reference rates"]
  smtp["SMTP<br/>reminder emails"]
  app --> api -->|"X-Office-Secret"| svc
  svc --- db
  svc --> claude
  svc --> odoo
  svc --> sheets
  svc --> drive
  svc --> fx
  svc --> smtp
```

- **Office app.** The chat posts messages and files to `/api/agents/purchasing/conversations/[cid]/messages` and card buttons to `…/actions`. Those routes forward to the service with the shared secret (`lib/agent-service.ts`, `AGENT_SERVICE_URL` and `OFFICE_SHARED_SECRET`). The chat polls the conversation until `busy` is false.
- **Agent service.** Each message or button runs one turn in the background (`main.py`): it loads the conversation's state, runs Pablo's handler, and saves the replies and the new state. A failed turn is reported in the chat, and a restart releases conversations left busy.
- **Claude reads, code decides.** Claude only reads documents, photos and Gabriel's free text into typed structures. Matching rules, units, currency, costs, what to write and when are all code, tested with fakes.

## The conversation

The state is plain JSON on the conversation row. `stage` says where the order is; the rest holds what Pablo has read and decided.

| Stage | Module | Waits for | Moves on when |
| --- | --- | --- | --- |
| `start` | `order_chat.py` | The supplier | A supplier from the suppliers tab is named |
| `awaiting_files` | `order_chat.py` | The order documents | Files arrive and are read |
| `sheet_review` | `order_chat.py` | Fixes ticked, Apply, Continue | No fixes left, or Continue |
| `odoo_review` | `order_chat.py` | Write to Odoo | Products written |
| `external_materials` … `materials_odoo` | `materials_chat.py` | Material documents, answers, Write materials | Materials written, or "no" |
| `done` → `purchase_order` | `shipment_chat.py` | Create the draft purchase order | The order exists in Odoo |
| `landed_estimate` | `shipment_chat.py` | Freight quote and rates, Write the landed costs | The estimate is in Odoo, or "skip" |
| `shipment` | `shipment_chat.py` | Forwarder documents and bills | Stays here: reminders run from it |

Photo sorting is a side step at any stage once the order's SKUs are known: a Drive folder link in a message starts it (`photo_sort.py`), and it returns to the stage it came from.

Main state keys: `supplier`, `documents` (the order's extractions), `order_skus`, `fixes`, `rejected`, `created`, `materials`, `notes`, `rates`, `po` (`id`, `name`, `state`, `created`), `logistics_docs`, `quoted`, `estimate_inputs`, `estimates`, `actual_costs`, `shipment` (`eta`, `etd`, `containers`, `vessel`, ports, `arrived`), `reminders_sent`, `photo_sort`.

## Modules

| File | Does |
| --- | --- |
| `claude/reader.py`, `claude/schemas.py` | Reads an order document into `PurchaseOrderExtraction` |
| `claude/typos.py` | Finds typos in the order's sheet rows |
| `claude/materials.py` | Reads material documents; matches them to the order; understands Gabriel's replies |
| `claude/logistics.py` | Reads freight quotes, bookings, B/Ls, arrival notices and cost bills into `LogisticsDocument` |
| `claude/photos.py` | Names the SKU a photo shows, from small copies |
| `files/excel.py`, `files/images.py` | Workbooks and CSVs as text; images for Claude; optimised product photos |
| `purchasing/purchasing_sheet.py`, `catalog.py` | Loads and writes the sheet's tabs; products and kit parts |
| `purchasing/sheet_check.py` | Pairs document lines with rows; the sheet rules and their fixes |
| `purchasing/odoo_upload.py` | Plans and writes products, photos, vendor prices, kits, packagings |
| `purchasing/materials*.py`, `fabric_cost.py` | Material costing, sheet changes, and the materials' Odoo plan |
| `purchasing/shipment.py` | Draft purchase order, expected arrival, landed costs: plans, writes and the money |
| `purchasing/reminders.py` | Which reminders are due for an order |
| `purchasing/photo_sort.py` | Sorting a folder of photos into SKU folders |
| `exchange_rates.py` | Daily reference rates |
| `notify.py` | Reminder emails |

## Integrations

### Claude

- Model from `CLAUDE_MODEL` (default `claude-opus-5-5`), through the Anthropic Python SDK with structured outputs (`messages.parse` with a Pydantic model), so every reply is typed. Effort is medium for reading and high for matching materials.
- PDFs go as documents, images as images (shrunk with Pillow to 2,000 px and 4.5 MB), workbooks and CSVs as text with row numbers.
- Readers copy what is printed and never compute; a refusal or a cut-off reply is reported, not guessed around.

### Odoo

- Odoo 19's JSON-2 API (`/json/2/<model>/<method>`), with an API key as bearer token and the database in `X-Odoo-Database` (`odoo/client.py`). Staging first: `ODOO_URL`, `ODOO_DATABASE`, `ODOO_API_KEY`.
- **Plan, then write.** Every write is planned first with reads only, shown as a card, and applied only when Gabriel presses its button. The plan is made again just before writing, so nothing is written from a stale view.
- **Safe to repeat.** Each step looks its record up again before creating it: products by `default_code`, purchase orders by vendor and vendor reference, landed costs by their description tag.
- **Only Pablo's records change.** Records he creates carry a "Created by Pablo" note in the chatter. Existing records without it are never updated.

What each stage writes:

| Stage | Odoo records |
| --- | --- |
| Products | `product.template` (storable), `product.supplierinfo` (factory price and code), kit parts and `mrp.bom` type kit, packagings, `image_1920` |
| Materials | `uom.uom` (m², ft²), vendors, material products and prices, draft `purchase.order` per invoice with the dropship operation type, `mrp.bom` type subcontract, `standard_price` |
| Purchase order | Draft `purchase.order`: vendor, `partner_ref` = proforma number, currency, lines; charges as `line_note` lines |
| Arrival | `purchase.order.date_planned` (the receipt follows it) |
| Landed costs | Draft `stock.landed.cost` on the order's incoming pickings, description `Pablo landed costs: <PO> (estimated or actual)`, one cost line per kind of cost |

#### Kits and subcontracting

Tested on staging (December 2026):

- A kit on a purchase order is received as its parts, priced by the kit BoM lines' `cost_share`, but **no subcontracting starts** for a part with a subcontract BoM (P00033).
- A part bought directly **does** start it: the receipt creates a subcontracting order that consumes the material, and the part is valued at its price plus the material (P00034, WH/SBC/00001).
- Selling the kit takes its parts out of stock, and the sale's cost is the parts' cost (S01371).

So a kit with bought material is bought as its parts: each part gets the factory as vendor at its share of the kit's price (`part_price` steps), the parts that use the material get a subcontracting BoM with their share of it (split like the price, or by the multibox tab's `fabric share`), and the purchase order lists the parts.

#### Landed costs

Each kind of cost goes on Mansa's existing landed-cost product, and that product's split method decides how Odoo spreads it:

| Kind | Odoo product |
| --- | --- |
| freight | International shipping |
| duty | Import Tariff |
| import_tax | Import Tax |
| customs, local_transport, handling | OTROS COSTOS DE IMPORTACION (else Other Costs) |
| insurance, other | Other Costs |

The mapping is `LANDED_PRODUCTS` in `shipment.py`. The estimate uses duty on CIF (goods plus freight plus insurance) and ITBMS on CIF plus duty, at the rates Gabriel gives for each order. Real bills replace the estimate of their kind (`merge_actuals`). A validated landed cost is never changed.

### Google Sheets

The purchasing sheet (`PURCHASING_SHEET_ID`) is read through the Sheets API with a service account (`GOOGLE_SERVICE_ACCOUNT_FILE`). The tabs used are products, multibox products, suppliers and upholstery. Writes are the cells of fixes Gabriel ticked, and new rows in the suppliers and upholstery tabs.

### Google Drive

- Photos live in `products/<supplier>/<sku>/photos` (finished) and `og-photos` (originals), under the folder `PRODUCTS_DRIVE_FOLDER_ID`. The service account needs Editor on it to sort photos, and on any folder Gabriel shares photos in.
- A service account has **no Drive storage**. It can create folders and move files (the owner stays the same), but a file it uploads in someone's My Drive is refused. To save optimised copies, either:
  1. move the products folder into a **shared drive** and add the service account as a Content manager; or
  2. set `GOOGLE_DRIVE_IMPERSONATE` to a Google Workspace user and allow the service account's client ID the scope `https://www.googleapis.com/auth/drive` under **domain-wide delegation** in the Admin console. Pablo then acts as that user, who owns the files.

  Without either, originals are still filed and Odoo gets optimised photos made on the fly.
- Photos sent to Odoo are optimised first (`optimise_photo`): upright, sRGB JPEG, 2,400 px long side, quality 85, camera metadata removed.

### Exchange rates

The daily reference rates of [currency-api](https://github.com/fawazahmed0/exchange-api), from two mirrors, cached per day. A document is converted at the rate of its own date; the balboa is taken at par with the dollar.

### Email

Reminders go to the chat and, when `SMTP_HOST` and `REMINDER_TO` are set, by email over SMTP with STARTTLS. With Gmail, use `smtp.gmail.com` on port 587 and an app password. A failed email is logged and never stops the reminder in the chat.

### Reminders

A loop in the service (`_remind_forever` in `main.py`) runs at start-up and then every three hours. It reads every purchasing conversation that has a purchase order, refreshes the order's state and receipt from Odoo, asks `due_reminders` what is due, posts it in the chat, and records each reminder's key so it is sent once. The service has to be running for reminders to go out.

## Settings

All in `service/.env` (never committed); `.env.example` lists them.

| Variable | For |
| --- | --- |
| `OFFICE_SHARED_SECRET` | The office app's calls |
| `DATABASE_URL` | Conversations |
| `ODOO_URL`, `ODOO_DATABASE`, `ODOO_API_KEY` | Odoo |
| `ANTHROPIC_API_KEY`, `CLAUDE_MODEL` | Claude |
| `GOOGLE_SERVICE_ACCOUNT_FILE`, `PURCHASING_SHEET_ID` | The purchasing sheet |
| `PRODUCTS_DRIVE_FOLDER_ID`, `GOOGLE_DRIVE_IMPERSONATE` | Photos |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `REMINDER_FROM`, `REMINDER_TO`, `OFFICE_URL` | Reminder emails |

## Tests

`cd service && uv run pytest`. The suite runs without any network: `tests/fake_odoo.py` is an in-memory Odoo, `FakeSheets` and `FakeDrive` stand in for Google, and Claude's readers are replaced with fixtures read from real PMA documents (`tests/fixtures/pma_order_3`). `uv run ruff check` and `uv run mypy src` keep the code clean and typed.

Changes that write to Odoo are tried on staging first, with records named `PABLO-TEST` when they are only for the test.
