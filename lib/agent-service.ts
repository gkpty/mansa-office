/**
 * Server-side calls to the agent service (service/ in this repository).
 *
 * Only route handlers import this file, so the service URL and the shared
 * secret stay on the server and never reach the browser.
 */

export { CONVERSATION_AGENTS } from "./conversations";

/** Forward a request to the service and pass its answer back as it came. */
export async function callService(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const base = process.env.AGENT_SERVICE_URL;
  const secret = process.env.OFFICE_SHARED_SECRET;
  if (!base || !secret) {
    return Response.json(
      {
        error:
          "The agent service is not set up: AGENT_SERVICE_URL and OFFICE_SHARED_SECRET.",
      },
      { status: 503 },
    );
  }
  let response: Response;
  try {
    response = await fetch(`${base.replace(/\/$/, "")}${path}`, {
      ...init,
      headers: { ...init.headers, "X-Office-Secret": secret },
      cache: "no-store",
    });
  } catch {
    return Response.json(
      { error: "The agent service is not running." },
      { status: 502 },
    );
  }
  const body = await response.text();
  return new Response(body, {
    status: response.status,
    headers: {
      "Content-Type":
        response.headers.get("content-type") ?? "application/json",
    },
  });
}

export function noConversations(id: string): Response {
  return Response.json(
    { error: `${id} does not hold conversations yet.` },
    { status: 404 },
  );
}
