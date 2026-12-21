# Pia: sales

Keeps the Odoo CRM up to date, makes sure no client or quotation goes cold, turns promotions and stock into targeted outreach, and finds new projects for Mansa to furnish.

**Works with:** Odoo CRM and Sales (leads, quotations, activities); stock and the delivery calendar; the express price calculator; the commission scheme; client WhatsApp conversations on the sales number, through coexistence; the promotion calendar; product photos and spec sheets in Drive; web search; LinkedIn Sales Navigator, used by a person.

## The CRM funnel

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

## Quotations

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

## Follow-ups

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

## Promotions and stock to push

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

## Service and repeat business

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

## B2B prospecting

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

## Numbers

| Task | When | Autonomy |
| --- | --- | --- |
| Quotation conversion rate and average time to close, per saleswoman, channel and product, passed to finance | Weekly | Does it |
| Pipeline report for Gabriel: open value, expected closings, stuck quotations | Weekly | Does it |
| Team sales against the $50,000 commission minimum, and each saleswoman's commission so far | Weekly | Does it |
| End-of-day showroom log: visitors, interests, leads created | Daily | Prepares |
| Follow-up coverage per saleswoman: chats unanswered, promises due, and quotations past 3 days without contact | Weekly | Does it |
| First response time to new inquiries | Weekly | Does it |
| B2B pipeline: projects found, contacts made, meetings and proposals | Monthly | Does it |
