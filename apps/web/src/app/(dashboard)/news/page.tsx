import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Newspaper } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeading } from "@/components/ui/page-heading";

export const metadata: Metadata = {
  title: "Market News",
};

export default function NewsPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        title="Market News"
        description="Company announcements, earnings updates, categorization, and source-attributed market developments."
        badge={<Badge variant="neutral">Coming Soon</Badge>}
      />
      <EmptyState
        statusLabel="Post-MVP Module"
        icon={<Newspaper className="h-5 w-5" aria-hidden="true" />}
        title="No news feed connected"
        description="Licensed news feeds and exchange announcement pipelines have not been integrated yet. Full licensing review is required before displaying third-party news content."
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
