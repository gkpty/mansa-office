# Pablo: user guide

Pablo is the purchasing agent. He takes a supplier order from the proforma invoice to the goods in the warehouse at their real cost. He checks the purchasing sheet, creates the products in Odoo, sorts their photos, works out what the fabric you buy adds to each product, drafts the purchase order, estimates and then records the landed costs, and reminds you as the container gets close.

He reads; you decide. Pablo never writes to the sheet, Drive or Odoo until you press the button on one of his lists, and he never confirms an order, validates a receipt, posts a bill or pays anyone. Those steps are yours, and each stage below lists them under **In Odoo, you**.

## The order, stage by stage

```mermaid
flowchart TB
  s1["1 · Order and products<br/>You send: proforma invoice, loading list, order sheet<br/>Pablo: fixes the sheet, creates products in Odoo"]
  s2["2 · Photos<br/>You send: a Drive folder link<br/>Pablo: sorts, optimises, files by SKU, adds to Odoo"]
  s3["3 · Materials you buy<br/>You send: consumption list, fabric invoices, their freight and duties<br/>Pablo: material POs, subcontracting BoMs, product costs"]
  s4["4 · Purchase order<br/>Pablo: a draft PO from the proforma invoice"]
  s5["5 · Landed cost estimate<br/>You send: freight quote, duty and ITBMS rates, local costs<br/>Pablo: draft landed cost on the order"]
  s6["6 · In transit<br/>You send: booking, B/L, arrival notice<br/>Pablo: expected arrival, reminders"]
  s7["7 · Arrival<br/>You send: the real bills<br/>Pablo: actual landed costs"]
  s1 --> s2 --> s3 --> s4 --> s5 --> s6 --> s7
```

| Stage | You send Pablo | Pablo does | In Odoo, you |
| --- | --- | --- | --- |
| [1. Order and products](#1-the-order-and-its-products) | Proforma invoice, container loading list, order sheet | Lines them up with the purchasing sheet, proposes fixes, creates products, kits, vendor prices, packagings | Check the new products: sales price, website, taxes |
| [2. Photos](#2-photos) | Link to a Drive folder of photos | Sorts them by product, optimises them, files them in each SKU's folder, sets the main photo | Check the photos on the products |
| [3. Materials you buy](#3-materials-you-buy-for-the-factory) | Factory's consumption list, fabric and leather invoices, their freight and duties bills | Works out each product's real cost; material POs to the factory, subcontracting BoMs, product costs | Confirm the material POs; record their bills |
| [4. Purchase order](#4-the-purchase-order) | Nothing new | A draft purchase order to the factory | Check it against the proforma invoice and confirm it; pay the deposit |
| [5. Landed cost estimate](#5-landed-cost-estimate) | Freight quotation; duty and ITBMS rates; local costs | Estimates every cost, by product; a draft landed cost on the order | Leave it as a draft |
| [6. In transit](#6-in-transit-arrival-date-and-reminders) | Booking confirmation, bill of lading, arrival notice | Sets the expected arrival; reminds you before it lands | Nothing until it arrives |
| [7. Arrival and real costs](#7-arrival-and-the-real-landed-costs) | The real bills for duties, customs, transport and handling | Replaces the estimates with the bills | Validate the receipt, record the bills, validate the landed cost |

You can stop at any point and come back: the conversation keeps where the order stands. One conversation is one order.

## Working with Pablo

Open Pablo from the office and start a conversation. Tell him which supplier the order is from (`S4`, or the supplier's name) and he asks for the files.

- **Files.** Attach with the paperclip: PDF, Excel (`.xlsx`), CSV, JPEG and PNG, up to 12 at once and 25 MB each. A phone photo of a paper invoice works if it is legible. Excel files are read sheet by sheet; CSVs in Chinese or Vietnamese encodings are fine.
- **Typing.** Enter or ⌘ Enter sends; Shift Enter starts a new line. Write as you would to a colleague: "the leather on the Shibuya is 1.2 m² per chair", "the factory kept the leftover", "skip the costs for now".
- **Lists.** Pablo's proposals come as cards. Tick what you agree with and press the button; anything you leave unticked stays as it is and isn't proposed again.
- **Questions.** Most of his questions are yes or no: answer with the buttons, add a comment where it helps, and send them all at once.
- **Foreign currencies.** An invoice in CNY, VND, EUR or any other currency is converted to dollars at the reference rate of the invoice's date. The card shows the rate used.
- **Start over.** Say "start over" or "new order" to drop the current one.

## 1. The order and its products

### You send

The supplier's **proforma invoice**, plus any of these that help Pablo pair lines with products:

| Document | Format | What Pablo takes from it |
| --- | --- | --- |
| Proforma invoice | PDF from the supplier | Reference, currency, each line's code, quantity, price, sizes; extra charges; deposit |
| Container loading list | Excel, yours | Supplier codes, pieces and cartons, product and carton sizes |
| Order sheet | Excel, in Mansa's format | SKU, supplier ref, dimensions, barcode |

A proforma invoice line, as Pablo reads it:

| Code | Description | Size (mm) | Qty | Unit price | Total |
| --- | --- | --- | --- | --- | --- |
| PMA420171 F1 | Jogel Dining Chair, Natural Oak / GENUS #4350 | 558×530×757 | 12 | 164.35 | 1,972.20 |

The code with its finish suffix (`F1`) is what identifies the product: one base code covers every finish.

### Pablo does

1. **Pairs every line with a row of the purchasing sheet**, by the supplier ref (code and finish), then by model and description. Lines with no row are listed: add them at the end of the sheet and send the files again.
2. **Checks those rows** and proposes a fix for each problem: duplicate or malformed barcodes, category spellings, subcategory prefixes, names that don't match their siblings, sizes against the invoice, prices against the invoice, missing kit boxes in the multibox tab, the External fabric flag. Fixes he isn't sure of come as questions.
3. **Writes the fixes you tick** to the sheet, and checks again.
4. **Shows what he'll create in Odoo** when you press Continue: products, their photos from Drive, the supplier's vendor price and code, kit parts and their BoMs for multibox products, and packagings for cartons that hold several pieces. Records already in Odoo are left alone; a record Pablo made himself is updated if the sheet changed.
5. **Creates them** when you press Write to Odoo, and replies with a link to each product.

### In Odoo, you

- **Open the new products** from Pablo's links and set what he doesn't: the **sales price**, taxes, website publishing and the eCommerce category.
- Check the **cost** (it is the factory price until the materials step adds the fabric) and the **category**.
- For kits, check the **kit BoM**: one line per box.

## 2. Photos

### You send

Nothing, if the photos are already in Drive under `products/<supplier>/<sku>/photos`: Pablo finds the first photo of each product there when he creates it.

If they aren't, **put the order's photos in one Drive folder**, in any order and with any names, and paste its link in the chat:

```text
https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz
```

Share the folder with Pablo's Google account as **Editor** first (he says which account if he can't open it). JPEG and PNG only; a subfolder per product is fine, and its name counts.

### Pablo does

1. **Names the product in each photo.** He uses the file or subfolder name when it holds a SKU or the supplier's code (`sofa-cabo-oak-trsse-wh-front.jpg`, `PMA420171 F1/IMG_0012.jpg`). For the rest he looks at the photo itself and compares shape, wood, fabric and colour with the order's products. A photo he can't place is left out and stays where it is.
2. **Shows the list.** Untick any photo he got wrong.
3. **Files them** when you press File photos, in each product's folder:

```text
products/
  S4/
    dchr-jogel-oak-lthr-bruno-brwn/
      og-photos/   the original, moved here as it was
      photos/      dchr-jogel-oak-lthr-bruno-brwn-01.jpg, -02.jpg … optimised
```

   Optimised means upright, sRGB JPEG, at most 2,400 px on the long side, with camera data such as location removed.
4. **Sets the first photo as each product's photo in Odoo**, from the next Odoo list.

### In Odoo, you

- Check each product's photo, and add more photos to the website gallery if you want them there.

> Pablo can always create the folders and move the originals. To also save the optimised copies in Drive, the products folder has to be in a shared drive, or Pablo has to be set up to act as a Google Workspace user (see [How it is built](technical.md#google-drive)). Without that he says so, and still sends optimised photos to Odoo.

## 3. Materials you buy for the factory

When Mansa buys fabric or leather and has it sent to the factory, the product's real cost is the factory's price plus the material it used, at the material's landed cost. Pablo asks about this after creating the products. Say "no" if nothing was bought separately.

### You send

| Document | Format | What it gives |
| --- | --- | --- |
| Factory's consumption list | Excel or CSV | Material per piece: fabric in metres (on a 1.40 m roll unless it says), leather in ft² |
| Material invoices | PDF or photo | Each material bought: code, quantity and unit, price, roll width |
| Shipping bills for the material | PDF | Freight of the material to the factory |
| Import duty and storage bills | PDF | Duties and storage paid on the material |

A consumption list, as the factory usually sends it:

| Item | Fabric | Fabric (m) | Leather (SQF) | Supplied by |
| --- | --- | --- | --- | --- |
| Ciso bed king | Tresse Cream | 2.8 | | Mansa |
| Shibuya lounge chair | | | 44 | Mansa |

If you don't have a consumption list, Pablo uses the sheet's **fabric amount** column (roll metres for fabric, ft² for leather).

### Pablo does

1. **Lines the invoices up with the products**: which material each finish uses, which invoice bought it, how much each piece takes. When two readings are possible he asks.
2. **Works out the landed cost of each material**: price, plus its share of freight and duties, in m² for fabric and ft² for leather.
3. **Checks what was sent against what the order needs.** A shortfall of 3% or less is spread over the pieces (factories ask for a little extra); a larger one is a question. Leftover material is charged to the products only if you say so.
4. **Shows each product's cost** (factory price plus material) and, when you agree, proposes sheet fixes: fabric amount, fabric cost, External fabric, Product Cost, and the upholstery and suppliers tabs.
5. **In Odoo**, when you press Write materials to Odoo: the material vendors and products, a **draft purchase order per material invoice, dropshipped to the factory**, a **subcontracting BoM** for each product saying how much material the factory uses, and each product's **cost**.

**Kits** (a bed in two boxes): Odoo can't subcontract a kit, so Pablo buys it from the factory **as its parts**. Each part gets the factory as vendor at its share of the kit's price, and the parts that use the fabric get the subcontracting BoM. By default the fabric is split like the price. When only some parts are upholstered, fill the **fabric share** column of the multibox products tab:

| kit sku | box name | part sku | qty per kit | fabric share |
| --- | --- | --- | --- | --- |
| bed-ciso-uphlstr-walnut-trsse-wh-king | box 1 | bed-ciso-uphlstr-base-walnut-trsse-wh-king | 1 | 0 |
| bed-ciso-uphlstr-walnut-trsse-wh-king | box 2 | bed-ciso-uphlstr-back-walnut-trsse-wh-king | 1 | 1 |

Shares can be `1` and `0`, fractions (`0.6`, `0.4`) or percentages (`60%`).

### In Odoo, you

- **Confirm each material purchase order** (Purchase › Orders, draft) once it matches its invoice. The material goes straight to the factory, so there is no receipt at your warehouse.
- **Record the material vendors' bills** against those orders.
- Nothing to do on the BoMs: Odoo uses them when the factory's goods are received.

## 4. The purchase order

Pablo goes on to the factory's order as soon as the materials are done (or you said there were none).

### You send

Nothing new: he uses the proforma invoice from stage 1.

### Pablo does

- **Plans a draft purchase order** to the factory: vendor, the proforma invoice number as the vendor reference, its currency, one line per product with the invoice's quantity and price. Kits with subcontracted parts are ordered as their parts.
- **Checks the total** against the invoice's and lists the invoice's extra charges (bank fees, the material duties some suppliers pass on) as notes on the order, not lines.
- **Creates it** when you press Create the draft purchase order, and links it. If an order with that reference already exists for the factory, he uses it instead of making another.

### In Odoo, you

1. **Open the draft** from Pablo's link and check its lines and total against the proforma invoice.
2. Add the **extra charges** you want on the order as lines, from Pablo's notes.
3. Set the **payment terms** (for example 30% deposit, 70% before shipping) if the vendor doesn't have them.
4. **Press Confirm Order.** That creates the receipt the goods will arrive on. Pablo reminds you after three days if it is still a draft.
5. **Pay the deposit** and record the supplier's deposit invoice (or ask Kenya).

## 5. Landed cost estimate

### You send

- **The forwarder's freight quotation** (PDF, Excel or a screenshot), for example:

  | Charge | Amount |
  | --- | --- |
  | Ocean freight 40HC Haiphong → Colón | USD 3,200 |
  | Origin THC and documents | USD 285 |
  | Insurance | USD 120 |

- **This order's rates and local costs**, in the card Pablo shows. He asks every order because rates depend on the products:

  | Box | Meaning | Example |
  | --- | --- | --- |
  | Import duty (DAI) | % of the CIF value (goods + freight + insurance) | 10 |
  | ITBMS | % of CIF plus the duty | 7 |
  | Local transport | Port to warehouse, USD | 450 |
  | Customs broker and fees | USD | 350 |
  | Handling and storage | USD | 200 |
  | Other | USD | 0 |

  Leave a box blank if you don't know it yet, and put 0 when there is none.

### Pablo does

- **Converts** each quoted amount to dollars at the rate of its date.
- **Estimates** duty and ITBMS from the CIF value, and adds your local costs. Example: on 34,725 of goods and 3,605 of freight and insurance, CIF is 38,330. A 10% duty is 3,833, and 7% ITBMS on 42,163 is 2,951.
- **Shows the result**: the total and its share of the goods, each kind of cost and where it came from, and **each product's cost per piece once landed**, spread by value.
- **Saves it in Odoo** when you press Write the landed costs to Odoo, as a **draft landed cost** on the order's receipt, one line per kind of cost. He uses Mansa's landed-cost products: International shipping, Import Tariff, Import Tax, OTROS COSTOS DE IMPORTACION and Other Costs.

Say "skip" to do the costs later; send the quote whenever you have it.

### In Odoo, you

- **Leave the landed cost as a draft.** Don't validate it yet: Pablo replaces the estimates with the real bills after the goods arrive.

## 6. In transit: arrival date and reminders

### You send

The forwarder's documents as they come. Pablo reads the dates, container and vessel from any of them:

| Document | What Pablo takes |
| --- | --- |
| Booking confirmation | Vessel, departure and arrival dates, container type |
| Bill of lading | Container numbers, vessel, ports, departure |
| Arrival notice | Arrival date and port, and its charges (these count as real costs) |

### Pablo does

- **Sets the expected arrival** on the purchase order when you press Set the expected arrival; the receipt follows it. A new date in a later document gives a new proposal.
- **Reminds you**, in this chat and by email when email is set up:

| When | Reminder |
| --- | --- |
| 3 days after he created the order, if it is still a draft | Confirm the purchase order |
| 2 weeks before arrival | Get the customs broker the bill of lading, commercial invoice and packing list; book the truck |
| 1 week before | The same, if not done |
| 2 days before | Send Pablo the arrival notice; make room in the warehouse |
| On the day | Count the goods against the packing list and validate the receipt |
| 5 days after, with no real bills yet | Send Pablo the bills |

Each reminder comes once. Pablo checks open orders every few hours, and stops the arrival reminders once Odoo shows the receipt done.

### In Odoo, you

- Nothing until the goods arrive.

## 7. Arrival and the real landed costs

### You send

The real bills, as they come, in any currency:

| Bill | From |
| --- | --- |
| Import duty and ITBMS (customs declaration or liquidation) | Customs, through the broker |
| Customs broker's invoice | The broker |
| Local transport | The trucker |
| Handling, storage, demurrage | Port or terminal |
| Final freight invoice, if it differs from the quote | Forwarder |

Say "arrived" when the container is in the warehouse.

### Pablo does

- **Reads each bill**, converts it to dollars at its date, and **replaces the estimate of that kind of cost** with it. Kinds not billed yet keep their estimate.
- **Shows actual against estimated**, by kind, and each product's cost per piece.
- **Updates the draft landed cost** in Odoo when you press the button. A landed cost you already validated is never changed.

### In Odoo, you

1. **Validate the receipt** (Inventory › Receipts) once the goods are counted against the packing list. Your warehouse receives in two steps: receive into WH/Input, then move into stock.
2. **Record each bill** as a vendor bill (or ask Kenya).
3. When every bill is in, **open the landed cost**, check its amounts, and **press Validate**. Odoo then spreads it over the products' cost, each line by its product's split method (by volume, quantity or value), so its per-product figures can differ a little from Pablo's by-value view.

## Your checklist in Odoo

Everything Pablo leaves to you, in order:

| When | Where in Odoo | What |
| --- | --- | --- |
| After stage 1 | Inventory › Products | Sales price, taxes, website, eCommerce category on new products |
| After stage 3 | Purchase › Orders | Confirm each material purchase order |
| After stage 3 | Accounting › Vendor bills | Record the material vendors' bills |
| After stage 4 | Purchase › Orders | Check the draft against the proforma invoice, add extra charges, Confirm Order |
| After stage 4 | Accounting | Pay the deposit, record the deposit invoice |
| Before shipping | Accounting | Pay the balance |
| On arrival | Inventory › Receipts | Count the goods, validate the receipt (and the move into stock) |
| After arrival | Accounting › Vendor bills | Record the freight, duty, broker, transport and handling bills |
| When all bills are in | Inventory › Landed Costs | Check and validate Pablo's landed cost |

## The purchasing sheet, as Pablo reads it

**products** tab, one row per product:

| Column | Example | Used for |
| --- | --- | --- |
| sku | dchr-jogel-oak-lthr-bruno-brwn | The product's code everywhere |
| name / parent name | Jogel Dining Chair in oak with Bruno brown Leather | Odoo name; checked against siblings |
| barcode | DCJGOKLTBRBR | Must be unique |
| supplier | S4 | The suppliers tab's ID |
| supplier ref | PMA420171 F1 | Pairing with the supplier's documents; vendor code in Odoo |
| Category / Subcategory | seating / dchr | Odoo category |
| factory cost / Product Cost | $164.35 | Vendor price; product cost |
| Cartons per item / items per carton | 1 / 1 | Kits and packagings |
| Volume CBM, Product Dimensions | 0.31 / 55.8 x 53 x 75.7 | Checked against the invoice |
| fabric name, fabric amount, fabric cost, External fabric | Tresse Cream / 2.8 / 24.50 / TRUE | Materials step |

**multibox products** tab, one row per box of a kit: `kit sku`, `box name`, `part sku`, `barcode`, `Name`, `qty per kit`, and the optional `fabric share`.

**suppliers** and **upholstery** tabs: the material vendors and materials, which Pablo adds rows to when you accept them.

## When something goes wrong

| Pablo says | What to do |
| --- | --- |
| "Not in the sheet yet: …" | Add those products at the end of the products tab and send the files again |
| "I can't open that folder" | Share the Drive folder with Pablo's account as Editor |
| "Google Drive won't store files Pablo makes" | The originals were filed; see [Google Drive](technical.md#google-drive) to also get optimised copies |
| "the CNY currency is not active in Odoo" | Activate the currency in Accounting › Settings, or ask for the invoice in USD |
| "no landed-cost product for …" | Create a service product with "Is a landed cost" ticked, named as in [How it is built](technical.md#landed-costs) |
| "… is already validated; I won't change it" | Make a new landed cost for the difference in Odoo |
| "Something went wrong (…)" | Nothing after the last reported step was written; send the message again |

## What comes next

Planned work for Pablo, beyond the order upload. When each is scheduled is on the [roadmap](../../roadmap.md).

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
| Supplier emails: quote requests, confirmations, follow-ups | Weekly | Prepares |
| Check the supplier's invoice and packing list against the order: quantities, prices, cartons | Per item | Does it |
| Damage and shortage claims drafted to the supplier from operations' receiving log | Per item | Prepares |
| Made-to-order purchases: confirm the weekly grouped orders went out and chase vendors | Weekly | Does it |

### Suppliers and cost

| Task | When | Autonomy |
| --- | --- | --- |
| Supplier scorecard: on-time rate, quality claims, real against promised lead time, price changes | Quarterly | Does it |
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
