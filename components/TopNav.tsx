"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { currentUser, initials } from "@/lib/user";
import styles from "./TopNav.module.css";

/** The two sections of the app. The docs have their own button on the right. */
const SECTIONS = [
  { href: "/", label: "Office" },
  { href: "/tasks", label: "Tasks" },
] as const;

export function TopNav() {
  const pathname = usePathname();
  const onDocs = pathname.startsWith("/docs");
  const onRoadmap = pathname.startsWith("/roadmap");

  return (
    <header className={styles.bar}>
      <Link href="/" className={styles.brand}>
        <span className={styles.brandMark} aria-hidden="true">
          M
        </span>
        <span className={styles.brandText}>
          Mansa <span className={styles.brandSub}>digital office</span>
        </span>
      </Link>

      <nav className={styles.sections} aria-label="Main">
        {SECTIONS.map(({ href, label }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={styles.section}
              aria-current={active ? "page" : undefined}
            >
              {label}
            </Link>
          );
        })}
      </nav>

      <div className={styles.end}>
        <Link href="/roadmap" className={styles.docs} aria-current={onRoadmap ? "page" : undefined}>
          <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true">
            <path
              d="M4 5.5h1.5M4 10h1.5M4 14.5h1.5M8.5 5.5H16M8.5 10H16M8.5 14.5H13"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
            />
          </svg>
          Roadmap
        </Link>
        <Link href="/docs" className={styles.docs} aria-current={onDocs ? "page" : undefined}>
          <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true">
            <path
              d="M4 3.5h8l4 4v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-12a1 1 0 0 1 1-1Z M12 3.5v4h4 M6.5 11h7 M6.5 14h5"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinejoin="round"
              strokeLinecap="round"
            />
          </svg>
          Docs
        </Link>
        <ProfileMenu />
      </div>
    </header>
  );
}

function ProfileMenu() {
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const pathname = usePathname();

  // Close when the route changes, and when Activity hides this tree.
  const [lastPath, setLastPath] = useState(pathname);
  if (pathname !== lastPath) {
    setLastPath(pathname);
    setOpen(false);
  }
  useLayoutEffect(() => () => setOpen(false), []);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className={styles.profile} ref={rootRef}>
      <button
        ref={buttonRef}
        type="button"
        className={styles.avatarButton}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => setOpen((value) => !value)}
      >
        <span className={styles.avatar} aria-hidden="true">
          {initials(currentUser.name)}
        </span>
        <span className={styles.avatarName}>{currentUser.name.split(" ")[0]}</span>
        <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true" className={styles.caret}>
          <path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      </button>

      {open && (
        <div className={styles.menu} id={menuId} role="menu" aria-label="Profile">
          <div className={styles.who}>
            <span className={styles.avatarLarge} aria-hidden="true">
              {initials(currentUser.name)}
            </span>
            <span>
              <span className={styles.whoName}>{currentUser.name}</span>
              <span className={styles.whoRole}>{currentUser.role}</span>
              <span className={styles.whoEmail}>{currentUser.email}</span>
            </span>
          </div>
          <div className={styles.menuGroup}>
            <MenuItem label="Your profile" soon />
            <MenuItem label="Notifications" soon />
            <MenuItem label="Odoo connection" soon />
            <Link href="/docs" role="menuitem" className={styles.menuItem} onClick={() => setOpen(false)}>
              Docs
            </Link>
          </div>
          <div className={styles.menuGroup}>
            <MenuItem label="Sign out" soon />
          </div>
        </div>
      )}
    </div>
  );
}

/** A menu entry for a page that does not exist yet. */
function MenuItem({ label, soon }: { label: string; soon?: boolean }) {
  return (
    <button type="button" role="menuitem" className={styles.menuItem} aria-disabled={soon} disabled={soon}>
      {label}
      {soon && <span className={styles.soon}>Soon</span>}
    </button>
  );
}
