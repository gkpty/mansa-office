import {
  CONVERSATION_AGENTS,
  callService,
  noConversations,
} from "@/lib/agent-service";

/** POST /api/agents/[id]/conversations/[cid]/actions: a button on one of the agent's cards. */
export async function POST(
  request: Request,
  ctx: RouteContext<"/api/agents/[id]/conversations/[cid]/actions">,
) {
  const { id, cid } = await ctx.params;
  if (!CONVERSATION_AGENTS.has(id)) return noConversations(id);
  const body = await request.text();
  return callService(`/conversations/${encodeURIComponent(cid)}/actions`, {
    method: "POST",
    body,
    headers: { "Content-Type": "application/json" },
  });
}
