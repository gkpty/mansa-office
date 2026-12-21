import { readFileSync } from "node:fs";
import path from "node:path";

/**
 * Reads docs/roadmap.md, following the format rules at the top of that file:
 *   ## Name: id          an agent (## Platform for the shared foundation)
 *   ### Epic             one area of the agent's job
 *   #### Sprint N: name  a milestone; #### Backlog for unscheduled work
 *   - [ ] / - [x]        a planned / live feature, owned by the nearest heading
 * A paragraph under a heading is its description. Status is always derived
 * from the boxes, never read from the file.
 */

const ROADMAP_FILE = path.join(process.cwd(), "docs", "roadmap.md");

export type Status = "live" | "in-progress" | "planned";

export interface Feature {
  text: string;
  done: boolean;
}

export interface Milestone {
  /** null for Backlog and for features listed directly under the epic. */
  sprint: number | null;
  name: string;
  features: Feature[];
}

export interface Epic {
  name: string;
  description: string;
  milestones: Milestone[];
}

export interface RoadmapAgent {
  /** The id after the colon, matching lib/agents.ts. "platform" for ## Platform. */
  id: string;
  name: string;
  role: string | null;
  description: string;
  epics: Epic[];
}

export interface Roadmap {
  title: string;
  intro: string;
  agents: RoadmapAgent[];
}

export interface Progress {
  done: number;
  total: number;
  status: Status;
}

export function progressOf(features: Feature[]): Progress {
  const total = features.length;
  const done = features.filter((f) => f.done).length;
  const status: Status =
    total > 0 && done === total ? "live" : done > 0 ? "in-progress" : "planned";
  return { done, total, status };
}

export const featuresOfEpic = (epic: Epic) =>
  epic.milestones.flatMap((m) => m.features);
export const featuresOfAgent = (agent: RoadmapAgent) =>
  agent.epics.flatMap(featuresOfEpic);

export function readRoadmap(): Roadmap {
  return parseRoadmap(readFileSync(ROADMAP_FILE, "utf8"));
}

export function parseRoadmap(markdown: string): Roadmap {
  const roadmap: Roadmap = { title: "Roadmap", intro: "", agents: [] };
  let agent: RoadmapAgent | null = null;
  let epic: Epic | null = null;
  let milestone: Milestone | null = null;
  // Where the next paragraph is the description of.
  let describe: ((text: string) => void) | null = (text) => {
    if (!roadmap.intro) roadmap.intro = text;
  };

  const unscheduled = (): Milestone => {
    if (!epic) {
      epic = { name: "General", description: "", milestones: [] };
      agent?.epics.push(epic);
    }
    let loose = epic.milestones.find((m) => m.sprint === null && m.name === "");
    if (!loose) {
      loose = { sprint: null, name: "", features: [] };
      epic.milestones.push(loose);
    }
    return loose;
  };

  for (const raw of markdown.split("\n")) {
    const line = raw.trimEnd();
    let m: RegExpMatchArray | null;

    if ((m = line.match(/^# (.+)$/))) {
      roadmap.title = m[1];
    } else if ((m = line.match(/^## (.+)$/))) {
      const [name, id] = m[1].split(/:\s*/);
      const isPlatform = id === undefined;
      agent = {
        id: isPlatform ? name.toLowerCase() : id.trim(),
        name: name.trim(),
        role: isPlatform ? null : id.trim(),
        description: "",
        epics: [],
      };
      roadmap.agents.push(agent);
      epic = null;
      milestone = null;
      const current = agent;
      describe = (text) => (current.description ||= text);
    } else if ((m = line.match(/^### (.+)$/)) && agent) {
      epic = { name: m[1], description: "", milestones: [] };
      agent.epics.push(epic);
      milestone = null;
      const current = epic;
      describe = (text) => (current.description ||= text);
    } else if ((m = line.match(/^#### (.+)$/)) && agent) {
      const sprint = m[1].match(/^Sprint (\d+):\s*(.+)$/);
      milestone = sprint
        ? { sprint: Number(sprint[1]), name: sprint[2], features: [] }
        : { sprint: null, name: m[1], features: [] };
      if (!epic) {
        epic = { name: "General", description: "", milestones: [] };
        agent.epics.push(epic);
      }
      epic.milestones.push(milestone);
      describe = null;
    } else if ((m = line.match(/^\s*[-*] \[( |x|X)\] (.+)$/))) {
      (milestone ?? unscheduled()).features.push({
        text: m[2],
        done: m[1] !== " ",
      });
      describe = null;
    } else if (line.trim() && !line.startsWith("-") && describe) {
      describe(line.trim());
      describe = null;
    }
  }

  return roadmap;
}

/** Every sprint across agents, in build order, with the agents and epics it touches. */
export function sprintsOf(roadmap: Roadmap) {
  const byNumber = new Map<
    number,
    {
      number: number;
      parts: { agent: RoadmapAgent; epic: Epic; milestone: Milestone }[];
    }
  >();
  for (const agent of roadmap.agents) {
    for (const epic of agent.epics) {
      for (const milestone of epic.milestones) {
        if (milestone.sprint === null) continue;
        const entry = byNumber.get(milestone.sprint) ?? {
          number: milestone.sprint,
          parts: [],
        };
        entry.parts.push({ agent, epic, milestone });
        byNumber.set(milestone.sprint, entry);
      }
    }
  }
  return [...byNumber.values()].sort((a, b) => a.number - b.number);
}
