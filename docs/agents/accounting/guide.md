# Kenya: accounting

Keeps Odoo's books complete and matched to the bank, and reports every day what does not add up.

**Works with:** Odoo Sales, Invoicing, Accounting and Inventory valuation; bank statements; PowerTranz settlement reports; Digifact; vendor bills and receipts arriving by WhatsApp photo, email or Drive; the sales commission scheme.

## Order to cash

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

## Procure to pay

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

## Bank and cash

| Task | When | Autonomy |
| --- | --- | --- |
| Full reconciliation of each bank account | Daily | Does it (proposes), Prepares (posts) |
| Code bank fees, card commissions and interest | Monthly | Prepares |
| Compare cash sales and petty cash counts with Odoo | Weekly | Does it |
| Reconcile company card statements and chase missing receipts | Monthly | Does it |

## Month-end and compliance

| Task | When | Autonomy |
| --- | --- | --- |
| Run the month-end checklist: accruals, prepaid expenses, depreciation, cutoff | Monthly | Prepares |
| ITBMS working papers for the external accountant: sales tax and purchase tax per period | Monthly | Does it |
| Compare inventory valuation with the general ledger | Monthly | Does it |
| Calculate sales commissions under the scheme: $50,000 team minimum, 3% and 5% rates, net of ITBMS, returns deducted | Monthly | Prepares |
| Data hygiene: duplicate contacts, missing RUC, wrong tax on a line, wrong journal | Weekly | Does it (flags), Prepares (fixes) |
| Assemble document packs for the accountant or an audit | On demand | Does it |
| Weekly report to the accountant and to Gabriel: what was matched, what is missing, what needs a decision, with her feedback recorded | Weekly | Does it |

## Bank payments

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
