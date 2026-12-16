import { palette } from "@/lib/looks";
import styles from "./Office.module.css";

const p = palette;

/** Steel window frames, picture frames and spotlights. */
const IRON = "#24201E";

/** Greens for the plants, darkest first. */
const LEAF = ["#24422E", "#2F5D3A", "#3F7A45", "#5C8F4E"] as const;

/** Sun-warmed concrete and plaster. */
const PLASTER_SHADE = "#DED5C6";
const CONCRETE_LINE = "#8F877C";

/**
 * The room, drawn like the Mansa showroom: white plaster walls under an
 * exposed concrete ceiling, an arch through to the next room, a steel window
 * at golden hour, art, furniture and a lot of tropical plants.
 * Drawn on a 1600 x 900 canvas. Agents are placed on top by Office.tsx
 * using the same coordinates. The wall stops at y = 522 and the floor
 * starts at y = 540.
 */
export function OfficeBackdrop() {
  return (
    <svg
      className={styles.backdrop}
      viewBox="0 0 1600 900"
      preserveAspectRatio="none"
      aria-hidden="true"
      focusable="false"
    >
      <Defs />

      {/* The wall and the concrete floor are painted by .stage in Office.module.css,
          so they carry on past the edges of this drawing on wide screens. */}

      <Floor />
      <Ceiling />

      {/* Golden light from the window, warming the plaster around it */}
      <ellipse cx="1300" cy="290" rx="520" ry="330" fill="url(#office-sunwash)" />

      <TuftedRug />
      <PrintRow />
      <BeachPhoto />
      <Spotlights />

      <ArchToShowroom />
      <GoldenWindow />

      <HangingPothos x={800} potY={150} vines={[150, 110, 175]} />
      <HangingPothos x={1115} potY={118} vines={[165, 120, 190]} />

      <Sideboard />

      {/* Plants along the wall, in the gaps between the desks */}
      <Areca x={46} y={496} />
      <FiddleLeaf x={386} y={506} />
      <Monstera
        x={1300}
        y={494}
        pot="black"
        leaves={[
          { a: -48, h: 46, s: 0.62 },
          { a: -18, h: 70, s: 0.72 },
          { a: 12, h: 62, s: 0.68 },
          { a: 44, h: 42, s: 0.6 },
        ]}
      />
      <BirdOfParadise x={1530} y={474} />

      <SunPatch />

      {/* Front corners */}
      <Monstera
        x={100}
        y={818}
        pot="white"
        leaves={[
          { a: -62, h: 64, s: 0.95 },
          { a: -34, h: 104, s: 1.15 },
          { a: -8, h: 150, s: 1.25 },
          { a: 18, h: 118, s: 1.15 },
          { a: 44, h: 80, s: 1.0 },
          { a: 66, h: 46, s: 0.85 },
        ]}
      />
      <SwivelChair />

      {/* A last touch of warmth over the whole room, strongest by the window */}
      <rect x="0" y="0" width="1600" height="900" fill="url(#office-warmth)" />
    </svg>
  );
}

function Defs() {
  return (
    <defs>
      <linearGradient id="office-sky" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#F9DDA0" />
        <stop offset="0.55" stopColor="#F6B067" />
        <stop offset="1" stopColor="#EC8458" />
      </linearGradient>
      <radialGradient id="office-sun">
        <stop offset="0" stopColor="#FFF6D6" />
        <stop offset="0.25" stopColor="#FFE3A0" stopOpacity="0.9" />
        <stop offset="1" stopColor="#FFC27A" stopOpacity="0" />
      </radialGradient>
      <radialGradient id="office-sunwash">
        <stop offset="0" stopColor="#FFBE70" stopOpacity="0.42" />
        <stop offset="1" stopColor="#FFBE70" stopOpacity="0" />
      </radialGradient>
      <radialGradient id="office-spot">
        <stop offset="0" stopColor="#FFF7E6" stopOpacity="0.9" />
        <stop offset="1" stopColor="#FFF7E6" stopOpacity="0" />
      </radialGradient>
      <radialGradient id="office-lamp">
        <stop offset="0" stopColor="#FFE4A8" stopOpacity="0.85" />
        <stop offset="1" stopColor="#FFE4A8" stopOpacity="0" />
      </radialGradient>
      <linearGradient id="office-beyond" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#EFD9B6" />
        <stop offset="1" stopColor="#E2C397" />
      </linearGradient>
      <linearGradient id="office-ray" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#FFC97F" stopOpacity="0.2" />
        <stop offset="1" stopColor="#FFC97F" stopOpacity="0" />
      </linearGradient>
      <linearGradient id="office-warmth" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stopColor="#FF9F43" stopOpacity="0" />
        <stop offset="1" stopColor="#FF9F43" stopOpacity="0.1" />
      </linearGradient>
      <linearGradient id="office-ceiling-shadow" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor={p.espresso} stopOpacity="0.12" />
        <stop offset="1" stopColor={p.espresso} stopOpacity="0" />
      </linearGradient>
      <filter id="office-soft" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur stdDeviation="16" />
      </filter>

      <clipPath id="office-window-glass">
        <rect x="1150" y="64" width="300" height="406" />
      </clipPath>
      <clipPath id="office-arch-inside">
        <path d={archPath(874, 192, 540)} />
      </clipPath>

      {/* A monstera leaf, 100 units long, stem at the origin, pointing up.
          The splits are cut with a mask so whatever is behind shows through. */}
      <mask id="office-monstera-cuts" maskUnits="userSpaceOnUse" x="-80" y="-120" width="160" height="140">
        <rect x="-80" y="-120" width="160" height="140" fill="#fff" />
        <path
          d="M-6 -16 L-66 -22 M-6 -34 L-68 -46 M-6 -54 L-62 -72 M-5 -72 L-40 -98 M6 -16 L66 -22 M6 -34 L68 -46 M6 -54 L62 -72 M5 -72 L40 -98"
          stroke="#000"
          strokeWidth="5"
          strokeLinecap="round"
        />
        <circle cx="-22" cy="-44" r="3" fill="#000" />
        <circle cx="24" cy="-62" r="3" fill="#000" />
      </mask>
      <g id="office-monstera">
        <path
          d="M0 0 C-48 -4 -62 -50 -42 -82 C-30 -100 -8 -104 0 -92 C8 -104 30 -100 42 -82 C62 -50 48 -4 0 0 Z"
          mask="url(#office-monstera-cuts)"
        />
        <path d="M0 -2 Q3 -48 0 -90" stroke="#000" strokeOpacity="0.2" strokeWidth="2.5" fill="none" />
      </g>

      {/* A fiddle-leaf fig leaf, 44 units long */}
      <g id="office-fiddle">
        <path d="M0 0 C-14 -4 -18 -18 -12 -26 C-17 -34 -10 -45 0 -44 C10 -45 17 -34 12 -26 C18 -18 14 -4 0 0 Z" />
        <path d="M0 -1 V-40" stroke="#000" strokeOpacity="0.18" strokeWidth="1.6" fill="none" />
      </g>
    </defs>
  );
}

function archPath(x: number, width: number, bottom: number) {
  const r = width / 2;
  const spring = 262;
  return `M${x} ${bottom} V${spring} A${r} ${r} 0 0 1 ${x + width} ${spring} V${bottom} Z`;
}

/* ---------- Room shell ---------- */

function Ceiling() {
  return (
    <g>
      <rect x="0" y="44" width="1600" height="70" fill="url(#office-ceiling-shadow)" />
      <rect x="0" y="0" width="1600" height="44" fill="#D3CCC1" />
      {Array.from({ length: 15 }, (_, i) => (
        <rect key={i} x={i * 110 + 20} y="0" width="34" height="40" fill="#E0DAD0" />
      ))}
      <rect x="0" y="12" width="1600" height="6" rx="3" fill="#ECE8E1" />
      {/* Air duct */}
      <rect x="250" y="6" width="300" height="32" rx="2" fill="#EEEAE3" />
      <rect x="370" y="12" width="90" height="20" fill="#D6D0C7" />
      {[376, 386, 396, 406, 416, 426, 436, 446].map((x) => (
        <rect key={x} x={x} y="13" width="4" height="18" fill="#B9B2A7" />
      ))}
      <rect x="0" y="40" width="1600" height="4" fill="#B5AD9F" />
    </g>
  );
}

function Floor() {
  return (
    <g>
      {/* Mottled polished concrete */}
      <g filter="url(#office-soft)">
        <ellipse cx="260" cy="640" rx="210" ry="46" fill="#A79F94" opacity="0.35" />
        <ellipse cx="760" cy="600" rx="260" ry="34" fill="#D2CCC3" opacity="0.5" />
        <ellipse cx="560" cy="760" rx="240" ry="56" fill="#A79F94" opacity="0.3" />
        <ellipse cx="1150" cy="700" rx="200" ry="40" fill="#D2CCC3" opacity="0.45" />
        <ellipse cx="1420" cy="830" rx="230" ry="52" fill="#A79F94" opacity="0.3" />
        <ellipse cx="200" cy="860" rx="180" ry="40" fill="#D2CCC3" opacity="0.4" />
        <ellipse cx="900" cy="870" rx="260" ry="36" fill="#A79F94" opacity="0.25" />
      </g>
      {/* Saw-cut joints */}
      <path
        d="M470 540 L300 900 M1020 540 L1090 900 M0 690 H1600"
        stroke={CONCRETE_LINE}
        strokeWidth="2"
        opacity="0.45"
        fill="none"
      />
      {/* The window's glow reflected in the polished floor */}
      <rect x="1150" y="542" width="300" height="70" fill="#FFD9A0" opacity="0.16" filter="url(#office-soft)" />
    </g>
  );
}

/** The sunlit window panes, thrown across the floor. */
function SunPatch() {
  const tl = [1110, 580];
  const tr = [1400, 580];
  const br = [1220, 790];
  const bl = [800, 790];
  const lerp = (a: number[], b: number[], t: number) => `${a[0] + (b[0] - a[0]) * t} ${a[1] + (b[1] - a[1]) * t}`;
  const mullions = [1 / 3, 2 / 3]
    .map((t) => `M${lerp(tl, tr, t)} L${lerp(bl, br, t)}`)
    .concat([0.34, 0.68].map((t) => `M${lerp(tl, bl, t)} L${lerp(tr, br, t)}`))
    .join(" ");
  return (
    <g>
      <polygon points="1150,470 1450,470 1400,580 1110,580" fill="url(#office-ray)" />
      <polygon
        points={`${tl.join(",")} ${tr.join(",")} ${br.join(",")} ${bl.join(",")}`}
        fill="#FFC779"
        opacity="0.34"
      />
      <path d={mullions} stroke="#BEB7AD" strokeWidth="8" opacity="0.8" fill="none" />
    </g>
  );
}

/* ---------- Art ---------- */

/** A cream tufted wall rug with wavy black stripes. */
function TuftedRug() {
  const stripes: [number, number, number, number][] = [
    [272, 108, 238, 11],
    [290, 104, 214, 7],
    [306, 112, 246, 10],
    [326, 106, 196, 6],
    [342, 116, 250, 12],
    [362, 108, 230, 7],
    [380, 118, 206, 9],
    [398, 104, 248, 11],
    [418, 112, 186, 7],
    [434, 120, 240, 10],
  ];
  return (
    <g>
      <path
        d="M98 260 Q140 254 182 259 Q232 256 270 262 Q266 306 269 356 Q266 406 270 456 Q224 460 182 455 Q132 460 96 454 Q100 406 96 356 Q99 306 98 260 Z"
        fill={p.espresso}
        opacity="0.12"
      />
      <path
        d="M92 252 Q134 246 176 251 Q226 248 264 254 Q260 298 263 348 Q260 398 264 448 Q218 452 176 447 Q126 452 90 446 Q94 398 90 348 Q93 298 92 252 Z"
        fill="#EFE5D2"
      />
      <g stroke="#1E1917" strokeLinecap="round" fill="none">
        {stripes.map(([y, x1, x2, w]) => (
          <path
            key={y}
            d={`M${x1} ${y} C${x1 + 30} ${y - 5} ${x2 - 50} ${y + 6} ${x2} ${y - 1}`}
            strokeWidth={w}
          />
        ))}
      </g>
    </g>
  );
}

/** Small framed paintings in a row, like the gallery wall at the showroom. */
function PrintRow() {
  const prints = [
    { ground: "#C98B67", figure: "#7FA6A6" },
    { ground: "#D9A889", figure: "#B5553A" },
    { ground: "#E8B49A", figure: "#E58B3A" },
    { ground: "#B98A6E", figure: "#EFE5D2" },
  ];
  return (
    <g>
      {prints.map(({ ground, figure }, i) => {
        const x = 296 + i * 60;
        const y = 262;
        return (
          <g key={x}>
            <rect x={x + 3} y={y + 4} width="48" height="64" fill={p.espresso} opacity="0.14" />
            <rect x={x} y={y} width="48" height="64" fill={IRON} />
            <rect x={x + 4} y={y + 4} width="40" height="56" fill="#F7F2E8" />
            <rect x={x + 11} y={y + 12} width="26" height="38" fill={ground} />
            {i % 2 === 0 ? (
              <g fill={figure}>
                <circle cx={x + 24} cy={y + 22} r="4.5" />
                <path d={`M${x + 17} ${y + 46} Q${x + 18} ${y + 28} ${x + 24} ${y + 28} Q${x + 30} ${y + 28} ${x + 31} ${y + 46} Z`} />
              </g>
            ) : (
              <g fill={figure}>
                <path
                  d={`M${x + 24} ${y + 17} L${x + 27} ${y + 26} L${x + 33} ${y + 24} L${x + 29} ${y + 31} L${x + 34} ${y + 37} L${x + 27} ${y + 36} L${x + 24} ${y + 44} L${x + 21} ${y + 36} L${x + 14} ${y + 37} L${x + 19} ${y + 31} L${x + 15} ${y + 24} L${x + 21} ${y + 26} Z`}
                />
              </g>
            )}
          </g>
        );
      })}
    </g>
  );
}

/** A framed photograph of a rock on a Pacific beach. */
function BeachPhoto() {
  return (
    <g>
      <rect x="601" y="110" width="148" height="190" fill={p.espresso} opacity="0.14" />
      <rect x="596" y="104" width="148" height="190" fill={IRON} />
      <rect x="602" y="110" width="136" height="178" fill="#F7F2E8" />
      <svg x="614" y="122" width="112" height="154" viewBox="0 0 112 154">
        <rect width="112" height="154" fill="#D7E3DD" />
        <rect y="70" width="112" height="14" fill="#8DB3AC" />
        <rect y="84" width="112" height="70" fill="#D8C09B" />
        <path d="M0 112 Q40 104 112 116 V154 H0 Z" fill="#C9AE86" />
        {/* Cliff and tree on the right */}
        <path d="M80 84 Q84 50 112 40 V100 Q96 96 80 84 Z" fill="#6B5240" />
        <path d="M82 50 Q90 22 112 20 V48 Q96 40 82 50 Z" fill="#5C7A43" />
        <path d="M70 30 Q82 14 98 20 Q90 34 70 30 Z" fill="#6E8F4A" />
        {/* The rock, with a tuft of green on top */}
        <path d="M30 120 Q26 104 36 96 Q28 84 34 68 Q44 54 58 60 Q66 70 58 84 Q70 96 66 120 Z" fill="#7A5A44" />
        <path d="M30 66 Q38 52 48 56 Q58 50 64 62 Q50 70 30 66 Z" fill="#6E8F4A" />
        <path d="M14 132 L70 126" stroke="#8C6A4C" strokeWidth="3" strokeLinecap="round" />
      </svg>
    </g>
  );
}

/** Track spotlights on the ceiling, each lighting a piece of art. */
function Spotlights() {
  const targets = [
    { x: 178, y: 350, rx: 140, ry: 130 },
    { x: 412, y: 296, rx: 130, ry: 80 },
    { x: 670, y: 200, rx: 120, ry: 130 },
  ];
  return (
    <g>
      {targets.map((t) => (
        <ellipse key={t.x} cx={t.x} cy={t.y} rx={t.rx} ry={t.ry} fill="url(#office-spot)" opacity="0.55" />
      ))}
      <rect x="70" y="44" width="760" height="5" rx="2.5" fill={IRON} />
      {targets.map((t) => (
        <g key={t.x} transform={`rotate(${t.x < 400 ? -18 : 14} ${t.x} 49)`}>
          <rect x={t.x - 3} y="48" width="6" height="8" fill={IRON} />
          <rect x={t.x - 8} y="55" width="16" height="22" rx="3" fill={IRON} />
          <rect x={t.x - 6} y="75" width="12" height="3" rx="1.5" fill="#FFF1C8" />
        </g>
      ))}
    </g>
  );
}

/* ---------- Openings ---------- */

/** An arch through the wall, into the warmly lit showroom next door. */
function ArchToShowroom() {
  return (
    <g>
      {/* The thickness of the wall */}
      <path d={archPath(860, 220, 540)} fill={PLASTER_SHADE} />

      <g clipPath="url(#office-arch-inside)">
        <rect x="860" y="150" width="220" height="400" fill="url(#office-beyond)" />
        {/* Its floor */}
        <rect x="860" y="470" width="220" height="80" fill="#C8B497" />
        <path d="M860 470 H1080" stroke="#A8957A" strokeWidth="3" />

        {/* A second arch, further back */}
        <path d="M940 470 V330 A50 50 0 0 1 1040 330 V470 Z" fill="#D7B382" />
        <path d="M948 470 V332 A42 42 0 0 1 1032 332 V470 Z" fill="#E7C996" />
        <ellipse cx="990" cy="380" rx="60" ry="60" fill="url(#office-lamp)" />

        {/* Art and a floor lamp */}
        <rect x="886" y="300" width="34" height="46" fill={IRON} />
        <rect x="890" y="304" width="26" height="38" fill="#3B3430" />
        <path d="M898 336 Q896 320 903 314 Q910 320 908 336 Z" fill="#CDBFA8" />
        <rect x="1056" y="330" width="3" height="110" fill={IRON} />
        <path d="M1044 330 H1071 L1066 312 H1049 Z" fill="#F6E7C8" />
        <ellipse cx="1057" cy="336" rx="42" ry="36" fill="url(#office-lamp)" />

        {/* Cognac leather sofa */}
        <rect x="884" y="412" width="118" height="34" rx="10" fill="#8E4A28" />
        <rect x="880" y="436" width="126" height="28" rx="9" fill="#A65A31" />
        <path d="M884 450 H1002 M924 438 V462 M964 438 V462" stroke="#7A3E21" strokeWidth="1.6" opacity="0.7" />
        <rect x="886" y="462" width="6" height="8" fill={IRON} />
        <rect x="994" y="462" width="6" height="8" fill={IRON} />

        {/* Cream coffee table and a pouf */}
        <rect x="930" y="474" width="70" height="26" rx="8" fill="#EEE2C4" />
        <rect x="944" y="470" width="26" height="5" rx="1.5" fill="#7FA6A6" />
        <rect x="1010" y="470" width="30" height="34" rx="10" fill="#B5553A" />

        {/* A palm in the corner */}
        <g transform="translate(1046 470)">
          {[-44, -20, 4, 26].map((a, i) => (
            <Frond key={a} angle={a} len={84 - i * 6} color={LEAF[(i + 1) % 4]} width={3} />
          ))}
          <path d="M-14 -4 H14 L10 18 H-10 Z" fill="#EDE6DA" />
        </g>
      </g>
    </g>
  );
}

/** A tall steel window looking out at palms in the golden hour. */
function GoldenWindow() {
  return (
    <g>
      <g clipPath="url(#office-window-glass)">
        <rect x="1150" y="64" width="300" height="406" fill="url(#office-sky)" />
        <circle cx="1338" cy="384" r="130" fill="url(#office-sun)" />
        <circle cx="1338" cy="384" r="28" fill="#FFF3CF" />
        {/* Hills */}
        <path d="M1150 416 Q1210 380 1272 400 Q1330 372 1400 394 Q1430 384 1450 390 V470 H1150 Z" fill="#C67A5C" opacity="0.6" />
        <path d="M1150 440 Q1240 420 1320 436 Q1400 424 1450 432 V470 H1150 Z" fill="#9E6248" opacity="0.65" />
        {/* Palms against the sky */}
        <PalmSilhouette x={1204} y={470} height={230} lean={24} />
        <PalmSilhouette x={1418} y={470} height={170} lean={-18} />
        <PalmSilhouette x={1300} y={470} height={110} lean={10} />
        {/* Leaves just outside the glass */}
        <g transform="translate(1160 470)" opacity="0.9">
          {[10, 32, 54].map((a) => (
            <Paddle key={a} angle={a} stem={30} len={80} color="#5E5534" />
          ))}
        </g>
        {/* Sun on the glass */}
        <path d="M1180 64 L1230 64 L1150 200 L1150 120 Z" fill="#fff" opacity="0.14" />
        <path d="M1290 64 L1310 64 L1190 270 L1180 252 Z" fill="#fff" opacity="0.1" />
      </g>

      {/* Steel frame */}
      <g stroke={IRON} fill="none">
        <rect x="1150" y="64" width="300" height="406" strokeWidth="9" />
        <path d="M1250 64 V470 M1350 64 V470 M1150 200 H1450 M1150 338 H1450" strokeWidth="5" />
      </g>
      <rect x="1140" y="468" width="320" height="10" rx="3" fill="#E8E1D4" />
      <rect x="1140" y="476" width="320" height="4" fill={p.espresso} opacity="0.12" />

      {/* Sheer linen curtains, lit from behind */}
      <g>
        <path d="M1122 58 Q1134 260 1118 540 H1158 Q1170 300 1160 58 Z" fill="#FBF3E4" opacity="0.88" />
        <path d="M1132 70 Q1140 300 1130 536 M1146 70 Q1154 300 1146 536" stroke="#E8D9BF" strokeWidth="2" fill="none" />
        <path d="M1442 58 Q1432 300 1444 540 H1482 Q1474 260 1478 58 Z" fill="#FBF3E4" opacity="0.88" />
        <path d="M1456 70 Q1450 300 1458 536 M1468 70 Q1462 300 1470 536" stroke="#E8D9BF" strokeWidth="2" fill="none" />
        <rect x="1112" y="52" width="376" height="6" rx="3" fill={IRON} />
      </g>
    </g>
  );
}

function PalmSilhouette({ x, y, height, lean }: { x: number; y: number; height: number; lean: number }) {
  const topX = x + lean;
  const topY = y - height;
  const color = "#5A4632";
  return (
    <g opacity="0.82">
      <path d={`M${x} ${y} Q${x + lean * 0.2} ${y - height * 0.5} ${topX} ${topY}`} stroke={color} strokeWidth="6" fill="none" strokeLinecap="round" />
      <g transform={`translate(${topX} ${topY})`}>
        {[-120, -80, -40, 0, 40, 80, 120].map((a) => (
          <Frond key={a} angle={a} len={height * 0.34} color={color} width={2.4} />
        ))}
      </g>
    </g>
  );
}

/* ---------- Furniture ---------- */

/** A low walnut sideboard with an alabaster lamp and a vase. */
function Sideboard() {
  return (
    <g>
      <ellipse cx="686" cy="544" rx="92" ry="6" fill={p.espresso} opacity="0.16" />
      <rect x="610" y="470" width="152" height="64" rx="4" fill={p.walnut} />
      <path d="M660 474 V530 M712 474 V530" stroke="#5E3E2A" strokeWidth="2" />
      <rect x="610" y="470" width="152" height="5" rx="2" fill="#93664A" />
      <rect x="618" y="534" width="5" height="10" fill={IRON} />
      <rect x="749" y="534" width="5" height="10" fill={IRON} />

      {/* Alabaster cube lamp */}
      <ellipse cx="636" cy="452" rx="46" ry="40" fill="url(#office-lamp)" />
      <rect x="622" y="440" width="30" height="30" rx="4" fill="#F8EBD2" />
      <rect x="626" y="444" width="22" height="10" rx="3" fill="#fff" opacity="0.55" />

      {/* Stack of books and a stoneware vase with dry branches */}
      <rect x="668" y="460" width="40" height="5" fill={p.deepTeal} />
      <rect x="671" y="465" width="36" height="5" fill="#EEE2C4" />
      <path d="M732 470 Q722 454 730 444 V436 H744 V444 Q752 454 742 470 Z" fill="#D9CDB8" />
      <path d="M737 437 Q734 404 722 388 M737 437 Q742 400 756 384 M738 420 Q748 410 752 398" stroke="#7A5A44" strokeWidth="1.8" fill="none" strokeLinecap="round" />
    </g>
  );
}

/** A mustard velvet swivel chair, front right. */
function SwivelChair() {
  return (
    <g>
      <ellipse cx="1530" cy="874" rx="78" ry="9" fill={p.espresso} opacity="0.18" />
      {/* Curved back, wrapping round the seat */}
      <path d="M1460 806 Q1454 728 1504 712 Q1566 698 1596 744 Q1602 776 1600 806 Z" fill="#A9661C" />
      <path d="M1474 800 Q1474 744 1510 732 Q1560 722 1584 756 Q1588 780 1586 800 Z" fill="#975914" opacity="0.6" />
      {/* Round seat on a swivel drum */}
      <rect x="1462" y="790" width="136" height="82" rx="38" fill="#C0842E" />
      <ellipse cx="1530" cy="796" rx="64" ry="16" fill="#D7A048" />
      <path d="M1478 828 Q1530 846 1582 828" stroke="#A9661C" strokeWidth="2" fill="none" opacity="0.6" />
      <path d="M1472 812 Q1470 840 1486 858" stroke="#E2B060" strokeWidth="3" fill="none" opacity="0.5" strokeLinecap="round" />
    </g>
  );
}

/* ---------- Plants ---------- */

/** One palm frond: a midrib with leaflets drooping to both sides. */
function Frond({ angle, len, color, width = 3.6 }: { angle: number; len: number; color: string; width?: number }) {
  const bend = len * 0.16;
  const leaflets: string[] = [];
  const count = 12;
  for (let i = 2; i <= count; i++) {
    const t = i / count;
    const x = 2 * t * (1 - t) * bend;
    const y = -len * t;
    const l = len * 0.3 * (1 - t * 0.75);
    leaflets.push(`M${x} ${y} l${-l * 0.86} ${l * 0.4} M${x} ${y} l${l * 0.86} ${l * 0.4}`);
  }
  return (
    <g transform={`rotate(${angle})`} stroke={color} strokeLinecap="round" fill="none">
      <path d={`M0 0 Q${bend} ${-len / 2} 0 ${-len}`} strokeWidth={width * 0.8} />
      <path d={leaflets.join(" ")} strokeWidth={width} />
    </g>
  );
}

/** A long paddle leaf on a stem, as on a bird of paradise or banana. */
function Paddle({ angle, stem, len, color }: { angle: number; stem: number; len: number; color: string }) {
  const w = len * 0.16;
  return (
    <g transform={`rotate(${angle})`}>
      <path d={`M0 0 V${-stem}`} stroke={color} strokeWidth="3.5" strokeLinecap="round" />
      <path
        d={`M0 ${-stem} C${-w} ${-stem - len * 0.2} ${-w * 1.1} ${-stem - len * 0.7} 0 ${-stem - len} C${w * 1.1} ${-stem - len * 0.7} ${w} ${-stem - len * 0.2} 0 ${-stem} Z`}
        fill={color}
      />
      <path d={`M0 ${-stem} V${-stem - len * 0.94}`} stroke="#000" strokeOpacity="0.18" strokeWidth="1.6" />
      {/* Splits along the edge */}
      <path
        d={`M${-w * 0.9} ${-stem - len * 0.42} l${w * 0.5} ${-len * 0.04} M${w * 0.95} ${-stem - len * 0.56} l${-w * 0.5} ${-len * 0.04}`}
        stroke="#000"
        strokeOpacity="0.15"
        strokeWidth="1.4"
      />
    </g>
  );
}

function Pot({ x, y, width, height, kind }: { x: number; y: number; width: number; height: number; kind: "white" | "black" | "stone" }) {
  const fill = kind === "white" ? "#F1ECE3" : kind === "black" ? "#2E2A27" : "#CFC8BC";
  const half = width / 2;
  return (
    <g>
      <ellipse cx={x} cy={y + height} rx={half + 8} ry="6" fill={p.espresso} opacity="0.16" />
      <path
        d={`M${x - half} ${y} H${x + half} Q${x + half + 2} ${y + height * 0.8} ${x + half * 0.7} ${y + height} H${x - half * 0.7} Q${x - half - 2} ${y + height * 0.8} ${x - half} ${y} Z`}
        fill={fill}
      />
      <path
        d={`M${x - half * 0.55} ${y + 6} Q${x - half * 0.7} ${y + height * 0.6} ${x - half * 0.4} ${y + height - 6}`}
        stroke="#fff"
        strokeOpacity={kind === "black" ? 0.12 : 0.4}
        strokeWidth="4"
        fill="none"
        strokeLinecap="round"
      />
      <ellipse cx={x} cy={y} rx={half} ry="4" fill="#3E2C25" opacity="0.5" />
    </g>
  );
}

interface LeafSpec {
  /** Angle from upright, in degrees. */
  a: number;
  /** Length of the stem. */
  h: number;
  /** Size of the leaf (1 = 100 units long). */
  s: number;
}

function Monstera({ x, y, pot, leaves }: { x: number; y: number; pot: "white" | "black"; leaves: LeafSpec[] }) {
  const potWidth = Math.max(56, leaves[0].s * 100);
  return (
    <g>
      {leaves.map(({ a, h, s }, i) => {
        const rad = (a * Math.PI) / 180;
        const ex = x + Math.sin(rad) * h;
        const ey = y - Math.cos(rad) * h;
        const color = LEAF[(i + 1) % 4];
        return (
          <g key={a}>
            <path d={`M${x} ${y} Q${x + Math.sin(rad) * h * 0.3} ${y - h * 0.7} ${ex} ${ey}`} stroke={LEAF[1]} strokeWidth="3" fill="none" />
            <use href="#office-monstera" fill={color} transform={`translate(${ex} ${ey}) rotate(${a * 1.15}) scale(${s})`} />
          </g>
        );
      })}
      <Pot x={x} y={y} width={potWidth} height={potWidth * 0.64} kind={pot} />
    </g>
  );
}

function Areca({ x, y }: { x: number; y: number }) {
  return (
    <g>
      <g transform={`translate(${x} ${y})`}>
        {[
          { a: -64, len: 170 },
          { a: -46, len: 214 },
          { a: -28, len: 236 },
          { a: -12, len: 216 },
          { a: 2, len: 176 },
          { a: -36, len: 150 },
        ].map(({ a, len }, i) => (
          <Frond key={a} angle={a} len={len} color={LEAF[i % 4]} />
        ))}
      </g>
      <Pot x={x} y={y} width={70} height={46} kind="black" />
    </g>
  );
}

function FiddleLeaf({ x, y }: { x: number; y: number }) {
  const leaves = [
    { dx: -4, dy: -48, a: -64, s: 1.05 },
    { dx: 4, dy: -64, a: 58, s: 1.1 },
    { dx: -2, dy: -84, a: -50, s: 1.15 },
    { dx: 6, dy: -100, a: 46, s: 1.2 },
    { dx: 0, dy: -118, a: -38, s: 1.2 },
    { dx: 8, dy: -134, a: 34, s: 1.15 },
    { dx: 4, dy: -150, a: -24, s: 1.1 },
    { dx: 10, dy: -162, a: 20, s: 1.05 },
    { dx: 8, dy: -172, a: -4, s: 1.0 },
  ];
  return (
    <g>
      <path d={`M${x} ${y} Q${x - 6} ${y - 90} ${x + 8} ${y - 172}`} stroke="#5C4433" strokeWidth="4" fill="none" />
      {leaves.map(({ dx, dy, a, s }, i) => (
        <use
          key={dy}
          href="#office-fiddle"
          fill={LEAF[i % 3 === 0 ? 1 : i % 3 === 1 ? 2 : 0]}
          transform={`translate(${x + dx} ${y + dy}) rotate(${a}) scale(${s})`}
        />
      ))}
      <Pot x={x} y={y} width={48} height={40} kind="stone" />
    </g>
  );
}

function BirdOfParadise({ x, y }: { x: number; y: number }) {
  return (
    <g>
      <g transform={`translate(${x} ${y})`}>
        {[
          { a: -38, stem: 120, len: 140 },
          { a: -20, stem: 190, len: 160 },
          { a: -4, stem: 250, len: 170 },
          { a: 12, stem: 200, len: 150 },
          { a: 30, stem: 130, len: 140 },
          { a: -50, stem: 70, len: 110 },
        ].map(({ a, stem, len }, i) => (
          <Paddle key={a} angle={a} stem={stem} len={len} color={LEAF[(i + 1) % 4]} />
        ))}
      </g>
      <Pot x={x} y={y} width={96} height={70} kind="black" />
    </g>
  );
}

/** A plant hanging from the ceiling, its vines trailing down. */
function HangingPothos({ x, potY, vines }: { x: number; potY: number; vines: number[] }) {
  return (
    <g>
      <path d={`M${x} 44 L${x - 18} ${potY} M${x} 44 L${x + 18} ${potY}`} stroke="#B8A58A" strokeWidth="1.6" />
      {vines.map((len, i) => {
        const vx = x - 14 + i * 14;
        const leaves = Array.from({ length: Math.floor(len / 18) }, (_, k) => {
          const ly = potY + 16 + k * 18;
          const side = k % 2 === 0 ? -1 : 1;
          const lx = vx + Math.sin(k * 0.9 + i) * 4;
          return (
            <ellipse
              key={k}
              cx={lx + side * 6}
              cy={ly}
              rx="5.5"
              ry="8"
              fill={LEAF[(k + i) % 4]}
              transform={`rotate(${side * 40} ${lx + side * 6} ${ly})`}
            />
          );
        });
        return (
          <g key={len}>
            <path
              d={`M${vx} ${potY + 10} Q${vx + 8} ${potY + len / 2} ${vx} ${potY + len}`}
              stroke={LEAF[1]}
              strokeWidth="1.6"
              fill="none"
            />
            {leaves}
          </g>
        );
      })}
      <g transform={`translate(${x} ${potY})`}>
        {[-50, -20, 20, 50].map((a) => (
          <ellipse key={a} cx="0" cy="-12" rx="7" ry="11" fill={LEAF[2]} transform={`rotate(${a})`} />
        ))}
      </g>
      <path d={`M${x - 22} ${potY} H${x + 22} Q${x + 20} ${potY + 26} ${x} ${potY + 26} Q${x - 20} ${potY + 26} ${x - 22} ${potY} Z`} fill="#EDE6DA" />
    </g>
  );
}
