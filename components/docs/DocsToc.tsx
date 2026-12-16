"use client";

import { useEffect, useMemo, useState } from "react";
import type { DocHeading } from "@/lib/docs";
import styles from "./DocsToc.module.css";

interface Section {
  heading: DocHeading;
  children: DocHeading[];
}

/** "On this page": every section, with the subsections of the one being read. */
export function DocsToc({ headings }: { headings: DocHeading[] }) {
  const [activeId, setActiveId] = useState<string | null>(headings[0]?.id ?? null);
  const [query, setQuery] = useState("");

  const sections = useMemo(() => {
    const list: Section[] = [];
    for (const heading of headings) {
      if (heading.level === 2) list.push({ heading, children: [] });
      else list.at(-1)?.children.push(heading);
    }
    return list;
  }, [headings]);

  // Track the heading nearest the top of the screen.
  useEffect(() => {
    const elements = headings
      .map(({ id }) => document.getElementById(id))
      .filter((el): el is HTMLElement => el !== null);
    if (elements.length === 0) return;

    let frame = 0;
    const update = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const line = 120;
        let current = elements[0].id;
        for (const el of elements) {
          if (el.getBoundingClientRect().top <= line) current = el.id;
          else break;
        }
        setActiveId(current);
      });
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, [headings]);

  const activeSection = sections.find(
    ({ heading, children }) => heading.id === activeId || children.some((child) => child.id === activeId),
  )?.heading.id;

  const needle = query.trim().toLowerCase();
  const visible = needle
    ? sections
        .map(({ heading, children }) => ({
          heading,
          children: children.filter((child) => child.text.toLowerCase().includes(needle)),
          match: heading.text.toLowerCase().includes(needle),
        }))
        .filter(({ match, children }) => match || children.length > 0)
    : sections;

  return (
    <nav className={styles.toc} aria-label="On this page">
      <p className={styles.label}>On this page</p>
      <input
        type="search"
        className={styles.search}
        placeholder="Find a section"
        aria-label="Find a section"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
      />
      <ol className={styles.list}>
        {visible.map(({ heading, children }) => {
          const open = needle ? children.length > 0 : heading.id === activeSection;
          return (
            <li key={heading.id}>
              <a
                href={`#${heading.id}`}
                className={styles.link}
                aria-current={heading.id === activeId ? "location" : undefined}
                data-section-active={heading.id === activeSection ? "true" : undefined}
              >
                {heading.text}
              </a>
              {open && children.length > 0 && (
                <ol className={styles.sublist}>
                  {children.map((child) => (
                    <li key={child.id}>
                      <a
                        href={`#${child.id}`}
                        className={styles.sublink}
                        aria-current={child.id === activeId ? "location" : undefined}
                      >
                        {child.text}
                      </a>
                    </li>
                  ))}
                </ol>
              )}
            </li>
          );
        })}
        {visible.length === 0 && <li className={styles.empty}>No section matches “{query}”.</li>}
      </ol>
    </nav>
  );
}
