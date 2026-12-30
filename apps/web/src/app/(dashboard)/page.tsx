import Link from "next/link";
import {
  BarChart3,
  BookmarkCheck,
  Database,
  FileSearch,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { OverviewSearchEntry } from "@/components/overview/overview-search-entry";
import { BackendHealthCard } from "@/components/status/backend-health-card";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeading } from "@/components/ui/page-heading";

const PLATFORM_CAPABILITIES = [
  {
    title: "Fundamental Intelligence",
    description:
      "Annual and quarterly statements with standalone vs. consolidated clarity, deterministic ratios, and source provenance.",
    icon: BarChart3,
    href: "/stocks",
  },
  {
    title: "AI Research Studio",
    description:
      "Evidence-backed research reports separating verified facts, calculated metrics, management commentary, and scenarios.",
    icon: Sparkles,
    href: "/ai-research",
  },
  {
    title: "Thesis & Watchlist Tracking",
    description:
      "Record reasons, risks, and assumptions for tracked stocks and review them systematically after 30, 60, and 90 days.",
    icon: BookmarkCheck,
    href: "/watchlist",
  },
  {
    title: "Source & Accuracy First",
    description:
      "No invented figures, no silent zero-substitution for missing data, and strict separation of calculation from AI narrative.",
    icon: ShieldCheck,
    href: "/settings",
  },
];

export default function OverviewPage() {
  return (
    <div className="space-y-8">
      <PageHeading
        title="Welcome to NEXORA"
        description="Understand every stock. Before you invest. A focused workspace for Indian equity research across NSE and BSE listed companies."
        badge={<Badge variant="accent">Foundation Build</Badge>}
      />

      {/* Hero search entry card */}
      <Card elevated className="overflow-hidden">
        <CardContent className="space-y-5 p-6 sm:p-7">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <FileSearch className="h-4 w-4 text-accent" aria-hidden="true" />
              <span className="text-xs font-semibold uppercase tracking-[0.1em] text-accent">
                Stock Research Entry
              </span>
            </div>
            <h2 className="text-lg font-semibold tracking-tight text-foreground sm:text-xl">
              Research Indian equities with verified financial data
            </h2>
            <p className="max-w-2xl text-sm leading-relaxed text-secondary">
              NEXORA combines audited financial disclosures, deterministic Python ratio calculations,
              and citation-verified AI explanations. Initial MVP coverage will focus on 20–50 Indian
              listed companies.
            </p>
          </div>
          <OverviewSearchEntry />
        </CardContent>
      </Card>

      {/* Honest empty state for financial data */}
      <EmptyState
        statusLabel="No Data Connected"
        icon={<Database className="h-5 w-5" aria-hidden="true" />}
        title="Financial datasets have not been connected yet"
        description="This Task 002B build establishes the frontend shell and API client foundation. Stock prices, financial statements, ratios, peer comparisons, and AI reports will appear only after verified data pipelines are connected."
      />

      {/* Platform capability overview */}
      <section aria-labelledby="planned-modules-heading" className="space-y-4">
        <div className="flex items-center justify-between">
          <h2
            id="planned-modules-heading"
            className="text-xs font-semibold uppercase tracking-[0.12em] text-muted"
          >
            Platform Architecture
          </h2>
          <span className="text-xs text-muted">Initial Roadmap Modules</span>
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {PLATFORM_CAPABILITIES.map(({ title, description, icon: Icon, href }) => (
            <Link key={title} href={href} className="group block rounded-lg">
              <Card className="h-full transition-colors duration-150 group-hover:border-accent/40">
                <CardContent className="flex h-full flex-col gap-3 p-5">
                  <div className="flex items-center justify-between">
                    <div className="flex h-9 w-9 items-center justify-center rounded-md border border-border bg-surface-elevated text-accent">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <Badge variant="neutral">Planned</Badge>
                  </div>
                  <div className="space-y-1">
                    <h3 className="text-sm font-semibold text-foreground transition-colors group-hover:text-accent">
                      {title}
                    </h3>
                    <p className="text-sm leading-relaxed text-secondary">{description}</p>
                  </div>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      </section>

      {/* Live backend liveness probe */}
      <BackendHealthCard />
    </div>
  );
}
