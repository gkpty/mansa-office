import type { Metadata } from "next";
import "katex/dist/katex.min.css";
import { DocsToc } from "@/components/docs/DocsToc";
import { Markdown } from "@/components/docs/Markdown";
import { docHeadings, readDocs } from "@/lib/docs";
import styles from "./docs.module.css";

export const metadata: Metadata = {
  title: "Docs · Mansa digital office",
  description: "The plan for each AI agent in the Mansa digital office.",
};

export default function DocsPage() {
  const source = readDocs();
  const headings = docHeadings(source);
  const words = source.split(/\s+/).length;
  const minutes = Math.round(words / 230);

  return (
    <div className={styles.page}>
      <aside className={styles.sidebar}>
        <DocsToc headings={headings} />
      </aside>

      <main className={styles.main}>
        <p className={styles.meta}>
          docs.md · {headings.filter((h) => h.level === 2).length} sections · about {minutes} min read
        </p>
        <Markdown source={source} />
        <a href="#" className={styles.toTop}>
          Back to top
        </a>
      </main>
    </div>
  );
}
