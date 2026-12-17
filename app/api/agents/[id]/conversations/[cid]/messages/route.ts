import {
  CONVERSATION_AGENTS,
  callService,
  noConversations,
} from "@/lib/agent-service";

/** POST /api/agents/[id]/conversations/[cid]/messages: text and files (multipart). */
export async function POST(
  request: Request,
  ctx: RouteContext<"/api/agents/[id]/conversations/[cid]/messages">,
) {
  const { id, cid } = await ctx.params;
  if (!CONVERSATION_AGENTS.has(id)) return noConversations(id);
  let form: FormData;
  try {
    form = await request.formData();
  } catch {
    return Response.json(
      { error: "Send the message as form data." },
      { status: 400 },
    );
  }
  return callService(`/conversations/${encodeURIComponent(cid)}/messages`, {
    method: "POST",
    body: form,
  });
}
