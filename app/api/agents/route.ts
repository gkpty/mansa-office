import { agents } from "@/lib/agents";
import type { ListAgentsResponse } from "@/lib/types";

/** GET /api/agents: the roster with each agent's tasks. */
export async function GET() {
  const body: ListAgentsResponse = { agents };
  return Response.json(body);
}
