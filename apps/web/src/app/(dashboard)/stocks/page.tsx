import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeading } from "@/components/ui/page-heading";

export const metadata: Metadata = {
  title: "Stock Research",
};

export default function StocksPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        title="Stock Research"
        description="Company profiles, standalone and consolidated financial statements, deterministic ratios, shareholding patterns, and peer comparisons."
        badge={<Badge variant="neutral">Coming Soon</Badge>}
      />
      <EmptyState
        statusLabel="Not Yet Implemented"
        icon={<Search className="h-5 w-5" aria-hidden="true" />}
        title="No company universe loaded"
        description="Stock profiles, financial statements, and search will be enabled once the Phase 2 database schema, ratio engine, and verified disclosure ingestion pipeline are implemented."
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
