import {
  CONVERSATION_AGENTS,
  callService,
  noConversations,
} from "@/lib/agent-service";

/** GET /api/agents/[id]/conversations/[cid]: the conversation as it stands. */
export async function GET(
  _request: Request,
  ctx: RouteContext<"/api/agents/[id]/conversations/[cid]">,
) {
  const { id, cid } = await ctx.params;
  if (!CONVERSATION_AGENTS.has(id)) return noConversations(id);
  return callService(`/conversations/${encodeURIComponent(cid)}`);
}
