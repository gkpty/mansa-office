import type { Agent } from "./types";

/**
 * The single place where the office talks to the agents.
 *
 * Today it returns a fixed reply. To connect the real agents, replace the
 * body of `askAgent` with a call to the agent service, for example:
 *
 *   const res = await fetch(
 *     `${process.env.AGENT_SERVICE_URL}/agents/${agent.id}/messages`,
 *     {
 *       method: "POST",
 *       headers: {
 *         "Content-Type": "application/json",
 *         Authorization: `Bearer ${process.env.AGENT_SERVICE_TOKEN}`,
 *       },
 *       body: JSON.stringify({ text }),
 *     },
 *   );
 *   const data = await res.json();
 *   return data.reply;
 *
 * This file only runs on the server (it is imported by the API routes),
 * so the service URL and token never reach the browser.
 */
export async function askAgent(agent: Agent, text: string): Promise<string> {
  void agent;
  void text;
  return "Understood, I will work on it.";
}
