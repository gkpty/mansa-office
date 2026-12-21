/**
 * Shared types for the office UI and its API layer.
 * The UI only depends on these shapes, so the mock data behind the
 * API routes can be swapped for the real agent service later.
 */

export type TaskStatus = "running" | "scheduled" | "needs-approval";

export interface AgentTask {
  id: string;
  title: string;
  /** How often the task runs, in plain words: "Daily", "Weekly", "Per project". */
  cadence: string;
  status: TaskStatus;
}

export interface Agent {
  id: string;
  name: string;
  /** Short role name shown on the desk plate: "Logistics", "Sales". */
  role: string;
  /** One sentence in the agent's own voice. Shown on hover and in the panel. */
  intro: string;
  /** The people on the team this agent works for. */
  helps: string;
  /** The three things this agent mainly does. Shown on hover. */
  functions: string[];
  tasks: AgentTask[];
}

export interface ChatMessage {
  id: string;
  agentId: string;
  from: "you" | "agent";
  text: string;
  /** ISO 8601 timestamp. */
  sentAt: string;
}

/** POST /api/agents/[id]/messages request body. */
export interface SendMessageRequest {
  text: string;
}

/** POST /api/agents/[id]/messages response body. */
export interface SendMessageResponse {
  message: ChatMessage;
}

/** GET /api/agents response body. */
export interface ListAgentsResponse {
  agents: Agent[];
}

/* Conversations with an agent that works through a task step by step (Pablo). */

/** One problem Pablo found in the purchasing sheet, with his proposed fix. */
export interface SheetFix {
  id: string;
  rule: string;
  sku: string;
  /** The sheet row number. */
  row: number;
  column: string;
  current: string;
  /** null when Pablo sees a problem but cannot tell the right value. */
  proposed: string | null;
  reason: string;
  question: boolean;
  /** The sheet tab the cell is on; products when absent. */
  tab?: string;
}

export interface PlanStep {
  kind:
    | "product"
    | "photo"
    | "part"
    | "vendor_price"
    | "kit_bom"
    | "packaging"
    | "uom"
    | "vendor"
    | "material"
    | "material_price"
    | "material_po"
    | "subcontract_bom"
    | "part_price"
    | "product_cost"
    | "purchase_order"
    | "po_arrival"
    | "landed_cost";
  sku: string;
  status: "create" | "update" | "exists" | "question";
  summary: string;
  note: string;
}

export type ConversationCard =
  | { type: "fixes"; open: boolean; items: SheetFix[]; accepted?: string[] }
  | {
      type: "odoo_plan";
      open: boolean;
      counts: Record<PlanStep["status"], number>;
      questions: string[];
      steps: PlanStep[];
      run?: string;
      /** What the button does: the products plan or the materials plan. */
      action?:
        | "confirm_odoo"
        | "confirm_materials"
        | "confirm_po"
        | "confirm_landed"
        | "confirm_arrival";
    }
  | {
      type: "materials";
      open: boolean;
      materials: MaterialCost[];
      products: MaterialProductCost[];
      questions: string[];
      problems: string[];
      /** Documents in another currency, each with the rate used on its date. */
      conversions?: string[];
    }
  | {
      type: "photo_sort";
      open: boolean;
      items: PhotoSortItem[];
      accepted?: string[];
    }
  | {
      type: "landed_inputs";
      open: boolean;
      values: LandedInputs;
      /** Kinds of cost a quotation already covers. */
      quoted: string[];
    }
  | {
      type: "landed_costs";
      kind: "estimate" | "actual";
      goods: number;
      total: number;
      percent: number | null;
      lines: LandedCostLine[];
      by_type: {
        type: string;
        label: string;
        amount: number;
        estimate: number | null;
      }[];
      products: {
        sku: string;
        quantity: number;
        unit_price: number;
        landed_unit: number;
      }[];
      missing: string[];
    };

/** A photo from the folder Gabriel shared, and the product Pablo thinks it shows. */
export interface PhotoSortItem {
  file_id: string;
  name: string;
  sku: string | null;
  /** "file name", "folder name", or what Claude saw in it. */
  how: string;
}

/** The landed-cost estimate's inputs: rates in percent, amounts in USD. */
export interface LandedInputs {
  duty_percent: number | null;
  import_tax_percent: number | null;
  local_transport: number | null;
  customs: number | null;
  handling: number | null;
  other: number | null;
}

export interface LandedCostLine {
  cost_type: string;
  label: string;
  description: string;
  amount_usd: number;
  source: string;
  actual: boolean;
  original: string;
}

/** One fabric or leather Mansa bought for an order: how its landed cost is built. */
export interface MaterialCost {
  sku: string;
  name: string;
  kind: "fabric" | "leather";
  vendor: string;
  vendor_code: string;
  /** The invoice lines, in the vendor's units. */
  bought: string;
  /** Stock unit: m² for fabric, ft² for leather. */
  unit: string;
  stock_qty: number;
  width: number | null;
  width_assumed: boolean;
  price: number | null;
  shipping: number | null;
  charges: number | null;
  landed: number | null;
  consumption: string;
  used: number;
  leftover: number;
  leftover_value: number;
  /** Leftover charged to the products that use it. */
  absorb: boolean;
  /** All that was sent went into the pieces (Gabriel said so, or short by a little). */
  all_used?: boolean;
  sure: boolean;
  reason: string;
  products: string[];
}

export interface MaterialProductCost {
  sku: string;
  material: string;
  factory_cost: number | null;
  per_piece: number | null;
  unit: string;
  material_cost: number | null;
  total: number | null;
}

export interface ConversationMessage {
  id: string;
  from: "agent" | "you";
  text: string;
  sentAt: string;
  card: ConversationCard | null;
  /** Names of the files sent with the message. */
  files: string[];
}

export interface Conversation {
  id: string;
  agent: string;
  stage: string;
  /** True while the agent works on the last message; poll until it is false. */
  busy: boolean;
  messages: ConversationMessage[];
}

/** POST /api/agents/[id]/conversations/[cid]/actions request body. */
export interface ConversationAction {
  type:
    | "apply_fixes"
    | "continue"
    | "confirm_odoo"
    | "materials_answer"
    | "materials_recost"
    | "materials_confirm"
    | "confirm_materials"
    | "confirm_po"
    | "confirm_landed"
    | "confirm_arrival"
    | "landed_estimate"
    | "confirm_photos";
  accepted?: string[];
  values?: Partial<Record<keyof LandedInputs, number | null>>;
  answers?: QuestionAnswer[];
}

/** Gabriel's answer to one of the agent's questions. */
export interface QuestionAnswer {
  question: string;
  answer: "yes" | "no" | null;
  comment: string;
}
