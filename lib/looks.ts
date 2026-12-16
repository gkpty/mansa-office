/**
 * How each agent looks and where they sit. Purely presentational:
 * the roster in lib/agents.ts knows nothing about this file.
 * An agent with no entry here gets the default look and no desk.
 */

export type HairBack = "none" | "long" | "bob" | "bun" | "ponytail" | "curly";
export type HairFront = "crop" | "side" | "fringe" | "part" | "curly";
export type Accessory =
  | "cap"
  | "hardhat"
  | "glasses"
  | "squareGlasses"
  | "headset"
  | "headphones"
  | "pencil"
  | "moustache"
  | "beard";
export type OutfitStyle = "tee" | "shirt" | "hoodie" | "jacket";
export type ScreenGlyph =
  | "ledger"
  | "chart"
  | "box"
  | "route"
  | "gantt"
  | "chat"
  | "megaphone"
  | "browser"
  | "text";
export type DeskItem = "plant" | "mug" | "books";

export interface AgentLook {
  skin: string;
  hair: string;
  hairBack: HairBack;
  hairFront: HairFront;
  outfit: string;
  outfitStyle: OutfitStyle;
  trousers: string;
  shoes: string;
  accessories: Accessory[];
  /** Colour of the cap, hard hat, headphones or tie. */
  accent: string;
  tie?: boolean;
  screen: ScreenGlyph;
  deskItem: DeskItem;
}

export interface DeskSpot {
  /** Where the agent stands, in scene units (the scene is 1600 x 900). */
  x: number;
  y: number;
  row: "back" | "front";
}

/** Mansa palette, used across the office. */
export const palette = {
  ivory: "#F4EDDF",
  greige: "#D9D1C2",
  taupe: "#AF9483",
  espresso: "#3E2C25",
  chalkyTeal: "#8CAEAA",
  deepTeal: "#1F6E6C",
  forest: "#2B6048",
  viridine: "#1E9383",
  pearlPink: "#B5524A",
  blossom: "#EBB0AA",
  mango: "#C56A45",
  banana: "#F2B544",
  sunshine: "#F6D66E",
  olive: "#6F7044",
  mustang: "#684B40",
  navy: "#2F3E55",
  oak: "#C9A06C",
  walnut: "#7A5238",
} as const;

const p = palette;

export const defaultLook: AgentLook = {
  skin: "#E3B58B",
  hair: "#3A2418",
  hairBack: "none",
  hairFront: "crop",
  outfit: p.taupe,
  outfitStyle: "tee",
  trousers: p.espresso,
  shoes: "#2A1E19",
  accessories: [],
  accent: p.banana,
  screen: "text",
  deskItem: "mug",
};

export const looks: Record<string, AgentLook> = {
  accounting: {
    ...defaultLook,
    skin: "#B77D52",
    hair: "#2B1D14",
    hairBack: "long",
    hairFront: "fringe",
    outfit: p.forest,
    outfitStyle: "shirt",
    screen: "ledger",
    deskItem: "books",
  },
  finance: {
    ...defaultLook,
    skin: "#D2A074",
    hair: "#7C766E",
    hairFront: "side",
    outfit: p.mustang,
    outfitStyle: "jacket",
    trousers: "#4B4642",
    accessories: ["moustache"],
    accent: p.mango,
    tie: true,
    screen: "chart",
    deskItem: "mug",
  },
  purchasing: {
    ...defaultLook,
    skin: "#EBC4A0",
    hair: "#8A5A33",
    hairFront: "fringe",
    outfit: p.olive,
    outfitStyle: "tee",
    screen: "box",
    deskItem: "plant",
  },
  logistics: {
    ...defaultLook,
    skin: "#C98F62",
    hair: "#2B1D14",
    hairFront: "crop",
    outfit: p.banana,
    outfitStyle: "jacket",
    trousers: p.navy,
    accessories: ["cap"],
    accent: p.deepTeal,
    screen: "route",
    deskItem: "mug",
  },
  projects: {
    ...defaultLook,
    skin: "#B77D52",
    hair: "#1F1410",
    hairBack: "bob",
    hairFront: "fringe",
    outfit: p.deepTeal,
    outfitStyle: "shirt",
    accessories: ["glasses", "hardhat"],
    accent: p.sunshine,
    screen: "gantt",
    deskItem: "books",
  },
  sales: {
    ...defaultLook,
    skin: "#E8B88E",
    hair: "#5A3622",
    hairBack: "long",
    hairFront: "part",
    outfit: p.pearlPink,
    outfitStyle: "shirt",
    accessories: ["headset"],
    screen: "chat",
    deskItem: "plant",
  },
  marketing: {
    ...defaultLook,
    skin: "#DDAA7F",
    hair: "#B5653A",
    hairBack: "ponytail",
    hairFront: "side",
    outfit: p.mango,
    outfitStyle: "tee",
    trousers: p.navy,
    screen: "megaphone",
    deskItem: "mug",
  },
  website: {
    ...defaultLook,
    skin: "#EBC4A0",
    hair: "#3A2418",
    hairFront: "side",
    outfit: p.viridine,
    outfitStyle: "hoodie",
    accessories: ["beard", "glasses"],
    screen: "browser",
    deskItem: "plant",
  },
  blog: {
    ...defaultLook,
    skin: "#7A4A2E",
    hair: "#1F1410",
    hairFront: "curly",
    outfit: p.navy,
    outfitStyle: "shirt",
    accessories: ["pencil"],
    screen: "text",
    deskItem: "books",
  },
};

export const desks: Record<string, DeskSpot> = {
  accounting: { x: 185, y: 612, row: "back" },
  finance: { x: 490, y: 612, row: "back" },
  purchasing: { x: 795, y: 612, row: "back" },
  logistics: { x: 1100, y: 612, row: "back" },
  projects: { x: 1405, y: 612, row: "back" },
  sales: { x: 335, y: 828, row: "front" },
  marketing: { x: 640, y: 828, row: "front" },
  website: { x: 945, y: 828, row: "front" },
  blog: { x: 1250, y: 828, row: "front" },
};

export function lookFor(agentId: string): AgentLook {
  return looks[agentId] ?? defaultLook;
}
