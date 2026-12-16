import { readFileSync } from "node:fs";
import path from "node:path";
import GithubSlugger from "github-slugger";

/** The plan for the digital office, kept as Markdown at the root of the project. */
const DOCS_FILE = path.join(process.cwd(), "docs.md");

export interface DocHeading {
  id: string;
  text: string;
  level: 2 | 3;
}

/**
 * Reads docs.md. Read synchronously on purpose: with Cache Components a sync
 * read completes during prerender, so the page is static, and in development
 * each reload picks up edits to the file.
 */
export function readDocs(): string {
  return readFileSync(DOCS_FILE, "utf8");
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
