import type { Element, ElementContent } from "hast";
import type { ComponentProps } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import rehypeKatex from "rehype-katex";
import rehypeSlug from "rehype-slug";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import { CopyButton } from "./CopyButton";
import { Mermaid } from "./Mermaid";
import styles from "./Markdown.module.css";

function textOf(nodes: ElementContent[]): string {
  return nodes
    .map((node) => (node.type === "text" ? node.value : node.type === "element" ? textOf(node.children) : ""))
    .join("");
}

function codeChild(node: Element | undefined) {
  const child = node?.children.find((c): c is Element => c.type === "element" && c.tagName === "code");
  if (!child) return null;
  const classes = (child.properties.className as string[] | undefined) ?? [];
  const language = classes.find((c) => c.startsWith("language-"))?.slice("language-".length) ?? null;
  return { language, text: textOf(child.children).replace(/\n$/, "") };
}

function Heading({ as: Tag, id, children }: { as: "h2" | "h3" | "h4"; id?: string; children: React.ReactNode }) {
  return (
    <Tag id={id} className={styles[Tag]}>
      {children}
      {id && (
        <a href={`#${id}`} className={styles.anchor} aria-label="Link to this section">
          #
        </a>
      )}
    </Tag>
  );
}

const components: Components = {
  h1: ({ children, id }) => (
    <h1 id={id} className={styles.h1}>
      {children}
    </h1>
  ),
  h2: ({ children, id }) => <Heading as="h2" id={id}>{children}</Heading>,
  h3: ({ children, id }) => <Heading as="h3" id={id}>{children}</Heading>,
  h4: ({ children, id }) => <Heading as="h4" id={id}>{children}</Heading>,
  pre: ({ node, children }) => {
    const code = codeChild(node);
    if (code?.language === "mermaid") return <Mermaid code={code.text} />;
    return (
      <div className={styles.codeBlock}>
        <div className={styles.codeBar}>
          <span>{code?.language ?? "text"}</span>
          {code && <CopyButton text={code.text} />}
        </div>
        <pre>{children}</pre>
      </div>
    );
  },
  table: ({ children }) => (
    <div className={styles.tableWrap}>
      <table>{children}</table>
    </div>
  ),
};

/**
 * Renders the docs Markdown: GitHub tables and task lists, Mermaid diagrams, KaTeX maths.
 * `link` turns links between the Markdown files into the docs pages' routes.
 */
export function Markdown({ source, link = (href) => href }: { source: string; link?: (href: string) => string }) {
  const withLinks: Components = {
    ...components,
    a: ({ href, children }: ComponentProps<"a">) => {
      const external = href?.startsWith("http");
      return (
        <a href={href && link(href)} {...(external ? { target: "_blank", rel: "noreferrer" } : {})}>
          {children}
        </a>
      );
    },
  };
  return (
    <div className={styles.prose}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeSlug, rehypeKatex]}
        components={withLinks}
      >
        {source}
      </ReactMarkdown>
    </div>
  );
}
