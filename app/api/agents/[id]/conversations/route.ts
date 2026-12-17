import {
  CONVERSATION_AGENTS,
  callService,
  noConversations,
} from "@/lib/agent-service";

/** POST /api/agents/[id]/conversations: start a conversation with the agent. */
export async function POST(
  _request: Request,
  ctx: RouteContext<"/api/agents/[id]/conversations">,
) {
  const { id } = await ctx.params;
  if (!CONVERSATION_AGENTS.has(id)) return noConversations(id);
  const form = new FormData();
  form.set("agent", id);
  return callService("/conversations", { method: "POST", body: form });
}
