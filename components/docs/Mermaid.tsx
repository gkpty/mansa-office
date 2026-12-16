"use client";

import { useEffect, useId, useState } from "react";
import styles from "./Markdown.module.css";

let ready: Promise<typeof import("mermaid").default> | null = null;

function loadMermaid() {
  ready ??= import("mermaid").then(({ default: mermaid }) => {
    mermaid.initialize({
      startOnLoad: false,
      theme: "base",
      fontFamily: '"Outfit Variable", "Outfit", ui-sans-serif, system-ui, sans-serif',
      themeVariables: {
        primaryColor: "#F4EDDF",
        primaryBorderColor: "#3E2C25",
        primaryTextColor: "#3E2C25",
        secondaryColor: "#EBF1EF",
        tertiaryColor: "#FBF6EC",
        lineColor: "#6B564B",
        edgeLabelBackground: "#FBF6EC",
        fontSize: "15px",
      },
      flowchart: { curve: "basis", padding: 14, wrappingWidth: 460, nodeSpacing: 40, rankSpacing: 56 },
    });
    return mermaid;
  });
  return ready;
}

/** Draws a Mermaid diagram from its source. Shows the source until it is drawn, or if it fails. */
export function Mermaid({ code }: { code: string }) {
  const id = `mermaid-${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  const [svg, setSvg] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    loadMermaid()
      .then((mermaid) => mermaid.render(id, code))
      .then(({ svg: drawn }) => {
        if (!cancelled) setSvg(drawn);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [id, code]);

  if (svg) {
    return <div className={styles.diagram} role="img" aria-label="Diagram" dangerouslySetInnerHTML={{ __html: svg }} />;
  }
  return (
    <pre className={styles.diagramSource} data-failed={failed ? "true" : undefined}>
      <code>{code}</code>
    </pre>
  );
}
