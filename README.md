# Mansa digital office

The front end for Mansa's office of AI agents: a room with nine agents at their desks.

- **Hover** an agent to see who they are and what they do.
- **Click** an agent to open their panel, with their tasks and a chat.
- **Type** a request in the chat. The agent answers "Understood, I will work on it."

This version is the interface only. The agents' answers come from a mock API route,
ready to be pointed at the real agent service.

Built with Next.js 16 (App Router) and TypeScript. No database and no environment variables.

## Run it

Needs Node.js 20.9 or later.

```bash
npm install
npm run dev
```

Open http://localhost:3000.

## Deploy to Vercel

Push this folder to a GitHub repository and import it in Vercel. Vercel detects Next.js
by itself, and the project needs no settings.

## Where things live

| Path | What it holds |
| --- | --- |
| `lib/agents.ts` | The roster: each agent's name, role, description and tasks |
| `lib/looks.ts` | How each agent looks, where they sit, and the colour palette |
| `lib/types.ts` | The shapes shared by the UI and the API |
| `lib/office-api.ts` | The browser-side client. Components call this, never `fetch` |
| `lib/agent-backend.ts` | The one function that answers for an agent. Mocked today |
| `app/api/agents/route.ts` | `GET /api/agents`: the roster |
| `app/api/agents/[id]/messages/route.ts` | `POST /api/agents/[id]/messages`: send a message, get the reply |
| `components/Office.tsx` | The page: selection, chat threads, sending |
| `components/OfficeBackdrop.tsx` | The room drawing: windows, lamps, material board, furniture |
| `components/AgentStation.tsx` | One agent at a desk, with the name plate and the hover card |
| `components/Chibi.tsx` | The character drawing |
| `components/AgentPanel.tsx` | The panel with tasks and chat |

## Change the agents

- **Names, roles, tasks:** edit `lib/agents.ts`. Camila (marketing) is a placeholder name.
- **Looks and desks:** edit `lib/looks.ts`. Each agent has a skin tone, hair, outfit,
  accessories, the picture on their monitor, and a desk position on the 1600 x 900 room.
- **A new agent:** add an entry with the same `id` in both files.

## Connect the real agents

The interface only knows two routes:

```
GET  /api/agents
     -> { agents: Agent[] }

POST /api/agents/:id/messages
     body { text: string }
     -> { message: { id, agentId, from: "agent", text, sentAt } }
```

To make the chat real, replace the body of `askAgent` in `lib/agent-backend.ts` with a
call to the agent service. That file runs on the server only, so the service URL and token
stay out of the browser. Nothing in `components/` has to change.

To make the tasks real, have `GET /api/agents` (and `app/page.tsx`) read the roster from
the agent service or from Odoo instead of `lib/agents.ts`, keeping the `Agent` shape.

## Known limits of this version

- Chat threads live in the browser's memory and are gone on refresh.
- Task statuses are sample data.
- There is no sign-in. Add one before this is connected to real agents.
