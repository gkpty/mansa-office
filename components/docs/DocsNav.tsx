import Link from "next/link";
import { type DocPage, docHref, docPages } from "@/lib/docs";
import styles from "./DocsNav.module.css";

/** Every docs page, grouped: the general pages, then each agent's guide and technical page. */
export function DocsNav({ current }: { current: DocPage }) {
  const groups = Map.groupBy(docPages, (page) => page.group);
  return (
    <nav className={styles.nav} aria-label="Docs pages">
      {[...groups].map(([group, pages]) => (
        <div key={group} className={styles.group}>
          <p className={styles.label}>{group}</p>
          <ul className={styles.list}>
            {pages.map((page) => (
              <li key={page.file}>
                <Link
                  href={docHref(page)}
                  className={styles.link}
                  aria-current={page.file === current.file ? "page" : undefined}
                >
                  {page.title}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}
