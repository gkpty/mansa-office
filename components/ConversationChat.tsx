"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { ChangeEvent, FormEvent, KeyboardEvent, ReactNode } from "react";
import type {
  Agent,
  Conversation,
  ConversationAction,
  ConversationCard,
  LandedInputs,
  ConversationMessage,
  PlanStep,
  ProjectHealth,
  QuestionAnswer,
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
const ACCEPT = ".pdf,.xlsx,.xlsm,.csv,.jpg,.jpeg,.png";
/** The service takes at most this many files in one message. */
const MAX_FILES = 12;
/** Fixes Pablo proposes but that need a word with the supplier first start unticked. */
// Changes Gabriel opts into: a price, or a supplier code a vendor may also use.
const UNTICKED_RULES = new Set(["price", "upholstery_ref"]);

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
  const inputRef = useRef<HTMLTextAreaElement>(null);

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

  // Enter or Cmd/Ctrl+Enter sends; Shift+Enter starts a new line. Not while
  // an input method is composing (Chinese or Vietnamese typing).
  function sendOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (
      event.key !== "Enter" ||
      event.shiftKey ||
      event.nativeEvent.isComposing
    )
      return;
    event.preventDefault();
    event.currentTarget.form?.requestSubmit();
  }

  function pickFiles(event: ChangeEvent<HTMLInputElement>) {
    // Each pick adds to the files already chosen; the same file twice counts once.
    const picked = Array.from(event.target.files ?? []);
    event.target.value = "";
    setFiles((current) => {
      const seen = new Set(current.map(fileKey));
      const added = picked.filter((f) => !seen.has(fileKey(f)));
      return [...current, ...added].slice(0, MAX_FILES);
    });
  }

  function removeFile(key: string) {
    setFiles((current) => current.filter((f) => fileKey(f) !== key));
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
              <li key={fileKey(file)} className={styles.file}>
                {file.name}
                <button
                  type="button"
                  className={styles.removeFile}
                  onClick={() => removeFile(fileKey(file))}
                  disabled={locked}
                  aria-label={`Remove ${file.name}`}
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}
        <div className={styles.row}>
          <label
            className={styles.attach}
            title={
              files.length >= MAX_FILES
                ? `At most ${MAX_FILES} files per message`
                : "Attach PDF, Excel, CSV, JPEG or PNG files"
            }
          >
            <input
              ref={fileRef}
              type="file"
              accept={ACCEPT}
              multiple
              onChange={pickFiles}
              disabled={locked || files.length >= MAX_FILES}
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
          <textarea
            ref={inputRef}
            className={styles.input}
            rows={1}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={sendOnEnter}
            placeholder={`Message ${agent.name} (Shift+Enter for a new line)`}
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
  if (card.type === "materials")
    return <MaterialsCard card={card} locked={locked} onAct={onAct} />;
  if (card.type === "photo_sort")
    return <PhotoSortCard card={card} locked={locked} onAct={onAct} />;
  if (card.type === "landed_inputs")
    return <LandedInputsCard card={card} locked={locked} onAct={onAct} />;
  if (card.type === "landed_costs") return <LandedCostsCard card={card} />;
  if (card.type === "project_status")
    return <ProjectStatusCard card={card} locked={locked} onAct={onAct} />;
  if (card.type === "project_orders")
    return <ProjectOrdersCard card={card} locked={locked} onAct={onAct} />;
  if (card.type === "task_updates")
    return <TaskUpdatesCard card={card} locked={locked} onAct={onAct} />;
  if (card.type === "project_preview")
    return <ProjectPreviewCard card={card} locked={locked} onAct={onAct} />;
  if (card.type === "recovery_options")
    return <RecoveryCard card={card} locked={locked} onAct={onAct} />;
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
        {item.row === 0
          ? "New row"
          : item.tab && item.tab !== "products"
            ? `${item.tab} row ${item.row}`
            : `Row ${item.row}`}{" "}
        · {item.column} · <span className={styles.sku}>{item.sku}</span>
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
  uom: "Units of measure",
  vendor: "Material vendors",
  material: "Materials",
  material_price: "Material vendor prices",
  material_po: "Material purchase orders (draft, to the factory)",
  part_price: "Kit parts bought from the factory",
  subcontract_bom: "Subcontracting BoMs",
  product_cost: "Product costs",
  purchase_order: "Purchase order (draft)",
  po_arrival: "Expected arrival",
  landed_cost: "Landed costs (draft)",
};
const PLAN_BUTTON: Record<string, string> = {
  confirm_materials: "Write materials to Odoo",
  confirm_po: "Create the draft purchase order",
  confirm_landed: "Write the landed costs to Odoo",
  confirm_arrival: "Set the expected arrival",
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
            onClick={() => onAct({ type: card.action ?? "confirm_odoo" })}
          >
            {card.action && card.action in PLAN_BUTTON
              ? PLAN_BUTTON[card.action]
              : onlyUpdates
                ? "Update Odoo"
                : "Write to Odoo"}
          </button>
        </div>
      )}
    </div>
  );
}

const money = (value: number | null | undefined) =>
  value === null || value === undefined
    ? "—"
    : value.toLocaleString("en-US", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      });

function MaterialsCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "materials" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  const initial = card.materials.filter((m) => m.absorb).map((m) => m.sku);
  const [absorb, setAbsorb] = useState<Set<string>>(() => new Set(initial));
  const changed =
    absorb.size !== initial.length || initial.some((sku) => !absorb.has(sku));

  function toggle(sku: string) {
    setAbsorb((all) => {
      const next = new Set(all);
      if (next.has(sku)) next.delete(sku);
      else next.add(sku);
      return next;
    });
  }

  return (
    <div className={styles.card} data-open={card.open}>
      <ul className={styles.items}>
        {card.materials.map((m) => (
          <li
            key={m.sku}
            className={styles.item}
            data-question={!m.sure || m.landed === null ? "true" : undefined}
          >
            <span className={styles.itemBody}>
              <span className={styles.where}>
                {m.name} · {m.kind} ·{" "}
                <span className={styles.sku}>{m.sku}</span>
                {!m.sure && <span className={styles.badge}> check </span>}
              </span>
              <span className={styles.reason}>
                {m.vendor || "No invoice yet"}
                {m.vendor_code ? ` · ${m.vendor_code}` : ""}
                {m.bought ? ` · ${m.bought}` : ""}
                {m.width !== null &&
                  ` · roll ${m.width.toFixed(2)} m${m.width_assumed ? " (assumed)" : ""}`}
              </span>
              {m.landed !== null && (
                <span>
                  <strong>
                    {money(m.landed)} per {m.unit}
                  </strong>{" "}
                  landed = {money(m.price)} price + {money(m.shipping)} shipping
                  + {money(m.charges)} duties and other
                </span>
              )}
              {m.consumption && (
                <span className={styles.reason}>{m.consumption}</span>
              )}
              {m.landed !== null && (
                <span className={styles.reason}>
                  Bought {m.stock_qty} {m.unit}, used {m.used} {m.unit}
                  {m.leftover > 0
                    ? `, ${m.leftover} ${m.unit} left over (${money(m.leftover_value)})`
                    : ""}
                </span>
              )}
              {m.all_used ? (
                <span className={styles.reason}>
                  All of it went into the pieces, so all of it is charged to
                  them.
                </span>
              ) : (
                m.leftover > 0 && (
                  <label className={styles.itemLabel}>
                    <input
                      type="checkbox"
                      checked={absorb.has(m.sku)}
                      disabled={!card.open}
                      onChange={() => toggle(m.sku)}
                    />
                    <span>Spread the leftover over its products</span>
                  </label>
                )
              )}
              <span className={styles.reason}>{m.reason}</span>
            </span>
          </li>
        ))}
      </ul>

      <details className={styles.group} open={card.open ? true : undefined}>
        <summary>Product costs ({card.products.length})</summary>
        <ul className={styles.steps}>
          {card.products.map((p) => (
            <li key={`${p.sku}-${p.material}`} className={styles.step}>
              <span>
                <span className={styles.sku}>{p.sku}</span>
                <span className={styles.stepSku}>
                  {p.total === null
                    ? "waits for its invoice or consumption"
                    : `${money(p.factory_cost)} factory + ${p.per_piece} ${p.unit} × landed = ${money(p.material_cost)} material → ${money(p.total)}`}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </details>

      {(card.conversions ?? []).length > 0 && (
        <div className={styles.group}>
          <strong>Converted to USD</strong>
          <ul className={styles.steps}>
            {(card.conversions ?? []).map((c) => (
              <li key={c} className={styles.reason}>
                {c}
              </li>
            ))}
          </ul>
        </div>
      )}
      {card.questions.length > 0 && (
        <Questions
          questions={card.questions}
          open={card.open}
          locked={locked}
          onSend={(answers) =>
            onAct({ type: "materials_answer", answers, accepted: [...absorb] })
          }
        />
      )}
      {card.problems.length > 0 && (
        <div className={styles.group}>
          <strong>Missing</strong>
          <ul className={styles.steps}>
            {card.problems.map((p) => (
              <li key={p} className={styles.reason}>
                {p}
              </li>
            ))}
          </ul>
        </div>
      )}

      {card.open && (
        <div className={styles.actions}>
          {changed && (
            <button
              type="button"
              className={styles.ghost}
              disabled={locked}
              onClick={() =>
                onAct({ type: "materials_recost", accepted: [...absorb] })
              }
            >
              Recalculate
            </button>
          )}
          <button
            type="button"
            className={styles.primary}
            disabled={locked}
            onClick={() =>
              onAct({ type: "materials_confirm", accepted: [...absorb] })
            }
          >
            Looks right
          </button>
        </div>
      )}
    </div>
  );
}

function fileKey(file: File): string {
  return `${file.name}:${file.size}:${file.lastModified}`;
}

/** Questions a plain yes or no can answer; the rest need a value typed in. */
function isYesNo(question: string): boolean {
  const asks = question.trim();
  return (
    (asks.includes("?") || /\bconfirm\b/i.test(asks)) &&
    !/^(what|which|how|when|where|who)\b/i.test(asks)
  );
}

function Questions({
  questions,
  open,
  locked,
  onSend,
}: {
  questions: string[];
  open: boolean;
  locked: boolean;
  onSend: (answers: QuestionAnswer[]) => void;
}) {
  const [answers, setAnswers] = useState<Record<string, QuestionAnswer>>({});
  const answered = Object.values(answers).filter(
    (a) => a.answer !== null || a.comment.trim(),
  );

  function set(question: string, change: Partial<QuestionAnswer>) {
    setAnswers((all) => {
      const was = all[question] ?? { question, answer: null, comment: "" };
      return { ...all, [question]: { ...was, ...change } };
    });
  }

  return (
    <div className={styles.group}>
      <strong>Questions ({questions.length})</strong>
      <ol className={styles.questions}>
        {questions.map((q) => {
          const a = answers[q];
          const yesNo = isYesNo(q);
          return (
            <li key={q} className={styles.question}>
              <span>{q}</span>
              {open && (
                <span className={styles.answerRow}>
                  {yesNo && (
                    <span
                      className={styles.yesNo}
                      role="group"
                      aria-label="Answer"
                    >
                      {(["yes", "no"] as const).map((choice) => (
                        <button
                          key={choice}
                          type="button"
                          aria-pressed={a?.answer === choice}
                          disabled={locked}
                          onClick={() =>
                            set(q, {
                              answer: a?.answer === choice ? null : choice,
                            })
                          }
                        >
                          {choice === "yes" ? "Yes" : "No"}
                        </button>
                      ))}
                    </span>
                  )}
                  <input
                    className={styles.comment}
                    type="text"
                    value={a?.comment ?? ""}
                    disabled={locked}
                    onChange={(event) =>
                      set(q, { comment: event.target.value })
                    }
                    placeholder={
                      !yesNo
                        ? "Your answer"
                        : a?.answer === "no"
                          ? "What is it instead?"
                          : "Comment (optional)"
                    }
                    aria-label={`Answer to: ${q}`}
                    data-wanted={
                      !yesNo || a?.answer === "no" ? "true" : undefined
                    }
                  />
                </span>
              )}
            </li>
          );
        })}
      </ol>
      {open && (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primary}
            disabled={locked || answered.length === 0}
            onClick={() => {
              onSend(answered);
              setAnswers({});
            }}
          >
            Send {answered.length || ""} answer
            {answered.length === 1 ? "" : "s"}
          </button>
        </div>
      )}
    </div>
  );
}

function PhotoSortCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "photo_sort" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  const placed = card.items.filter((item) => item.sku);
  const [ticked, setTicked] = useState<Set<string>>(
    () => new Set(card.accepted ?? placed.map((item) => item.file_id)),
  );
  const toggle = (id: string) =>
    setTicked((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const unplaced = card.items.filter((item) => !item.sku);
  return (
    <div className={styles.card} data-open={card.open}>
      <ul className={styles.items}>
        {placed.map((item) => (
          <li key={item.file_id} className={styles.item}>
            <label className={styles.itemLabel}>
              <input
                type="checkbox"
                checked={ticked.has(item.file_id)}
                disabled={!card.open || locked}
                onChange={() => toggle(item.file_id)}
              />
              <span className={styles.itemBody}>
                <span className={styles.where}>
                  {item.name} → <span className={styles.sku}>{item.sku}</span>
                </span>
                <span className={styles.reason}>by {item.how}</span>
              </span>
            </label>
          </li>
        ))}
      </ul>
      {unplaced.length > 0 && (
        <details className={styles.group}>
          <summary>
            Not placed ({unplaced.length}): they stay where they are
          </summary>
          <ul className={styles.steps}>
            {unplaced.map((item) => (
              <li key={item.file_id} className={styles.step}>
                {item.name} <span className={styles.reason}>— {item.how}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
      {card.open && (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primary}
            disabled={locked || ticked.size === 0}
            onClick={() =>
              onAct({ type: "confirm_photos", accepted: [...ticked] })
            }
          >
            File {ticked.size} photo{ticked.size === 1 ? "" : "s"}
          </button>
        </div>
      )}
    </div>
  );
}

const LANDED_FIELDS: {
  key: keyof LandedInputs;
  label: string;
  unit: "%" | "USD";
}[] = [
  { key: "duty_percent", label: "Import duty (DAI), on CIF", unit: "%" },
  { key: "import_tax_percent", label: "ITBMS, on CIF + duty", unit: "%" },
  { key: "local_transport", label: "Local transport", unit: "USD" },
  { key: "customs", label: "Customs broker and fees", unit: "USD" },
  { key: "handling", label: "Handling and storage", unit: "USD" },
  { key: "other", label: "Other", unit: "USD" },
];

function LandedInputsCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "landed_inputs" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      LANDED_FIELDS.map(({ key }) => [
        key,
        card.values[key] === null ? "" : String(card.values[key]),
      ]),
    ),
  );
  const send = () =>
    onAct({
      type: "landed_estimate",
      values: Object.fromEntries(
        LANDED_FIELDS.map(({ key }) => {
          const text = values[key].trim().replace(",", ".");
          const n = Number(text);
          return [key, text === "" || Number.isNaN(n) ? null : n];
        }),
      ),
    });
  return (
    <div className={styles.card} data-open={card.open}>
      <ul className={styles.items}>
        {LANDED_FIELDS.map(({ key, label, unit }) => (
          <li key={key} className={styles.item}>
            <label className={styles.answerRow}>
              <span className={styles.itemBody}>
                {label}
                {card.quoted.includes(key) && (
                  <span className={styles.reason}> — also on the quote</span>
                )}
              </span>
              <input
                className={styles.comment}
                inputMode="decimal"
                placeholder={unit === "%" ? "e.g. 10" : "blank if unknown"}
                value={values[key]}
                disabled={!card.open || locked}
                onChange={(event) =>
                  setValues((v) => ({ ...v, [key]: event.target.value }))
                }
                aria-label={`${label} (${unit})`}
              />
              <span className={styles.reason}>{unit}</span>
            </label>
          </li>
        ))}
      </ul>
      <p className={styles.reason}>
        Leave a box blank if you don&apos;t know it yet; put 0 when there is
        none.
      </p>
      {card.open && (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primary}
            disabled={locked}
            onClick={send}
          >
            Estimate
          </button>
        </div>
      )}
    </div>
  );
}

function LandedCostsCard({
  card,
}: {
  card: Extract<ConversationCard, { type: "landed_costs" }>;
}) {
  return (
    <div className={styles.card} data-open="true">
      <p className={styles.counts}>
        {card.kind === "estimate" ? "Estimated" : "Actual"} landed costs:{" "}
        <strong>{money(card.total)}</strong> USD on {money(card.goods)} of goods
        {card.percent !== null ? ` (${card.percent}%)` : ""}
      </p>
      <ul className={styles.steps}>
        {card.by_type.map((t) => (
          <li key={t.type} className={styles.step}>
            <span>
              {t.label}: <strong>{money(t.amount)}</strong>
              {t.estimate !== null && t.estimate !== t.amount && (
                <span className={styles.reason}>
                  {" "}
                  — estimated {money(t.estimate)}
                </span>
              )}
            </span>
          </li>
        ))}
      </ul>
      <details className={styles.group}>
        <summary>Where each amount comes from ({card.lines.length})</summary>
        <ul className={styles.steps}>
          {card.lines.map((line, i) => (
            <li
              key={i}
              className={styles.step}
              data-status={line.actual ? "create" : "exists"}
            >
              <span className={styles.status}>
                {line.actual ? "bill" : "estimate"}
              </span>
              <span>
                {line.label}: {money(line.amount_usd)} — {line.description}
                <span className={styles.stepSku}>{line.source}</span>
                {line.original && (
                  <span className={styles.reason}> ({line.original})</span>
                )}
              </span>
            </li>
          ))}
        </ul>
      </details>
      <details className={styles.group}>
        <summary>
          Cost per piece once landed ({card.products.length} products, spread by
          value)
        </summary>
        <ul className={styles.steps}>
          {card.products.map((p) => (
            <li key={p.sku} className={styles.step}>
              <span>
                <span className={styles.sku}>{p.sku}</span> × {p.quantity}:{" "}
                {money(p.unit_price)} → <strong>{money(p.landed_unit)}</strong>
              </span>
            </li>
          ))}
        </ul>
      </details>
      {card.missing.length > 0 && (
        <p className={styles.reason}>
          Still missing: {card.missing.join(", ")}.
        </p>
      )}
    </div>
  );
}

/* Elizabeth's cards ------------------------------------------------------- */

const HEALTH_LABEL: Record<ProjectHealth, string> = {
  on_track: "On track",
  at_risk: "At risk",
  late: "Late",
};

/** "22 Jan" from "2027-01-22". */
function shortDay(iso: string | null): string {
  if (!iso) return "?";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  });
}

function ProjectStatusCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "project_status" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  return (
    <div className={styles.card}>
      <ul className={styles.items}>
        {card.projects.map((p) => (
          <li key={p.id} className={styles.item}>
            <div className={styles.projectHead}>
              <a
                href={p.url}
                target="_blank"
                rel="noreferrer"
                className={styles.where}
              >
                {p.name}
              </a>
              <span className={styles.health} data-health={p.health ?? "none"}>
                {p.health ? HEALTH_LABEL[p.health] : "No status"}
              </span>
            </div>
            <p className={styles.reason}>
              {p.progress.done} of {p.progress.total} tasks done
              {p.forecast_end && <> · heading for {shortDay(p.forecast_end)}</>}
              {p.promised_end && <>, promised {shortDay(p.promised_end)}</>}
              {(p.slip_days ?? 0) > 0 && (
                <strong className={styles.slip}>
                  {" "}
                  · {p.slip_days} day{p.slip_days === 1 ? "" : "s"} late
                </strong>
              )}
            </p>
            {p.late.length > 0 && (
              <p className={styles.lines}>
                <b>Late:</b> {p.late.join("; ")}
              </p>
            )}
            {p.unscheduled.length > 0 && (
              <p className={styles.lines}>
                <b>Ready, no dates:</b> {p.unscheduled.join("; ")}
              </p>
            )}
            {p.next.length > 0 && (
              <p className={styles.lines}>
                <b>This week:</b> {p.next.join("; ")}
              </p>
            )}
            {(p.slip_days ?? 0) > 0 && (
              <div className={styles.actions}>
                <button
                  type="button"
                  className={styles.ghost}
                  disabled={locked}
                  onClick={() =>
                    onAct({ type: "recovery", accepted: [String(p.id)] })
                  }
                >
                  Recovery options
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
      <div className={styles.actions}>
        <button
          type="button"
          className={styles.ghost}
          disabled={locked}
          onClick={() => onAct({ type: "project_status" })}
        >
          Refresh
        </button>
      </div>
    </div>
  );
}

function ProjectOrdersCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "project_orders" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  return (
    <div className={styles.card}>
      <ul className={styles.items}>
        {card.orders.map((o) => (
          <li key={o.id} className={styles.item}>
            <div className={styles.projectHead}>
              <span className={styles.where}>
                {o.name} · {o.customer}
              </span>
              <span
                className={styles.health}
                data-health={o.confirmed ? "on_track" : "none"}
              >
                {o.confirmed ? "Confirmed" : "Quotation"}
              </span>
            </div>
            <p className={styles.reason}>
              {o.amount.toLocaleString("en-US", {
                style: "currency",
                currency: o.currency || "USD",
                maximumFractionDigits: 0,
              })}{" "}
              · {shortDay(o.date)} ·{" "}
              {o.work_products
                ? `${o.work_products} product${o.work_products === 1 ? "" : "s"} with work on site`
                : "no products with work on site"}
              {o.start && <> · starts {shortDay(o.start)}</>}
            </p>
            <div className={styles.actions}>
              <button
                type="button"
                className={o.confirmed ? styles.primary : styles.ghost}
                disabled={locked}
                onClick={() =>
                  onAct({ type: "preview_order", accepted: [o.name] })
                }
              >
                {o.confirmed ? "Set up project" : "Preview"}
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function TaskUpdatesCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "task_updates" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  const [ticked, setTicked] = useState<Set<string>>(
    () => new Set(card.items.map((item) => item.id)),
  );
  const toggle = (id: string) =>
    setTicked((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const projects = new Set(card.items.map((item) => item.project)).size;
  return (
    <div className={styles.card} data-open={card.open}>
      <ul className={styles.items}>
        {card.items.map((item) => (
          <li key={item.id} className={styles.item}>
            <label className={styles.itemLabel}>
              <input
                type="checkbox"
                checked={ticked.has(item.id)}
                disabled={!card.open || locked}
                onChange={() => toggle(item.id)}
              />
              <span className={styles.itemBody}>
                <span className={styles.where}>
                  {projects > 1 && <>{item.project} · </>}
                  {item.task} →{" "}
                  <span className={styles.badge}>{item.change}</span>
                </span>
                {item.note && <span>{item.note}</span>}
                {item.photos.length > 0 && (
                  <span className={styles.reason}>
                    {item.photos.length} photo
                    {item.photos.length === 1 ? "" : "s"}:{" "}
                    {item.photos.join(", ")}
                  </span>
                )}
                <span className={styles.reason}>“{item.quote}”</span>
              </span>
            </label>
          </li>
        ))}
      </ul>
      {card.open ? (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primary}
            disabled={locked}
            onClick={() =>
              onAct({ type: "confirm_updates", accepted: [...ticked] })
            }
          >
            {ticked.size
              ? `Write ${ticked.size} update${ticked.size === 1 ? "" : "s"} to Odoo`
              : "Discard"}
          </button>
        </div>
      ) : (
        card.outcome && (
          <p className={styles.reason}>
            {OUTCOME[card.outcome] ?? card.outcome}
          </p>
        )
      )}
    </div>
  );
}

const OUTCOME: Record<string, string> = {
  written: "Written to Odoo.",
  discarded: "Nothing written.",
  replaced: "Replaced by a newer card.",
  created: "Project created.",
  chosen: "Option recorded on the project.",
};

function ProjectPreviewCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "project_preview" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  return (
    <div className={styles.card} data-open={card.open}>
      <p className={styles.where}>
        {card.order} · {card.customer}
      </p>
      <p className={styles.reason}>
        {card.task_count} tasks
        {card.start ? <>, starts {shortDay(card.start)}</> : ", no start date"}
        {card.end && <>, ends {shortDay(card.end)}</>}
        {card.span_days !== null && (
          <>
            {" "}
            · {card.span_days} days on site of {card.target_days} promised
          </>
        )}
      </p>
      <details className={styles.group} open>
        <summary>Work kept ({card.kept.length})</summary>
        <ul className={styles.steps}>
          {card.kept.map((k) => (
            <li key={k.name} className={styles.step}>
              {k.name}{" "}
              <span className={styles.reason}>
                — {k.tasks} task{k.tasks === 1 ? "" : "s"}
              </span>
            </li>
          ))}
        </ul>
      </details>
      {card.removed.length > 0 && (
        <details className={styles.group}>
          <summary>Not sold, left out ({card.removed.length})</summary>
          <p className={styles.lines}>{card.removed.join(", ")}</p>
        </details>
      )}
      {card.state !== "sale" && !card.outcome && (
        <p className={styles.reason}>
          Still a quotation: confirm it in Odoo to set up its project.
        </p>
      )}
      {card.open ? (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primary}
            disabled={locked || card.has_project}
            onClick={() => onAct({ type: "confirm_project" })}
          >
            Create the project
          </button>
        </div>
      ) : (
        card.outcome && (
          <p className={styles.reason}>
            {OUTCOME[card.outcome] ?? card.outcome}
          </p>
        )
      )}
    </div>
  );
}

function RecoveryCard({
  card,
  locked,
  onAct,
}: {
  card: Extract<ConversationCard, { type: "recovery_options" }>;
  locked: boolean;
  onAct: (action: ConversationAction) => void;
}) {
  const [picked, setPicked] = useState<string | null>(card.chosen ?? null);
  return (
    <div className={styles.card} data-open={card.open}>
      <ul className={styles.items}>
        {card.options.map((o) => (
          <li key={o.id} className={styles.item}>
            <label className={styles.itemLabel}>
              <input
                type="radio"
                name={`recovery-${card.project_id}`}
                checked={picked === o.id}
                disabled={!card.open || locked}
                onChange={() => setPicked(o.id)}
              />
              <span className={styles.itemBody}>
                <span className={styles.where}>
                  {o.title}{" "}
                  <span className={styles.badge}>~{o.saves_days} days</span>
                </span>
                <span>{o.how}</span>
                <span className={styles.reason}>
                  Cost: {o.cost} · Risk: {o.risk}
                </span>
              </span>
            </label>
          </li>
        ))}
      </ul>
      {card.open ? (
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primary}
            disabled={locked || !picked}
            onClick={() =>
              picked && onAct({ type: "choose_option", accepted: [picked] })
            }
          >
            Record this plan
          </button>
        </div>
      ) : (
        card.outcome && (
          <p className={styles.reason}>
            {OUTCOME[card.outcome] ?? card.outcome}
          </p>
        )
      )}
    </div>
  );
}
