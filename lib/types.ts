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
