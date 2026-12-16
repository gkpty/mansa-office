import type { CSSProperties } from "react";
import type { Agent } from "@/lib/types";
import type { AgentLook, DeskSpot, ScreenGlyph } from "@/lib/looks";
import { palette } from "@/lib/looks";
import { ChibiFigure } from "./Chibi";
import styles from "./Office.module.css";

const INK = palette.espresso;

interface Props {
  agent: Agent;
  look: AgentLook;
  spot: DeskSpot;
  /** Position in the roster, used to stagger the arrival and the blinking. */
  order: number;
  selected: boolean;
  onSelect: (agentId: string, trigger: HTMLElement) => void;
}

/** One agent at their desk: a button holding the drawing, the name plate and the hover card. */
export function AgentStation({ agent, look, spot, order, selected, onSelect }: Props) {
  const scale = spot.row === "back" ? 0.88 : 1;
  // Keep the hover card inside the scene near its left and right edges.
  const tail = spot.x < 420 ? 0.2 : spot.x > 1180 ? 0.8 : 0.5;
  const aboutId = `about-${agent.id}`;

  return (
    <button
      type="button"
      className={styles.station}
      data-row={spot.row}
      data-agent={agent.id}
      data-selected={selected ? "true" : undefined}
      style={
        {
          "--x": spot.x,
          "--y": spot.y,
          "--s": scale,
          "--tail": tail,
          "--order": order,
        } as CSSProperties
      }
      aria-label={`${agent.name}, ${agent.role}`}
      aria-describedby={aboutId}
      aria-haspopup="dialog"
      aria-expanded={selected}
      onClick={(event) => onSelect(agent.id, event.currentTarget)}
    >
      <svg viewBox="0 0 280 250" className={styles.stationArt} aria-hidden="true" focusable="false">
        <ellipse className={styles.spotlight} cx="85" cy="231" rx="62" ry="13" fill={palette.sunshine} />
        <Desk look={look} />
        <g transform="translate(10 0)">
          <ChibiFigure look={look} />
        </g>
      </svg>

      <span className={styles.plate}>
        <span className={styles.plateName}>{agent.name}</span>
        <span className={styles.plateRole}>{agent.role}</span>
      </span>

      <span className={styles.bubble} role="tooltip" id={aboutId}>
        <span className={styles.bubbleName}>{agent.name}</span>
        <span className={styles.bubbleRole}>{agent.role}</span>
        <span className={styles.bubbleIntro}>{agent.intro}</span>
        <span className={styles.bubbleList}>
          {agent.functions.map((line) => (
            <span key={line} className={styles.bubbleItem}>
              {line}
            </span>
          ))}
        </span>
        <span className={styles.bubbleHint}>Click to give {agent.name} a task</span>
      </span>
    </button>
  );
}

function Desk({ look }: { look: AgentLook }) {
  const { oak, walnut, ivory } = palette;
  return (
    <g>
      {/* Legs, back panel and drawers */}
      <rect x="138" y="160" width="9" height="70" rx="3" fill={walnut} />
      <rect x="250" y="160" width="9" height="70" rx="3" fill={walnut} />
      <rect x="147" y="162" width="103" height="30" fill={oak} opacity="0.5" />
      <rect x="204" y="162" width="46" height="48" rx="3" fill={walnut} />
      <rect x="220" y="174" width="14" height="3" rx="1.5" fill={ivory} opacity="0.8" />
      <rect x="220" y="193" width="14" height="3" rx="1.5" fill={ivory} opacity="0.8" />

      {/* Top */}
      <rect x="128" y="150" width="140" height="12" rx="4" fill={oak} />
      <rect x="128" y="158" width="140" height="4" rx="2" fill={walnut} opacity="0.35" />

      {/* Monitor */}
      <rect x="191" y="136" width="9" height="15" fill={INK} />
      <rect x="178" y="146" width="35" height="5" rx="2.5" fill={INK} />
      <rect x="156" y="86" width="80" height="54" rx="8" fill={INK} />
      <rect x="161" y="91" width="70" height="44" rx="4" fill={ivory} />
      <g transform="translate(163 93)">
        <Glyph kind={look.screen} accent={look.outfit} />
      </g>

      <DeskItemArt look={look} />
    </g>
  );
}

function DeskItemArt({ look }: { look: AgentLook }) {
  switch (look.deskItem) {
    case "plant":
      return (
        <g>
          <ellipse cx="252" cy="128" rx="5" ry="11" fill={palette.forest} transform="rotate(-24 252 128)" />
          <ellipse cx="260" cy="130" rx="5" ry="10" fill={palette.forest} transform="rotate(26 260 130)" />
          <ellipse cx="256" cy="124" rx="4.5" ry="12" fill={palette.viridine} />
          <path d="M247 137 L265 137 L262 150 L250 150 Z" fill={palette.pearlPink} />
        </g>
      );
    case "books":
      return (
        <g>
          <rect x="244" y="143" width="22" height="7" rx="1.5" fill={palette.deepTeal} />
          <rect x="246" y="136" width="18" height="7" rx="1.5" fill={palette.banana} />
          <rect x="245" y="129" width="20" height="7" rx="1.5" fill={palette.pearlPink} />
        </g>
      );
    default:
      return (
        <g>
          <path d="M260 140 Q268 140 268 145 Q268 149 261 148" stroke={palette.ivory} strokeWidth="3" fill="none" />
          <rect x="247" y="136" width="14" height="14" rx="3" fill={palette.ivory} />
          <rect x="247" y="140" width="14" height="3" fill={palette.pearlPink} />
        </g>
      );
  }
}

/** The little picture on each monitor, drawn in a 66 x 40 box. */
function Glyph({ kind, accent }: { kind: ScreenGlyph; accent: string }) {
  const line = { stroke: INK, strokeWidth: 3, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, fill: "none" };
  switch (kind) {
    case "ledger":
      return (
        <g>
          <rect x="8" y="6" width="8" height="8" rx="2" fill={accent} />
          <rect x="8" y="17" width="8" height="8" rx="2" fill={accent} />
          <rect x="8" y="28" width="8" height="8" rx="2" fill={INK} opacity="0.25" />
          <path d="M22 10 H56 M22 21 H50 M22 32 H42" {...line} />
        </g>
      );
    case "chart":
      return (
        <g>
          <path d="M8 34 H58" {...line} opacity="0.3" />
          <path d="M9 28 L22 20 L34 25 L56 7" {...line} stroke={accent} strokeWidth={4} />
          <circle cx="56" cy="7" r="4" fill={INK} />
        </g>
      );
    case "box":
      return (
        <g>
          <path d="M33 5 L54 14 V30 L33 38 L12 30 V14 Z" fill={accent} opacity="0.85" />
          <path d="M12 14 L33 22 L54 14 M33 22 V38" {...line} strokeWidth={2.4} />
        </g>
      );
    case "route":
      return (
        <g>
          <path d="M10 31 C24 31 20 11 33 11 S44 29 56 10" {...line} strokeDasharray="1 6" />
          <circle cx="10" cy="31" r="5" fill={INK} />
          <circle cx="56" cy="10" r="6" fill={accent} stroke={INK} strokeWidth="2" />
        </g>
      );
    case "gantt":
      return (
        <g>
          <rect x="7" y="6" width="26" height="7" rx="3.5" fill={accent} />
          <rect x="20" y="17" width="32" height="7" rx="3.5" fill={INK} opacity="0.75" />
          <rect x="36" y="28" width="23" height="7" rx="3.5" fill={palette.banana} />
        </g>
      );
    case "chat":
      return (
        <g>
          <path d="M9 7 H45 Q51 7 51 13 V21 Q51 27 45 27 H24 L15 35 V27 Q9 27 9 21 Z" fill={accent} />
          <circle cx="21" cy="17" r="2.6" fill={palette.ivory} />
          <circle cx="30" cy="17" r="2.6" fill={palette.ivory} />
          <circle cx="39" cy="17" r="2.6" fill={palette.ivory} />
        </g>
      );
    case "megaphone":
      return (
        <g>
          <path d="M12 16 L34 7 V33 L12 24 Z" fill={accent} />
          <rect x="7" y="15" width="7" height="10" rx="2" fill={INK} />
          <path d="M42 13 Q47 20 42 27 M49 8 Q57 20 49 32" {...line} strokeWidth={2.6} />
        </g>
      );
    case "browser":
      return (
        <g>
          <rect x="7" y="5" width="52" height="30" rx="5" fill={accent} opacity="0.25" />
          <rect x="7" y="5" width="52" height="30" rx="5" {...line} strokeWidth={2.4} />
          <path d="M7 14 H59" {...line} strokeWidth={2.4} />
          <circle cx="13.5" cy="9.6" r="1.8" fill={INK} />
          <circle cx="19.5" cy="9.6" r="1.8" fill={INK} />
          <path d="M15 22 H36 M15 28 H28" {...line} stroke={accent} />
        </g>
      );
    default:
      return (
        <g>
          <path d="M9 9 H40 M9 19 H48 M9 29 H30" {...line} />
          <path d="M45 33 L57 12" {...line} stroke={accent} strokeWidth={5} />
        </g>
      );
  }
}
