"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { ChangeEvent, FormEvent, ReactNode } from "react";
import type {
  Agent,
  Conversation,
  ConversationAction,
  ConversationCard,
  ConversationMessage,
  PlanStep,
  SheetFix,
} from "@/lib/types";
import {
  ConversationError,
  actInConversation,
  getConversation,
  sendToConversation,
  startConversation,
} from "@/lib/office-api";
import styles from "./ConversationChat.module.css";

const POLL_MS = 1500;
const ACCEPT = ".pdf,.xlsx,.xlsm";
/** Fixes Pablo proposes but that need a word with the supplier first start unticked. */
const UNTICKED_RULES = new Set(["price"]);

const storageKey = (agentId: string) => `conversation:${agentId}`;

/**
 * A step-by-step conversation with an agent that works through the agent service:
 * messages, files, and cards whose buttons answer the agent's questions.
 */
export function ConversationChat({ agent }: { agent: Agent }) {
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [sending, setSending] = useState(false);
  const logRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const begin = useCallback(async () => {
    setError(null);
    try {
      const fresh = await startConversation(agent.id);
      localStorage.setItem(storageKey(agent.id), fresh.id);
      setConversation(fresh);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [agent.id]);

  // Pick up the last conversation with this agent, or start one.
  useEffect(() => {
    let cancelled = false;
    const saved = localStorage.getItem(storageKey(agent.id));
    (async () => {
      if (saved) {
        try {
          const found = await getConversation(agent.id, saved);
          if (!cancelled) setConversation(found);
          return;
        } catch (e) {
          if (!(e instanceof ConversationError && e.status === 404)) {
            if (!cancelled)
              setError(e instanceof Error ? e.message : String(e));
            return;
          }
        }
      }
      if (!cancelled) await begin();
    })();
    return () => {
      cancelled = true;
    };
  }, [agent.id, begin]);

  // While the agent works, ask again every so often.
  const busy = Boolean(conversation?.busy);
  const conversationId = conversation?.id;
  useEffect(() => {
    if (!busy || !conversationId) return;
    const timer = setInterval(async () => {
      try {
        setConversation(await getConversation(agent.id, conversationId));
      } catch {
        // a missed poll is retried on the next tick
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [busy, conversationId, agent.id]);

  // Keep the newest message in view.
  const count = conversation?.messages.length ?? 0;
  useEffect(() => {
    const log = logRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [count, busy]);

  const run = useCallback(async (call: () => Promise<Conversation>) => {
    setSending(true);
    setError(null);
    try {
      setConversation(await call());
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return false;
    } finally {
      setSending(false);
    }
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!conversation || busy || sending) return;
    const text = draft.trim();
    if (!text && files.length === 0) return;
    const ok = await run(() =>
      sendToConversation(agent.id, conversation.id, text, files),
    );
    if (ok) {
      setDraft("");
      setFiles([]);
      if (fileRef.current) fileRef.current.value = "";
      inputRef.current?.focus();
    }
  }

  function pickFiles(event: ChangeEvent<HTMLInputElement>) {
    setFiles(Array.from(event.target.files ?? []));
  }

  const act = useCallback(
    (action: ConversationAction) => {
      if (!conversation) return;
      void run(() => actInConversation(agent.id, conversation.id, action));
    },
    [agent.id, conversation, run],
  );

  const locked = busy || sending || !conversation;

  return (
    <section className={styles.chat} aria-labelledby={`chat-${agent.id}`}>
      <div className={styles.bar}>
        <h3 id={`chat-${agent.id}`} className={styles.heading}>
          Work with {agent.name}
        </h3>
        <button
          type="button"
          className={styles.ghost}
          onClick={() => void begin()}
          disabled={busy || sending}
        >
          New conversation
        </button>
      </div>

      <div className={styles.log} ref={logRef} role="log" aria-live="polite">
        {conversation?.messages.map((message) => (
          <Message
            key={message.id}
            message={message}
            locked={locked}
            onAct={act}
          />
        ))}
        {(busy || sending) && (
          <p
            className={styles.bubble}
            data-from="agent"
            aria-label={`${agent.name} is working`}
          >
            <span className={styles.typing} aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            {busy && <span className={styles.working}>Working on it…</span>}
          </p>
        )}
        {error && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
      </div>

      <form className={styles.composer} onSubmit={submit}>
        {files.length > 0 && (
          <ul className={styles.picked} aria-label="Files to send">
            {files.map((file) => (
              <li key={file.name} className={styles.file}>
                {file.name}
              </li>
            ))}
          </ul>
        )}
        <div className={styles.row}>
          <label className={styles.attach} title="Attach PDF or Excel files">
            <input
              ref={fileRef}
              type="file"
              accept={ACCEPT}
              multiple
              onChange={pickFiles}
              disabled={locked}
              className={styles.hidden}
            />
            <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
              <path
                d="M16.5 6.5 8.6 14.4a2 2 0 0 0 2.8 2.8l8-8a4 4 0 0 0-5.7-5.7l-8 8a6 6 0 0 0 8.5 8.5l6.8-6.8"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
              />
            </svg>
            <span className={styles.hidden}>Attach files</span>
          </label>
          <input
            ref={inputRef}
            className={styles.input}
            type="text"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder={`Message ${agent.name}`}
            aria-label={`Message for ${agent.name}`}
            maxLength={4000}
            autoComplete="off"
            enterKeyHint="send"
          />
          <button
            type="submit"
            className={styles.send}
            disabled={locked || (!draft.trim() && files.length === 0)}
          >
            Send
          </button>
        </div>
      </form>
    </section>
  );
}

function Message({
  message,
  locked,
  onAct,
}: {
  message: ConversationMessage;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  return (
    <div className={styles.entry} data-from={message.from}>
      {(message.text || message.files.length > 0) && (
        <div className={styles.bubble} data-from={message.from}>
          {message.text && <Text text={message.text} />}
          {message.files.length > 0 && (
            <ul className={styles.sent}>
              {message.files.map((name) => (
                <li key={name} className={styles.file}>
                  {name}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      {message.card && (
        <Card card={message.card} locked={locked} onAct={onAct} />
      )}
    </div>
  );
}

/** Plain text with line breaks kept and links made clickable. */
function Text({ text }: { text: string }) {
  const parts: ReactNode[] = [];
  const pattern = /https?:\/\/[^\s)]+/g;
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    const at = match.index ?? 0;
    parts.push(text.slice(last, at));
    parts.push(
      <a key={at} href={match[0]} target="_blank" rel="noreferrer">
        {match[0].length > 48 ? "open in Odoo" : match[0]}
      </a>,
    );
    last = at + match[0].length;
  }
  parts.push(text.slice(last));
  return <p className={styles.text}>{parts}</p>;
}

function Card({
  card,
  locked,
  onAct,
}: {
  card: ConversationCard;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  if (card.type === "fixes")
    return <FixesCard card={card} locked={locked} onAct={onAct} />;
  return <PlanCard card={card} locked={locked} onAct={onAct} />;
}

function FixesCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "fixes" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  const [ticked, setTicked] = useState<Set<string>>(
    () =>
      new Set(
        card.items
          .filter((item) => !item.question && !UNTICKED_RULES.has(item.rule))
          .map((item) => item.id),
      ),
  );
  const accepted = new Set(card.accepted ?? []);

  if (card.items.length === 0) {
    return card.open ? (
      <div className={styles.card}>
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primary}
            disabled={locked}
            onClick={() => onAct({ type: "continue" })}
          >
            Continue
          </button>
        </div>
      </div>
    ) : null;
  }

  function toggle(id: string) {
    setTicked((all) => {
      const next = new Set(all);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <div className={styles.card} data-open={card.open}>
      <ul className={styles.items}>
        {card.items.map((item) => (
          <FixRow
            key={item.id}
            item={item}
            open={card.open}
            checked={card.open ? ticked.has(item.id) : accepted.has(item.id)}
            onToggle={() => toggle(item.id)}
          />
        ))}
      </ul>
      {card.open && (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primary}
            disabled={locked || ticked.size === 0}
            onClick={() =>
              onAct({ type: "apply_fixes", accepted: [...ticked] })
            }
          >
            Apply {ticked.size} fix{ticked.size === 1 ? "" : "es"}
          </button>
          <button
            type="button"
            className={styles.ghost}
            disabled={locked}
            onClick={() => onAct({ type: "continue" })}
          >
            Continue as it is
          </button>
        </div>
      )}
    </div>
  );
}

function FixRow({
  item,
  open,
  checked,
  onToggle,
}: {
  item: SheetFix;
  open: boolean;
  checked: boolean;
  onToggle: () => void;
}) {
  const body = (
    <>
      <span className={styles.where}>
        Row {item.row} · {item.column} ·{" "}
        <span className={styles.sku}>{item.sku}</span>
      </span>
      <span className={styles.change}>
        <del>{item.current || "(empty)"}</del>
        {item.proposed !== null && (
          <>
            <span aria-hidden="true"> → </span>
            <ins>{item.proposed}</ins>
          </>
        )}
      </span>
      <span className={styles.reason}>{item.reason}</span>
    </>
  );
  if (item.question) {
    return (
      <li className={styles.item} data-question="true">
        <span className={styles.badge}>Question</span>
        <span className={styles.itemBody}>{body}</span>
      </li>
    );
  }
  return (
    <li className={styles.item} data-checked={checked}>
      <label className={styles.itemLabel}>
        <input
          type="checkbox"
          checked={checked}
          disabled={!open}
          onChange={onToggle}
        />
        <span className={styles.itemBody}>{body}</span>
      </label>
    </li>
  );
}

const KIND_LABEL: Record<PlanStep["kind"], string> = {
  product: "Products",
  photo: "Photos from Drive",
  part: "Kit parts (one per box)",
  kit_bom: "Kit BoMs",
  vendor_price: "Vendor prices",
  packaging: "Packagings",
};
const STATUS_LABEL: Record<PlanStep["status"], string> = {
  create: "create",
  update: "update",
  exists: "exists",
  question: "held",
};

function PlanCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "odoo_plan" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  const kinds = Object.keys(KIND_LABEL) as PlanStep["kind"][];
  const toWrite = card.counts.create + (card.counts.update ?? 0);
  const onlyUpdates = card.counts.create === 0 && toWrite > 0;
  return (
    <div className={styles.card} data-open={card.open}>
      <p className={styles.counts}>
        <strong>{card.counts.create}</strong> to create
        {card.counts.update ? (
          <>
            {" "}
            · <strong>{card.counts.update}</strong> to update
          </>
        ) : null}{" "}
        · {card.counts.exists} already in Odoo · {card.counts.question} held
      </p>
      {kinds.map((kind) => {
        const steps = card.steps.filter((step) => step.kind === kind);
        if (steps.length === 0) return null;
        const work = steps.filter(
          (step) => step.status === "create" || step.status === "update",
        ).length;
        const held = steps.filter((step) => step.status === "question").length;
        return (
          <details
            key={kind}
            className={styles.group}
            open={card.open && (work > 0 || held > 0) ? true : undefined}
          >
            <summary>
              {KIND_LABEL[kind]} ({steps.length}
              {work > 0 && work < steps.length ? `, ${work} to write` : ""}
              {held > 0 ? `, ${held} held` : ""})
            </summary>
            <ul className={styles.steps}>
              {steps.map((step) => (
                <li
                  key={`${step.kind}-${step.sku}`}
                  className={styles.step}
                  data-status={step.status}
                >
                  <span className={styles.status}>
                    {STATUS_LABEL[step.status]}
                  </span>
                  <span>
                    {step.summary}
                    {step.kind !== "product" && (
                      <span className={styles.stepSku}>{step.sku}</span>
                    )}
                    {step.note && (
                      <span className={styles.reason}> — {step.note}</span>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          </details>
        );
      })}
      {card.questions.map((question) => (
        <p key={question} className={styles.reason}>
          {question}
        </p>
      ))}
      {card.open && (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primary}
            disabled={locked || toWrite === 0}
            onClick={() => onAct({ type: "confirm_odoo" })}
          >
            {onlyUpdates ? "Update Odoo" : "Write to Odoo"}
          </button>
        </div>
      )}
    </div>
  );
}
