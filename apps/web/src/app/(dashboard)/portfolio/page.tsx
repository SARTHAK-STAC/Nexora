import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Briefcase } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeading } from "@/components/ui/page-heading";

export const metadata: Metadata = {
  title: "Portfolio",
};

export default function PortfolioPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        title="Portfolio"
        description="Manually entered holdings, average purchase price, allocation analysis, and sector exposure."
        badge={<Badge variant="neutral">Coming Soon</Badge>}
      />
      <EmptyState
        statusLabel="Post-MVP Module"
        icon={<Briefcase className="h-5 w-5" aria-hidden="true" />}
        title="Portfolio analytics are unavailable"
        description="No holdings, balances, or P&L figures exist yet. Portfolio Intelligence will support manual entry only (no brokerage integrations in the MVP roadmap)."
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
