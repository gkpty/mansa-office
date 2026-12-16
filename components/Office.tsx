"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Agent, ChatMessage } from "@/lib/types";
import { desks, lookFor } from "@/lib/looks";
import { sendMessage } from "@/lib/office-api";
import { AgentPanel } from "./AgentPanel";
import { AgentStation } from "./AgentStation";
import { ChibiPortrait } from "./Chibi";
import { OfficeBackdrop } from "./OfficeBackdrop";
import styles from "./Office.module.css";

/** How long the "typing" dots show at least, so a fast reply still reads as a reply. */
const MIN_REPLY_DELAY_MS = 700;

function wait(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export default function Office({ agents }: { agents: Agent[] }) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [threads, setThreads] = useState<Record<string, ChatMessage[]>>({});
  const [waiting, setWaiting] = useState<Record<string, boolean>>({});

  const stageRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLElement | null>(null);
  const messageCount = useRef(0);

  const selected = agents.find((agent) => agent.id === selectedId) ?? null;

  // Bring the selected agent into view when the panel narrows the room.
  useEffect(() => {
    if (!selectedId) return;
    const stage = stageRef.current;
    const station = stage?.querySelector<HTMLElement>(`[data-agent="${selectedId}"]`);
    if (!stage || !station) return;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const frame = requestAnimationFrame(() => {
      const target = station.offsetLeft + station.offsetWidth / 2 - stage.clientWidth / 2;
      stage.scrollTo({ left: target, behavior: calm ? "auto" : "smooth" });
    });
    return () => cancelAnimationFrame(frame);
  }, [selectedId]);

  const select = useCallback((agentId: string, trigger: HTMLElement) => {
    triggerRef.current = trigger;
    setSelectedId(agentId);
  }, []);

  const close = useCallback(() => {
    setSelectedId(null);
    triggerRef.current?.focus();
  }, []);

  const append = useCallback((agentId: string, message: ChatMessage) => {
    setThreads((all) => ({ ...all, [agentId]: [...(all[agentId] ?? []), message] }));
  }, []);

  const send = useCallback(
    async (agent: Agent, text: string) => {
      messageCount.current += 1;
      append(agent.id, {
        id: `local-${messageCount.current}`,
        agentId: agent.id,
        from: "you",
        text,
        sentAt: new Date().toISOString(),
      });
      setWaiting((all) => ({ ...all, [agent.id]: true }));
      try {
        const [reply] = await Promise.all([sendMessage(agent.id, text), wait(MIN_REPLY_DELAY_MS)]);
        append(agent.id, reply);
      } catch {
        messageCount.current += 1;
        append(agent.id, {
          id: `local-${messageCount.current}`,
          agentId: agent.id,
          from: "agent",
          text: `Your message did not reach ${agent.name}. Check your connection and send it again.`,
          sentAt: new Date().toISOString(),
        });
      } finally {
        setWaiting((all) => ({ ...all, [agent.id]: false }));
      }
    },
    [append],
  );

  return (
    <main className={styles.office} data-panel-open={selected ? "true" : undefined}>
      <div className={styles.stage} ref={stageRef}>
        <div className={styles.scene}>
          <OfficeBackdrop />

          <header className={styles.sign}>
            <h1 className={styles.signTitle}>
              Mansa
              <br />
              digital office
            </h1>
            <p className={styles.signHint}>
              <span className={styles.forPointer}>
                Hover an agent to meet them.
                <br />
                Click one to give them a task.
              </span>
              <span className={styles.forTouch}>Tap an agent to give them a task.</span>
            </p>
          </header>

          {agents.map((agent, index) => {
            const spot = desks[agent.id];
            if (!spot) return null;
            return (
              <AgentStation
                key={agent.id}
                agent={agent}
                look={lookFor(agent.id)}
                spot={spot}
                order={index}
                selected={agent.id === selectedId}
                onSelect={select}
              />
            );
          })}
        </div>
      </div>

      {/* The same agents as a list. Shown on screens too narrow to see the whole room. */}
      <nav className={styles.roster} aria-label="Agents">
        {agents.map((agent) => (
          <button
            key={agent.id}
            type="button"
            className={styles.rosterRow}
            data-selected={agent.id === selectedId ? "true" : undefined}
            onClick={(event) => select(agent.id, event.currentTarget)}
          >
            <span className={styles.rosterFace}>
              <ChibiPortrait look={lookFor(agent.id)} />
            </span>
            <span className={styles.rosterText}>
              <span className={styles.rosterName}>{agent.name}</span>
              <span className={styles.rosterRole}>{agent.role}</span>
              <span className={styles.rosterIntro}>{agent.intro}</span>
            </span>
          </button>
        ))}
      </nav>

      {selected && (
        <AgentPanel
          key={selected.id}
          agent={selected}
          look={lookFor(selected.id)}
          messages={threads[selected.id] ?? []}
          waiting={Boolean(waiting[selected.id])}
          onSend={(text) => send(selected, text)}
          onClose={close}
        />
      )}
    </main>
  );
}
