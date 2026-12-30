import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeading } from "@/components/ui/page-heading";

export const metadata: Metadata = {
  title: "AI Research Studio",
};

export default function AiResearchPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        title="AI Research Studio"
        description="Evidence-backed fundamental synthesis, risk identification, bull/base/bear scenarios, and verifiable source citations."
        badge={<Badge variant="neutral">Coming Soon</Badge>}
      />
      <EmptyState
        statusLabel="Phase 4 Module"
        icon={<Sparkles className="h-5 w-5" aria-hidden="true" />}
        title="AI research pipeline is not connected"
        description="No LLM provider or vector retrieval store is active in this build. Once enabled, AI reports will rely exclusively on verified financial engine outputs and source-checked filings."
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
