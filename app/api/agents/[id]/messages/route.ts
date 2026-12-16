import { askAgent } from "@/lib/agent-backend";
import { findAgent } from "@/lib/agents";
import type { SendMessageRequest, SendMessageResponse } from "@/lib/types";

const MAX_LENGTH = 2000;

/** POST /api/agents/[id]/messages: send a message to an agent and get its reply. */
export async function POST(request: Request, ctx: RouteContext<"/api/agents/[id]/messages">) {
  const { id } = await ctx.params;

  const agent = findAgent(id);
  if (!agent) {
    return Response.json({ error: `There is no agent called "${id}".` }, { status: 404 });
  }

  let payload: Partial<SendMessageRequest>;
  try {
    payload = await request.json();
  } catch {
    return Response.json({ error: "The request body must be JSON." }, { status: 400 });
  }

  const text = typeof payload.text === "string" ? payload.text.trim() : "";
  if (!text) {
    return Response.json({ error: "The message is empty." }, { status: 400 });
  }
  if (text.length > MAX_LENGTH) {
    return Response.json(
      { error: `The message is longer than ${MAX_LENGTH} characters.` },
      { status: 400 },
    );
  }

  const reply = await askAgent(agent, text);

  const body: SendMessageResponse = {
    message: {
      id: crypto.randomUUID(),
      agentId: agent.id,
      from: "agent",
      text: reply,
      sentAt: new Date().toISOString(),
    },
  };
  return Response.json(body);
}
