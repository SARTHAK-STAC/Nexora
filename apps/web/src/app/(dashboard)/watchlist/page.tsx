import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Bookmark } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeading } from "@/components/ui/page-heading";

export const metadata: Metadata = {
  title: "Watchlist",
};

export default function WatchlistPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        title="Watchlist"
        description="Track NSE and BSE companies of interest alongside structured 30-, 60-, and 90-day investment thesis reviews."
        badge={<Badge variant="neutral">Coming Soon</Badge>}
      />
      <EmptyState
        statusLabel="Requires Authentication"
        icon={<Bookmark className="h-5 w-5" aria-hidden="true" />}
        title="Watchlists are not active yet"
        description="User-isolated watchlists and investment thesis tracking depend on user authentication and the core company database, planned in upcoming phases."
        action={
          <Link
            href="/"
            className="inline-flex h-9 items-center gap-2 rounded-md border border-border bg-surface-elevated px-4 text-sm font-medium text-foreground transition-colors hover:border-accent/50 hover:text-accent"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to Overview
          </Link>
        }
      />
    </div>
  );
}
