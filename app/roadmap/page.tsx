import type { Metadata } from "next";
import { Fragment } from "react";
import { ChibiPortrait } from "@/components/Chibi";
import { lookFor } from "@/lib/looks";
import {
  type Epic,
  type Feature,
  type Milestone,
  type RoadmapAgent,
  type Status,
  featuresOfAgent,
  featuresOfEpic,
  progressOf,
  readRoadmap,
  sprintsOf,
} from "@/lib/roadmap";
import styles from "./roadmap.module.css";

export const metadata: Metadata = {
  title: "Roadmap · Mansa digital office",
  description: "What each agent does today and what comes next.",
};

const STATUS_LABEL: Record<Status, string> = {
  live: "Live",
  "in-progress": "In progress",
  planned: "Planned",
};

export default function RoadmapPage() {
  const roadmap = readRoadmap();
  const sprints = sprintsOf(roadmap);
  const all = roadmap.agents.flatMap(featuresOfAgent);
  const overall = progressOf(all);
  const scheduled = sprints.flatMap((s) => s.parts.flatMap((p) => p.milestone.features));
  const scheduledProgress = progressOf(scheduled);

  return (
    <main className={styles.page}>
      <header className={styles.head}>
        <h1 className={styles.title}>Roadmap</h1>
        <p className={styles.lede}>
          <Inline text={roadmap.intro.replace(/ The roadmap page.*$/, "")} />
        </p>
        <dl className={styles.stats}>
          <Stat label="Features live" value={`${overall.done} of ${overall.total}`} />
          <Stat label="Scheduled in sprints" value={`${scheduledProgress.done} of ${scheduledProgress.total} live`} />
          <Stat label="Sprints" value={`${sprints.length}`} />
          <Stat label="Not scheduled yet" value={`${overall.total - scheduledProgress.total}`} />
        </dl>
        <Bar done={overall.done} total={overall.total} large />
      </header>

      <section className={styles.block} aria-labelledby="sprints">
        <h2 className={styles.blockTitle} id="sprints">
          Sprints
        </h2>
        <p className={styles.blockHint}>In build order. A sprint can span several agents and the platform.</p>
        <ol className={styles.sprints}>
          {sprints.map((sprint) => {
            const progress = progressOf(sprint.parts.flatMap((p) => p.milestone.features));
            return (
              <li key={sprint.number} className={styles.sprint} data-status={progress.status}>
                <div className={styles.sprintHead}>
                  <span className={styles.sprintNumber}>Sprint {sprint.number}</span>
                  <StatusPill status={progress.status} />
                </div>
                <Bar done={progress.done} total={progress.total} />
                <ul className={styles.sprintParts}>
                  {sprint.parts.map(({ agent, epic, milestone }) => {
                    const p = progressOf(milestone.features);
                    return (
                      <li key={`${agent.id}-${epic.name}-${milestone.name}`}>
                        <a href={`#${anchor(agent, epic)}`} className={styles.sprintPart}>
                          <span className={styles.sprintPartName}>{milestone.name}</span>
                          <span className={styles.sprintPartMeta}>
                            {agentLabel(agent)} · {epic.name} · {p.done}/{p.total}
                          </span>
                        </a>
                      </li>
                    );
                  })}
                </ul>
              </li>
            );
          })}
        </ol>
      </section>

      <section className={styles.block} aria-labelledby="agents">
        <h2 className={styles.blockTitle} id="agents">
          By agent
        </h2>
        <nav className={styles.chips} aria-label="Agents">
          {roadmap.agents.map((agent) => {
            const p = progressOf(featuresOfAgent(agent));
            return (
              <a key={agent.id} href={`#agent-${agent.id}`} className={styles.chip}>
                {agentLabel(agent)}
                <span className={styles.chipCount}>
                  {p.done}/{p.total}
                </span>
              </a>
            );
          })}
        </nav>

        {roadmap.agents.map((agent) => (
          <AgentSection key={agent.id} agent={agent} />
        ))}
      </section>
    </main>
  );
}

function AgentSection({ agent }: { agent: RoadmapAgent }) {
  const progress = progressOf(featuresOfAgent(agent));
  const isPlatform = agent.role === null;
  return (
    <article className={styles.agent} id={`agent-${agent.id}`}>
      <header className={styles.agentHead}>
        <span className={styles.face} data-platform={isPlatform ? "true" : undefined}>
          {isPlatform ? <span aria-hidden="true">⚙︎</span> : <ChibiPortrait look={lookFor(agent.id)} />}
        </span>
        <div className={styles.agentText}>
          <h3 className={styles.agentName}>
            {agent.name}
            {agent.role && <span className={styles.agentRole}>{agent.role}</span>}
          </h3>
          {agent.description && <p className={styles.agentDescription}>{agent.description}</p>}
        </div>
        <div className={styles.agentProgress}>
          <StatusPill status={progress.status} />
          <span className={styles.count}>
            {progress.done} of {progress.total} live
          </span>
        </div>
      </header>

      <div className={styles.epics}>
        {agent.epics.map((epic) => (
          <EpicBlock key={epic.name} agent={agent} epic={epic} />
        ))}
      </div>
    </article>
  );
}

function EpicBlock({ agent, epic }: { agent: RoadmapAgent; epic: Epic }) {
  const progress = progressOf(featuresOfEpic(epic));
  const scheduled = epic.milestones.some((m) => m.sprint !== null);
  return (
    <details className={styles.epic} id={anchor(agent, epic)} open={scheduled}>
      <summary className={styles.epicSummary}>
        <span className={styles.epicName}>{epic.name}</span>
        <span className={styles.epicMeta}>
          {scheduled ? <StatusPill status={progress.status} small /> : <span className={styles.unscheduledTag}>Not scheduled</span>}
          <span className={styles.count}>
            {progress.done}/{progress.total}
          </span>
        </span>
      </summary>
      {epic.description && (
        <p className={styles.epicDescription}>
          <Inline text={epic.description} />
        </p>
      )}
      {epic.milestones.map((milestone, index) => (
        <MilestoneBlock key={`${milestone.name}-${index}`} milestone={milestone} />
      ))}
    </details>
  );
}

function MilestoneBlock({ milestone }: { milestone: Milestone }) {
  const progress = progressOf(milestone.features);
  const title =
    milestone.sprint !== null ? `Sprint ${milestone.sprint}: ${milestone.name}` : milestone.name || null;
  return (
    <div className={styles.milestone} data-scheduled={milestone.sprint !== null ? "true" : undefined}>
      {title && (
        <div className={styles.milestoneHead}>
          <span className={styles.milestoneName}>{title}</span>
          {milestone.sprint !== null && <StatusPill status={progress.status} small />}
        </div>
      )}
      <ul className={styles.features}>
        {milestone.features.map((feature, index) => (
          <FeatureRow key={index} feature={feature} />
        ))}
      </ul>
    </div>
  );
}

function FeatureRow({ feature }: { feature: Feature }) {
  return (
    <li className={styles.feature} data-done={feature.done ? "true" : undefined}>
      <span className={styles.box} aria-hidden="true">
        {feature.done && (
          <svg viewBox="0 0 12 12" width="12" height="12">
            <path d="M2.5 6.2 5 8.6l4.5-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        )}
      </span>
      <span className={styles.srOnly}>{feature.done ? "Live: " : "Planned: "}</span>
      <span>
        <Inline text={feature.text} />
      </span>
    </li>
  );
}

function StatusPill({ status, small }: { status: Status; small?: boolean }) {
  return (
    <span className={styles.pill} data-status={status} data-small={small ? "true" : undefined}>
      {STATUS_LABEL[status]}
    </span>
  );
}

function Bar({ done, total, large }: { done: number; total: number; large?: boolean }) {
  const pct = total === 0 ? 0 : (done / total) * 100;
  return (
    <div
      className={styles.bar}
      data-large={large ? "true" : undefined}
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={done}
      aria-label={`${done} of ${total} live`}
    >
      <span style={{ width: `${pct}%` }} />
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className={styles.stat}>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

/** `code` spans only: the roadmap's features are plain sentences. */
function Inline({ text }: { text: string }) {
  return (
    <>
      {text.split(/(`[^`]+`)/).map((part, i) =>
        part.startsWith("`") && part.endsWith("`") ? (
          <code key={i}>{part.slice(1, -1)}</code>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </>
  );
}

function agentLabel(agent: RoadmapAgent) {
  return agent.role ? `${agent.name}` : agent.name;
}

function anchor(agent: RoadmapAgent, epic: Epic) {
  return `${agent.id}-${epic.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "")}`;
}
