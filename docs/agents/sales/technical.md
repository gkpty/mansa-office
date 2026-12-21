# Pia: how it is built

## Setup: the sales number on coexistence, linked to Odoo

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
