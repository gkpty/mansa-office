import type { Agent } from "./types";

/**
 * The office roster.
 *
 * This is static data for now. When the real agents exist, replace this
 * file's contents with a call to the agent service (see lib/agent-backend.ts)
 * and keep the Agent shape.
 *
 * Camila (marketing) is a placeholder name: change it here.
 */
export const agents: Agent[] = [
  {
    id: "accounting",
    name: "Kenya",
    role: "Accounting",
    intro: "I keep Odoo's books matched to the bank, down to the last invoice.",
    helps: "The accountant and her assistant",
    functions: [
      "Matches bank movements with Odoo",
      "Logs expenses from a photo of the invoice",
      "Flags orders that have no invoice",
    ],
    tasks: [
      { id: "acc-1", title: "Reconcile the bank statement with Odoo", cadence: "Daily", status: "running" },
      { id: "acc-2", title: "Log expenses from invoice photos", cadence: "Live", status: "running" },
      { id: "acc-3", title: "Flag sales orders without a fiscal invoice", cadence: "Daily", status: "scheduled" },
      { id: "acc-4", title: "Flag purchases without a bill", cadence: "Weekly", status: "scheduled" },
      { id: "acc-5", title: "Prepare bank payments for approval", cadence: "Weekly", status: "needs-approval" },
      { id: "acc-6", title: "Write the weekly accounting report", cadence: "Weekly", status: "scheduled" },
    ],
  },
  {
    id: "finance",
    name: "Finbert",
    role: "Finance",
    intro: "I forecast cash and show where money can be saved.",
    helps: "Gabriel",
    functions: [
      "Projects sales and cash from open quotations",
      "Tracks the quotation closing rate",
      "Reviews costs and recommends cuts",
    ],
    tasks: [
      { id: "fin-1", title: "Update the cash forecast", cadence: "Weekly", status: "running" },
      { id: "fin-2", title: "Project sales from open quotations", cadence: "Weekly", status: "scheduled" },
      { id: "fin-3", title: "Measure the closing rate and the time to close", cadence: "Weekly", status: "scheduled" },
      { id: "fin-4", title: "Review subscriptions, salaries and ad spend", cadence: "Monthly", status: "scheduled" },
      { id: "fin-5", title: "Send the weekly insights note", cadence: "Weekly", status: "scheduled" },
    ],
  },
  {
    id: "purchasing",
    name: "Pablo",
    role: "Purchasing",
    intro: "I watch what sells and say what to order, and when.",
    helps: "The quality and procurement lead in Asia",
    functions: [
      "Ranks best sellers and slow movers",
      "Proposes what to reorder and when",
      "Tracks orders until they arrive",
    ],
    tasks: [
      { id: "pur-1", title: "Rank best sellers and slow movers", cadence: "Weekly", status: "scheduled" },
      { id: "pur-2", title: "Propose the next reorder", cadence: "Weekly", status: "needs-approval" },
      { id: "pur-3", title: "Track open orders and arrival dates", cadence: "Weekly", status: "running" },
      { id: "pur-4", title: "Prepare inspection checklists for the factory", cadence: "Per order", status: "scheduled" },
    ],
  },
  {
    id: "logistics",
    name: "Christopher",
    role: "Logistics",
    intro: "I plan each day's deliveries and keep them on time and complete.",
    helps: "The logistics coordinator, the driver and the helper",
    functions: [
      "Plans the delivery route for the day",
      "Reminds the team to confirm pick, pack and deliver",
      "Scores on-time, in-full deliveries",
    ],
    tasks: [
      { id: "log-1", title: "Remind the team to confirm pick, pack and deliver", cadence: "Live", status: "running" },
      { id: "log-2", title: "Report deliveries that are running late", cadence: "Live", status: "running" },
      { id: "log-3", title: "Plan tomorrow's delivery route", cadence: "Daily", status: "scheduled" },
      { id: "log-4", title: "Review inspection photos before each delivery", cadence: "Per delivery", status: "running" },
      { id: "log-5", title: "Compare the truck's GPS route with the plan", cadence: "Daily", status: "scheduled" },
      { id: "log-6", title: "Score on-time, in-full deliveries for the incentive", cadence: "Weekly", status: "scheduled" },
    ],
  },
  {
    id: "projects",
    name: "Elizabeth",
    role: "Projects",
    intro: "I keep every furnishing project on schedule, from the first visit to the handover.",
    helps: "The architect who manages projects, the handyman and the subcontractors",
    functions: [
      "Builds the calendar for each project",
      "Books providers and reminds them the day before",
      "Reports progress to the client",
    ],
    tasks: [
      { id: "pro-1", title: "Book curtain, paint and lighting providers", cadence: "Per project", status: "running" },
      { id: "pro-2", title: "Send inspection reminders", cadence: "Daily", status: "running" },
      { id: "pro-3", title: "Reschedule when a date slips", cadence: "Live", status: "running" },
      { id: "pro-4", title: "Build the calendar plan for each new project", cadence: "Per project", status: "scheduled" },
      { id: "pro-5", title: "Write the progress report for each client", cadence: "Weekly", status: "needs-approval" },
      { id: "pro-6", title: "Prepare shopping lists and track cost per project", cadence: "Weekly", status: "scheduled" },
    ],
  },
  {
    id: "sales",
    name: "Pia",
    role: "Sales",
    intro: "I keep the CRM up to date and make sure no client or quotation goes cold.",
    helps: "The two saleswomen",
    functions: [
      "Moves each opportunity through the CRM funnel",
      "Drafts follow-ups on quotations with no reply",
      "Finds new projects for Mansa to furnish",
    ],
    tasks: [
      { id: "sal-1", title: "Keep every CRM card in the right column", cadence: "Live", status: "running" },
      { id: "sal-2", title: "Send quotation PDFs by WhatsApp", cadence: "Live", status: "running" },
      { id: "sal-3", title: "Draft check-ins on quotations at 3, 7 and 14 days", cadence: "Daily", status: "needs-approval" },
      { id: "sal-4", title: "List unanswered chats and pending promises", cadence: "Daily", status: "scheduled" },
      { id: "sal-5", title: "Prepare the outreach when a promotion starts", cadence: "Per promotion", status: "scheduled" },
      { id: "sal-6", title: "Scan for new buildings and projects to furnish", cadence: "Weekly", status: "scheduled" },
    ],
  },
  {
    id: "marketing",
    name: "Camila",
    role: "Marketing",
    intro: "I turn ad spend into sales and help move stock that is not selling.",
    helps: "The saleswoman who also runs marketing",
    functions: [
      "Reports which campaigns bring sales",
      "Builds campaigns for slow stock",
      "Keeps the content calendar",
    ],
    tasks: [
      { id: "mkt-1", title: "Watch the ad budget", cadence: "Daily", status: "running" },
      { id: "mkt-2", title: "Report campaign results against Odoo sales", cadence: "Weekly", status: "scheduled" },
      { id: "mkt-3", title: "Build a campaign for stock that is not selling", cadence: "Monthly", status: "needs-approval" },
      { id: "mkt-4", title: "Plan next month's content calendar", cadence: "Monthly", status: "scheduled" },
    ],
  },
  {
    id: "website",
    name: "Ariel",
    role: "Website",
    intro: "I watch how visitors use the website and propose changes that sell more.",
    helps: "Gabriel",
    functions: [
      "Reads Google Analytics and PostHog",
      "Proposes website changes as GitHub issues",
      "Waits for approval before anything merges",
    ],
    tasks: [
      { id: "web-1", title: "Review visitor behaviour in Google Analytics and PostHog", cadence: "Daily", status: "running" },
      { id: "web-2", title: "Propose website changes for the sprint", cadence: "Weekly", status: "scheduled" },
      { id: "web-3", title: "Open GitHub issues for approved ideas", cadence: "Weekly", status: "scheduled" },
      { id: "web-4", title: "Ask for approval before a change merges", cadence: "Per change", status: "needs-approval" },
      { id: "web-5", title: "Report conversion by page", cadence: "Weekly", status: "scheduled" },
    ],
  },
  {
    id: "blog",
    name: "Lucius",
    role: "Blog writer",
    intro: "I write articles on materials and design that bring readers to the website.",
    helps: "Gabriel",
    functions: [
      "Proposes new article ideas",
      "Drafts articles in Mansa's style",
      "Reports what each article brings",
    ],
    tasks: [
      { id: "blg-1", title: "Draft the next article", cadence: "Weekly", status: "running" },
      { id: "blg-2", title: "Send drafts for approval before publishing", cadence: "Per article", status: "needs-approval" },
      { id: "blg-3", title: "Propose three new article ideas", cadence: "Monthly", status: "scheduled" },
      { id: "blg-4", title: "Report traffic and sales per article", cadence: "Monthly", status: "scheduled" },
    ],
  },
];

export function findAgent(id: string): Agent | undefined {
  return agents.find((agent) => agent.id === id);
}
