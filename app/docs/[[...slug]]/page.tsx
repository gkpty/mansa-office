import type { Metadata } from "next";
import { notFound } from "next/navigation";
import "katex/dist/katex.min.css";
import { DocsNav } from "@/components/docs/DocsNav";
import { DocsToc } from "@/components/docs/DocsToc";
import { Markdown } from "@/components/docs/Markdown";
import { docHeadings, docPages, findDocPage, readDoc, resolveDocLink } from "@/lib/docs";
import styles from "../docs.module.css";

type Props = { params: Promise<{ slug?: string[] }> };

/** Each docs page is a different file chosen by its URL: there is no shared shell to prefetch. */
export const instant = false;

export function generateStaticParams() {
  return docPages.map((page) => ({ slug: page.slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const page = findDocPage((await params).slug);
  if (!page) return {};
  const title = page.group === "General" ? page.title : `${page.group.split(" · ")[0]}: ${page.title}`;
  return { title: `${title} · Docs · Mansa digital office` };
}

export default async function DocsPage({ params }: Props) {
  const page = findDocPage((await params).slug);
  if (!page) notFound();
  const source = readDoc(page);
  const headings = docHeadings(source);
  const minutes = Math.max(1, Math.round(source.split(/\s+/).length / 230));

  return (
    <div className={styles.page}>
      <aside className={styles.sidebar}>
        <DocsNav current={page} />
      </aside>

      <main className={styles.main}>
        <p className={styles.meta}>
          {page.group} · docs/{page.file} · about {minutes} min read
        </p>
        <Markdown source={source} link={(href) => resolveDocLink(page, href)} />
        <a href="#" className={styles.toTop}>
          Back to top
        </a>
      </main>

      {headings.length > 0 && (
        <aside className={styles.toc}>
          <DocsToc headings={headings} />
        </aside>
      )}
    </div>
  );
}
