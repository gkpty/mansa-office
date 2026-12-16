"use client";

import { useState } from "react";
import styles from "./Markdown.module.css";

export function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      className={styles.copy}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        } catch {
          // Clipboard blocked: leave the button as it was.
        }
      }}
    >
      {copied ? "Copied" : "Copy"}
    </button>
  );
}
