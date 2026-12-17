import type {
  ChatMessage,
  Conversation,
  ConversationAction,
  SendMessageRequest,
  SendMessageResponse,
} from "./types";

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

async function conversationResponse(res: Response): Promise<Conversation> {
  if (!res.ok) {
    let reason = `The office API answered ${res.status}`;
    try {
      const body = (await res.json()) as { error?: string; detail?: string };
      reason = body.error ?? body.detail ?? reason;
    } catch {
      // keep the status as the reason
    }
    throw new ConversationError(reason, res.status);
  }
  return (await res.json()) as Conversation;
}

export class ConversationError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

const base = (agentId: string) =>
  `/api/agents/${encodeURIComponent(agentId)}/conversations`;

export async function startConversation(
  agentId: string,
): Promise<Conversation> {
  return conversationResponse(await fetch(base(agentId), { method: "POST" }));
}

export async function getConversation(
  agentId: string,
  id: string,
): Promise<Conversation> {
  return conversationResponse(
    await fetch(`${base(agentId)}/${encodeURIComponent(id)}`),
  );
}

export async function sendToConversation(
  agentId: string,
  id: string,
  text: string,
  files: File[],
): Promise<Conversation> {
  const form = new FormData();
  if (text) form.set("text", text);
  for (const file of files) form.append("files", file);
  return conversationResponse(
    await fetch(`${base(agentId)}/${encodeURIComponent(id)}/messages`, {
      method: "POST",
      body: form,
    }),
  );
}

export async function actInConversation(
  agentId: string,
  id: string,
  action: ConversationAction,
): Promise<Conversation> {
  return conversationResponse(
    await fetch(`${base(agentId)}/${encodeURIComponent(id)}/actions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(action),
    }),
  );
}
