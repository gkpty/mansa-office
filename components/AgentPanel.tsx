"use client";

import { useEffect, useRef, useState } from "react";
import type { CSSProperties, FormEvent } from "react";
import type { Agent, ChatMessage, TaskStatus } from "@/lib/types";
import type { AgentLook } from "@/lib/looks";
import { CONVERSATION_AGENTS } from "@/lib/conversations";
import { ChibiPortrait } from "./Chibi";
import { ConversationChat } from "./ConversationChat";
import styles from "./AgentPanel.module.css";

const STATUS_LABEL: Record<TaskStatus, string> = {
  "needs-approval": "Needs your approval",
  running: "Running",
  scheduled: "Scheduled",
};

/** What needs the reader comes first. */
const STATUS_ORDER: TaskStatus[] = ["needs-approval", "running", "scheduled"];

interface Props {
  agent: Agent;
  look: AgentLook;
  messages: ChatMessage[];
  /** True while the agent's reply is on its way. */
  waiting: boolean;
  onSend: (text: string) => void;
  onClose: () => void;
}

/** The view that opens when an agent is clicked: who they are, their tasks and a chat. */
export function AgentPanel({ agent, look, messages, waiting, onSend, onClose }: Props) {
  const [draft, setDraft] = useState("");
  const panelRef = useRef<HTMLElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const titleId = `panel-title-${agent.id}`;
  const conversational = CONVERSATION_AGENTS.has(agent.id);

  // With a mouse, land in the message box. On touch, do not pop the keyboard open.
  useEffect(() => {
    const precise = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    if (precise) inputRef.current?.focus();
    else panelRef.current?.focus();
  }, []);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  // Keep the newest message in view.
  useEffect(() => {
    const log = logRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [messages.length, waiting]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || waiting) return;
    onSend(text);
    setDraft("");
  }

  return (
    <aside
      ref={panelRef}
      className={styles.panel}
      role="dialog"
      aria-labelledby={titleId}
      tabIndex={-1}
      data-mode={conversational ? "conversation" : "chat"}
      style={{ "--agent": look.outfit } as CSSProperties}
    >
      <header className={styles.head}>
        <span className={styles.portrait}>
          <ChibiPortrait look={look} className={styles.portraitArt} />
        </span>
        <div className={styles.identity}>
          <h2 id={titleId} className={styles.name}>
            {agent.name}
          </h2>
          <p className={styles.role}>{agent.role}</p>
        </div>
        <button type="button" className={styles.close} onClick={onClose} aria-label={`Close ${agent.name}`}>
          <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <path d="M6 6 L18 18 M18 6 L6 18" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" />
          </svg>
        </button>
      </header>

      {conversational ? (
        <details className={styles.about}>
          <summary>About {agent.name} and his tasks</summary>
          <div className={styles.body}>
            <p className={styles.intro}>{agent.intro}</p>
            <p className={styles.helps}>Works for {lowerFirst(agent.helps)}.</p>

            <section aria-labelledby={`tasks-${agent.id}`}>
              <h3 id={`tasks-${agent.id}`} className={styles.heading}>
                Tasks
              </h3>
              {STATUS_ORDER.map((status) => {
                const group = agent.tasks.filter((task) => task.status === status);
                if (group.length === 0) return null;
                return (
                  <div key={status} className={styles.group} data-status={status}>
                    <h4 className={styles.groupLabel}>
                      <span className={styles.dot} aria-hidden="true" />
                      {STATUS_LABEL[status]}
                    </h4>
                    <ul className={styles.tasks}>
                      {group.map((task) => (
                        <li key={task.id} className={styles.task}>
                          <span className={styles.taskTitle}>{task.title}</span>
                          <span className={styles.taskCadence}>{task.cadence}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                );
              })}
            </section>
          </div>
        </details>
      ) : (
        <div className={styles.body}>
          <p className={styles.intro}>{agent.intro}</p>
          <p className={styles.helps}>Works for {lowerFirst(agent.helps)}.</p>

          <section aria-labelledby={`tasks-${agent.id}`}>
            <h3 id={`tasks-${agent.id}`} className={styles.heading}>
              Tasks
            </h3>
            {STATUS_ORDER.map((status) => {
              const group = agent.tasks.filter((task) => task.status === status);
              if (group.length === 0) return null;
              return (
                <div key={status} className={styles.group} data-status={status}>
                  <h4 className={styles.groupLabel}>
                    <span className={styles.dot} aria-hidden="true" />
                    {STATUS_LABEL[status]}
                  </h4>
                  <ul className={styles.tasks}>
                    {group.map((task) => (
                      <li key={task.id} className={styles.task}>
                        <span className={styles.taskTitle}>{task.title}</span>
                        <span className={styles.taskCadence}>{task.cadence}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </section>
        </div>
      )}

      {conversational ? (
        <ConversationChat agent={agent} />
      ) : (
        <section className={styles.chat} aria-labelledby={`chat-${agent.id}`}>
          <h3 id={`chat-${agent.id}`} className={styles.heading}>
            Ask {agent.name}
          </h3>
          <div className={styles.log} ref={logRef} role="log" aria-live="polite">
            <p className={styles.message} data-from="agent">
              Hi, I&apos;m {agent.name}. Tell me what you need.
            </p>
            {messages.map((message) => (
              <p key={message.id} className={styles.message} data-from={message.from}>
                {message.text}
              </p>
            ))}
            {waiting && (
              <p className={styles.message} data-from="agent" aria-label={`${agent.name} is typing`}>
                <span className={styles.typing} aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </span>
              </p>
            )}
          </div>
          <form className={styles.composer} onSubmit={submit}>
            <input
              ref={inputRef}
              className={styles.input}
              type="text"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder={`Ask ${agent.name} to do something`}
              aria-label={`Message for ${agent.name}`}
              maxLength={2000}
              autoComplete="off"
              enterKeyHint="send"
            />
            <button type="submit" className={styles.send} disabled={!draft.trim() || waiting}>
              Send
            </button>
          </form>
        </section>
      )}
    </aside>
  );
}

/** "The two saleswomen" reads as "Works for the two saleswomen". Names keep their capital. */
function lowerFirst(text: string) {
  return text.startsWith("The ") ? `the ${text.slice(4)}` : text;
}
