"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { X } from "lucide-react";
import { NAV_ITEMS } from "@/components/navigation/nav-items";
import { Badge } from "@/components/ui/badge";
import { SidebarNavItem } from "@/components/ui/sidebar-nav-item";
import { cn } from "@/lib/cn";

export interface SidebarProps {
  className?: string;
  onNavigate?: () => void;
  showCloseButton?: boolean;
  onClose?: () => void;
}

export function Sidebar({ className, onNavigate, showCloseButton = false, onClose }: SidebarProps) {
  const pathname = usePathname();

  return (
    <aside
      aria-label="Primary navigation"
      className={cn(
        "flex h-full w-64 shrink-0 flex-col border-r border-border bg-surface",
        className,
      )}
    >
      <div className="flex h-16 items-center justify-between border-b border-border-subtle px-5">
        <Link
          href="/"
          onClick={onNavigate}
          className="flex items-center gap-2.5 rounded-md focus-visible:outline-accent"
        >
          <span
            aria-hidden="true"
            className="flex h-8 w-8 items-center justify-center rounded-md border border-accent/30 bg-accent-soft font-mono text-sm font-bold text-accent"
          >
            N
          </span>
          <span className="flex flex-col leading-tight">
            <span className="text-sm font-semibold tracking-[0.14em] text-foreground">NEXORA</span>
            <span className="text-[10px] tracking-wide text-muted">Equity Intelligence</span>
          </span>
        </Link>

        {showCloseButton && onClose ? (
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation menu"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-border bg-surface-elevated text-secondary transition-colors hover:text-foreground"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        ) : null}
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
          Workspace
        </p>
        {NAV_ITEMS.map((item) => {
          const isActive =
            item.href === "/" ? pathname === "/" : pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <SidebarNavItem
              key={item.href}
              href={item.href}
              label={item.label}
              icon={item.icon}
              active={isActive}
              badge={item.badge}
              onNavigate={onNavigate}
            />
          );
        })}
      </nav>

      <div className="border-t border-border-subtle px-4 py-4">
        <div className="rounded-md border border-border bg-surface-elevated p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-foreground">NSE &amp; BSE Focus</span>
            <Badge variant="neutral">Phase 1</Badge>
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-secondary">
            Foundation build. No market data feeds or AI providers are connected yet.
          </p>
        </div>
      </div>
    </aside>
  );
}
