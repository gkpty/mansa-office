import type { AgentLook } from "@/lib/looks";
import { palette } from "@/lib/looks";

const INK = palette.espresso;

/**
 * One chibi character, drawn in a 150 x 240 box with the feet at y = 232.
 * Render it inside an <svg>. Parts carry data-part attributes so the
 * scene can animate them (blink, wave) from CSS.
 */
export function ChibiFigure({ look }: { look: AgentLook }) {
  const has = (accessory: AgentLook["accessories"][number]) =>
    look.accessories.includes(accessory);

  return (
    <g>
      <ellipse cx="75" cy="231" rx="40" ry="7" fill={INK} opacity="0.16" />
      <g data-part="body">
        <HairBackShape look={look} />

        {/* Legs and shoes */}
        <rect x="57" y="180" width="15" height="44" rx="7.5" fill={look.trousers} />
        <rect x="78" y="180" width="15" height="44" rx="7.5" fill={look.trousers} />
        <ellipse cx="62" cy="225" rx="12" ry="7" fill={look.shoes} />
        <ellipse cx="88" cy="225" rx="12" ry="7" fill={look.shoes} />

        {/* Left arm */}
        <line x1="54" y1="148" x2="41" y2="176" stroke={look.outfit} strokeWidth="13" strokeLinecap="round" />
        <circle cx="40" cy="181" r="7.5" fill={look.skin} />

        {/* Torso */}
        <path
          d="M50 150 Q50 132 68 132 L82 132 Q100 132 100 150 L102 186 Q102 195 93 195 L57 195 Q48 195 48 186 Z"
          fill={look.outfit}
        />
        <Outfit look={look} />

        {/* Right arm: waves on hover */}
        <g data-part="arm">
          <line x1="96" y1="148" x2="109" y2="176" stroke={look.outfit} strokeWidth="13" strokeLinecap="round" />
          <circle cx="110" cy="181" r="7.5" fill={look.skin} />
        </g>

        {/* Head */}
        <circle cx="27" cy="90" r="8" fill={look.skin} />
        <circle cx="123" cy="90" r="8" fill={look.skin} />
        <ellipse cx="75" cy="84" rx="50" ry="46" fill={look.skin} />

        {/* Face */}
        <ellipse cx="44" cy="106" rx="8" ry="5" fill="#E2725B" opacity="0.38" />
        <ellipse cx="106" cy="106" rx="8" ry="5" fill="#E2725B" opacity="0.38" />
        <g data-part="eyes">
          <ellipse cx="57" cy="94" rx="6" ry="8.5" fill={INK} />
          <ellipse cx="93" cy="94" rx="6" ry="8.5" fill={INK} />
          <circle cx="59.2" cy="90.5" r="2.3" fill="#fff" />
          <circle cx="95.2" cy="90.5" r="2.3" fill="#fff" />
        </g>
        {has("beard") && (
          <path
            d="M25.8 92 A50 46 0 0 0 124.2 92 Q118 108 108 112 Q98 114 92 106 Q84 100 75 101 Q66 100 58 106 Q52 114 42 112 Q32 108 25.8 92 Z"
            fill={look.hair}
          />
        )}
        {has("beard") ? (
          <>
            <ellipse cx="75" cy="113" rx="9" ry="5.5" fill={look.skin} />
            <path d="M69 112 Q75 117 81 112" stroke={INK} strokeWidth="2.4" strokeLinecap="round" fill="none" />
          </>
        ) : has("moustache") ? (
          <>
            <path d="M61 108 Q68 101 75 106 Q82 101 89 108 Q82 114 75 110 Q68 114 61 108 Z" fill={look.hair} />
            <path d="M70 116 Q75 120 80 116" stroke={INK} strokeWidth="2.4" strokeLinecap="round" fill="none" />
          </>
        ) : (
          <path d="M67 108 Q75 116 83 108" stroke={INK} strokeWidth="2.6" strokeLinecap="round" fill="none" />
        )}

        <HairFrontShape look={look} />

        {has("glasses") && (
          <g stroke={INK} strokeWidth="2.6" fill="#fff" fillOpacity="0.18">
            <circle cx="57" cy="94" r="12" />
            <circle cx="93" cy="94" r="12" />
            <path d="M69 93 Q75 89 81 93" fill="none" strokeLinecap="round" />
          </g>
        )}
        {has("squareGlasses") && (
          <g stroke={INK} strokeWidth="2.6" fill="#fff" fillOpacity="0.18">
            <rect x="43" y="84" width="27" height="20" rx="6" />
            <rect x="80" y="84" width="27" height="20" rx="6" />
            <path d="M70 93 H80" fill="none" strokeLinecap="round" />
          </g>
        )}
        {has("pencil") && (
          <g transform="rotate(24 118 66)">
            <rect x="115" y="46" width="6" height="30" rx="1.5" fill={palette.banana} />
            <rect x="115" y="46" width="6" height="6" rx="1.5" fill={palette.pearlPink} />
            <path d="M115 76 L121 76 L118 84 Z" fill={palette.ivory} />
            <path d="M117 80.6 L119 80.6 L118 84 Z" fill={INK} />
          </g>
        )}
        {has("cap") && (
          <g>
            <path d="M23 74 C21 22 129 22 127 74 Z" fill={look.accent} />
            <path d="M27 70 Q75 59 123 70 C130 86 20 86 27 70 Z" fill={INK} opacity="0.28" />
            <path d="M27 70 Q75 59 123 70 C129 83 21 83 27 70 Z" fill={look.accent} />
            <path d="M27 70 Q75 59 123 70" stroke={INK} strokeOpacity="0.25" strokeWidth="2" fill="none" />
            <circle cx="75" cy="34" r="4" fill={palette.ivory} opacity="0.7" />
          </g>
        )}
        {has("hardhat") && (
          <g>
            <path d="M21 72 C19 16 131 16 129 72 Z" fill={look.accent} />
            <rect x="69" y="21" width="12" height="48" rx="6" fill="#fff" opacity="0.45" />
            <rect x="11" y="66" width="128" height="11" rx="5.5" fill={palette.banana} />
          </g>
        )}
        {has("headset") && (
          <g>
            <path d="M24 88 A51 50 0 0 1 126 88" stroke={INK} strokeWidth="5" fill="none" strokeLinecap="round" />
            <rect x="15" y="80" width="15" height="24" rx="7" fill={INK} />
            <path d="M22 104 Q28 124 52 121" stroke={INK} strokeWidth="3" fill="none" strokeLinecap="round" />
            <circle cx="55" cy="121" r="4.5" fill={INK} />
          </g>
        )}
        {has("headphones") && (
          <g>
            <path d="M22 88 A53 52 0 0 1 128 88" stroke={INK} strokeWidth="6" fill="none" strokeLinecap="round" />
            <rect x="12" y="78" width="17" height="28" rx="8" fill={look.accent} />
            <rect x="121" y="78" width="17" height="28" rx="8" fill={look.accent} />
          </g>
        )}
      </g>
    </g>
  );
}

function HairBackShape({ look }: { look: AgentLook }) {
  const fill = look.hair;
  switch (look.hairBack) {
    case "long":
      return (
        <path
          d="M21 86 C19 40 46 30 75 30 C104 30 131 40 129 86 L132 150 Q132 163 119 163 L31 163 Q18 163 18 150 Z"
          fill={fill}
        />
      );
    case "bob":
      return (
        <path
          d="M20 86 C18 40 46 30 75 30 C104 30 132 40 130 86 L131 114 Q131 130 115 130 L35 130 Q19 130 19 114 Z"
          fill={fill}
        />
      );
    case "bun":
      return <circle cx="75" cy="26" r="20" fill={fill} />;
    case "ponytail":
      return <path d="M112 52 C152 60 156 118 134 156 C130 130 128 104 110 84 Z" fill={fill} />;
    case "curly":
      return (
        <g fill={fill}>
          <circle cx="28" cy="72" r="20" />
          <circle cx="36" cy="46" r="21" />
          <circle cx="57" cy="29" r="21" />
          <circle cx="82" cy="25" r="22" />
          <circle cx="106" cy="33" r="21" />
          <circle cx="121" cy="52" r="21" />
          <circle cx="124" cy="76" r="19" />
        </g>
      );
    default:
      return null;
  }
}

/** The hair that sits on top of the head: an arc over the skull plus a fringe line. */
function HairFrontShape({ look }: { look: AgentLook }) {
  const fill = look.hair;
  const skull = "M22.5 90 A53 49 0 1 1 127.5 90";
  const fringe: Record<AgentLook["hairFront"], string> = {
    crop: " L120 73 Q75 44 30 73 Z",
    side: " L122 80 C104 54 74 50 52 74 C44 66 33 72 22.5 90 Z",
    fringe: " L121 79 Q75 50 29 79 Z",
    part: " L122 84 Q104 54 75 52 Q46 54 28 84 Z",
    curly: " L120 73 Q75 44 30 73 Z",
  };
  return (
    <g fill={fill}>
      <path d={skull + fringe[look.hairFront]} />
      {look.hairFront === "curly" && (
        <>
          <circle cx="36" cy="66" r="11" />
          <circle cx="52" cy="56" r="12" />
          <circle cx="72" cy="51" r="12" />
          <circle cx="92" cy="53" r="12" />
          <circle cx="110" cy="62" r="11" />
        </>
      )}
    </g>
  );
}

function Outfit({ look }: { look: AgentLook }) {
  const ivory = palette.ivory;
  switch (look.outfitStyle) {
    case "shirt":
      return (
        <g>
          <path d="M62 132 L75 149 L88 132 Z" fill={ivory} />
          <circle cx="75" cy="160" r="2.2" fill={ivory} />
          <circle cx="75" cy="172" r="2.2" fill={ivory} />
          <circle cx="75" cy="184" r="2.2" fill={ivory} />
        </g>
      );
    case "jacket":
      return (
        <g>
          <path d="M65 132 L85 132 L84 195 L66 195 Z" fill={ivory} />
          <path d="M65 132 L72 152 L66 195" stroke={INK} strokeOpacity="0.2" strokeWidth="2" fill="none" />
          <path d="M85 132 L78 152 L84 195" stroke={INK} strokeOpacity="0.2" strokeWidth="2" fill="none" />
          {look.tie && <path d="M75 134 L80 142 L75 172 L70 142 Z" fill={look.accent} />}
        </g>
      );
    case "hoodie":
      return (
        <g>
          <path d="M58 172 L92 172 L96 188 L54 188 Z" fill={INK} opacity="0.18" />
          <line x1="70" y1="134" x2="70" y2="152" stroke={ivory} strokeWidth="2.4" strokeLinecap="round" />
          <line x1="80" y1="134" x2="80" y2="152" stroke={ivory} strokeWidth="2.4" strokeLinecap="round" />
        </g>
      );
    default:
      return <ellipse cx="75" cy="133" rx="10" ry="5" fill={look.skin} />;
  }
}

/** Head-and-shoulders portrait for the agent panel. */
export function ChibiPortrait({ look, className }: { look: AgentLook; className?: string }) {
  return (
    <svg viewBox="0 12 150 150" className={className} aria-hidden="true" focusable="false">
      <ChibiFigure look={look} />
    </svg>
  );
}
