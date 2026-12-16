import type { ChatMessage, SendMessageRequest, SendMessageResponse } from "./types";

/**
 * Browser-side client for the office API.
 * Components call these functions and never call fetch directly.
 */
export async function sendMessage(agentId: string, text: string): Promise<ChatMessage> {
  const body: SendMessageRequest = { text };
  const res = await fetch(`/api/agents/${encodeURIComponent(agentId)}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    throw new Error(`The office API answered ${res.status}`);
  }
  const data = (await res.json()) as SendMessageResponse;
  return data.message;
}
