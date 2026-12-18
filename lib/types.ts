/**
 * Shared types for the office UI and its API layer.
 * The UI only depends on these shapes, so the mock data behind the
 * API routes can be swapped for the real agent service later.
 */

export type TaskStatus = "running" | "scheduled" | "needs-approval";

export interface AgentTask {
  id: string;
  title: string;
  /** How often the task runs, in plain words: "Daily", "Weekly", "Per project". */
  cadence: string;
  status: TaskStatus;
}

export interface Agent {
  id: string;
  name: string;
  /** Short role name shown on the desk plate: "Logistics", "Sales". */
  role: string;
  /** One sentence in the agent's own voice. Shown on hover and in the panel. */
  intro: string;
  /** The people on the team this agent works for. */
  helps: string;
  /** The three things this agent mainly does. Shown on hover. */
  functions: string[];
  tasks: AgentTask[];
}

export interface ChatMessage {
  id: string;
  agentId: string;
  from: "you" | "agent";
  text: string;
  /** ISO 8601 timestamp. */
  sentAt: string;
}

/** POST /api/agents/[id]/messages request body. */
export interface SendMessageRequest {
  text: string;
}

/** POST /api/agents/[id]/messages response body. */
export interface SendMessageResponse {
  message: ChatMessage;
}

/** GET /api/agents response body. */
export interface ListAgentsResponse {
  agents: Agent[];
}

/* Conversations with an agent that works through a task step by step (Pablo). */

/** One problem Pablo found in the purchasing sheet, with his proposed fix. */
export interface SheetFix {
  id: string;
  rule: string;
  sku: string;
  /** The sheet row number. */
  row: number;
  column: string;
  current: string;
  /** null when Pablo sees a problem but cannot tell the right value. */
  proposed: string | null;
  reason: string;
  question: boolean;
}

export interface PlanStep {
  kind: "product" | "photo" | "part" | "vendor_price" | "kit_bom" | "packaging";
  sku: string;
  status: "create" | "update" | "exists" | "question";
  summary: string;
  note: string;
}

export type ConversationCard =
  | { type: "fixes"; open: boolean; items: SheetFix[]; accepted?: string[] }
  | {
      type: "odoo_plan";
      open: boolean;
      counts: Record<PlanStep["status"], number>;
      questions: string[];
      steps: PlanStep[];
      run?: string;
    };

export interface ConversationMessage {
  id: string;
  from: "agent" | "you";
  text: string;
  sentAt: string;
  card: ConversationCard | null;
  /** Names of the files sent with the message. */
  files: string[];
}

export interface Conversation {
  id: string;
  agent: string;
  stage: string;
  /** True while the agent works on the last message; poll until it is false. */
  busy: boolean;
  messages: ConversationMessage[];
}

/** POST /api/agents/[id]/conversations/[cid]/actions request body. */
export interface ConversationAction {
  type: "apply_fixes" | "continue" | "confirm_odoo";
  accepted?: string[];
}
