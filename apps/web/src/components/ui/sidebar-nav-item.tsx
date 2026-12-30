import Link from "next/link";
import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/cn";

export interface SidebarNavItemProps {
  href: string;
  label: string;
  icon: LucideIcon;
  active: boolean;
  badge?: string;
  onNavigate?: () => void;
}

export function SidebarNavItem({
  href,
  label,
  icon: Icon,
  active,
  badge,
  onNavigate,
}: SidebarNavItemProps) {
  return (
    <Link
      href={href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "group flex items-center justify-between gap-2.5 rounded-md border px-3 py-2 text-sm font-medium transition-colors duration-150",
        active
          ? "border-accent/25 bg-accent-soft text-accent"
          : "border-transparent text-secondary hover:bg-surface-elevated hover:text-foreground",
      )}
    >
      <span className="flex items-center gap-2.5">
        <Icon
          className={cn(
            "h-4 w-4 shrink-0 transition-colors",
            active ? "text-accent" : "text-muted group-hover:text-secondary",
          )}
          aria-hidden="true"
        />
        <span>{label}</span>
      </span>
      {badge ? (
        <span className="rounded border border-border px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider text-muted">
          {badge}
        </span>
      ) : null}
    </Link>
  );
}
