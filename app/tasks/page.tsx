import type { Metadata } from "next";
import { ChibiPortrait } from "@/components/Chibi";
import { agents } from "@/lib/agents";
import { lookFor } from "@/lib/looks";
import type { TaskStatus } from "@/lib/types";
import styles from "./tasks.module.css";

export const metadata: Metadata = {
  title: "Tasks · Mansa digital office",
};

const COLUMNS: { status: TaskStatus; title: string; hint: string }[] = [
  { status: "needs-approval", title: "Needs your approval", hint: "Agents wait for a yes before they act." },
  { status: "running", title: "Running", hint: "Working now, or on every new event." },
  { status: "scheduled", title: "Scheduled", hint: "Runs on its next turn." },
];

export default function TasksPage() {
  const all = agents.flatMap((agent) => agent.tasks.map((task) => ({ agent, task })));

  return (
    <main className={styles.page}>
      <header className={styles.head}>
        <h1 className={styles.title}>Tasks</h1>
        <p className={styles.lede}>
          Every task the agents hold, {all.length} in all, by what it needs from you.
        </p>
      </header>

      <div className={styles.board}>
        {COLUMNS.map(({ status, title, hint }) => {
          const items = all.filter(({ task }) => task.status === status);
          return (
            <section key={status} className={styles.column} data-status={status} aria-labelledby={`col-${status}`}>
              <h2 className={styles.columnTitle} id={`col-${status}`}>
                {title}
                <span className={styles.count}>{items.length}</span>
              </h2>
              <p className={styles.columnHint}>{hint}</p>
              <ul className={styles.list}>
                {items.map(({ agent, task }) => (
                  <li key={task.id} className={styles.card}>
                    <span className={styles.face}>
                      <ChibiPortrait look={lookFor(agent.id)} />
                    </span>
                    <span className={styles.cardText}>
                      <span className={styles.task}>{task.title}</span>
                      <span className={styles.meta}>
                        {agent.name} · {agent.role} · {task.cadence}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </main>
  );
}
