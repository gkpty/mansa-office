import { readFileSync } from "node:fs";
import path from "node:path";
import GithubSlugger from "github-slugger";
import { agents } from "./agents";

/** The docs: Markdown files under docs/ at the root of the project. */
const DOCS_DIR = path.join(process.cwd(), "docs");

export interface DocHeading {
  id: string;
  text: string;
  level: 2 | 3;
}

export interface DocPage {
  /** Path under docs/, such as "agents/purchasing/guide.md". */
  file: string;
  /** Route segments under /docs; empty for the docs home. */
  slug: string[];
  title: string;
  group: string;
}

const AGENT_PAGES: { name: string; title: string }[] = [
  { name: "guide", title: "User guide" },
  { name: "technical", title: "How it is built" },
];

/** Every docs page, in sidebar order: the general pages, then a group per agent. */
export const docPages: DocPage[] = [
  { file: "index.md", slug: [], title: "The digital office", group: "General" },
  { file: "platform.md", slug: ["platform"], title: "Platform", group: "General" },
  { file: "roadmap.md", slug: ["roadmap"], title: "Roadmap", group: "General" },
  {
    file: "modules/external/asset-sdk.md",
    slug: ["modules", "asset-sdk"],
    title: "Asset SDK",
    group: "External modules",
  },
  { file: "modules/odoo/index.md", slug: ["modules", "odoo"], title: "Overview", group: "Odoo modules" },
  {
    file: "modules/odoo/l10n_pa_digifact.md",
    slug: ["modules", "odoo", "digifact"],
    title: "Factura electrónica",
    group: "Odoo modules",
  },
  {
    file: "modules/odoo/mansa_projects.md",
    slug: ["modules", "odoo", "mansa-projects"],
    title: "Mansa Projects module",
    group: "Odoo modules",
  },
  ...agents.flatMap((agent) =>
    AGENT_PAGES.map(({ name, title }) => ({
      file: `agents/${agent.id}/${name}.md`,
      slug: ["agents", agent.id, name],
      title,
      group: `${agent.name} · ${agent.role}`,
    })),
  ),
];

export function findDocPage(slug: string[] | undefined): DocPage | undefined {
  const key = (slug ?? []).join("/");
  return docPages.find((page) => page.slug.join("/") === key);
}

export function docHref(page: DocPage): string {
  return ["/docs", ...page.slug].join("/");
}

/**
 * A link written between the Markdown files ("../../platform.md#x"), as the
 * route of that page ("/docs/platform#x"). Other links are left as they are.
 */
export function resolveDocLink(from: DocPage, href: string): string {
  if (/^[a-z]+:|^\/|^#/i.test(href)) return href;
  const [target, hash] = href.split("#");
  if (!target.endsWith(".md")) return href;
  const file = path.posix.normalize(path.posix.join(path.posix.dirname(from.file), target));
  const page = docPages.find((p) => p.file === file);
  if (!page) return href;
  return docHref(page) + (hash ? `#${hash}` : "");
}

/**
 * Reads one docs file. Read synchronously on purpose: with Cache Components a
 * sync read completes during prerender, so the page is static, and in
 * development each reload picks up edits to the file.
 */
export function readDoc(page: DocPage): string {
  return readFileSync(path.join(DOCS_DIR, page.file), "utf8");
}

/** Plain text of a heading line, as rehype-slug will see it. */
function headingText(raw: string) {
  return raw
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/[*_`]/g, "")
    .trim();
}

/**
 * The h2 and h3 headings, with the same ids rehype-slug gives them.
 * Every heading is slugged in order, as rehype-slug does, so repeated
 * titles such as "Planning" get the same -1, -2 suffixes.
 */
export function docHeadings(markdown: string): DocHeading[] {
  const slugger = new GithubSlugger();
  const headings: DocHeading[] = [];
  let fence: string | null = null;

  for (const line of markdown.split("\n")) {
    const fenceMatch = line.match(/^\s*(`{3,}|~{3,})/);
    if (fenceMatch) {
      if (!fence) fence = fenceMatch[1];
      else if (line.trim().startsWith(fence)) fence = null;
      continue;
    }
    if (fence) continue;

    const match = line.match(/^(#{1,6})\s+(.+?)\s*#*\s*$/);
    if (!match) continue;
    const text = headingText(match[2]);
    const id = slugger.slug(text);
    const level = match[1].length;
    if (level === 2 || level === 3) headings.push({ id, text, level });
  }
  return headings;
}
