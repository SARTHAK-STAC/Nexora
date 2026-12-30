import type { Metadata } from "next";
import { ShieldCheck } from "lucide-react";
import { BackendHealthCard } from "@/components/status/backend-health-card";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { PageHeading } from "@/components/ui/page-heading";

export const metadata: Metadata = {
  title: "Settings",
};

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      <PageHeading
        title="Settings"
        description="Environment diagnostics and platform configuration status."
        badge={<Badge variant="accent">Foundation</Badge>}
      />

      <BackendHealthCard />

      <Card>
        <CardHeader className="flex items-center gap-2.5">
          <ShieldCheck className="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-foreground">Account &amp; Preferences</h2>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-secondary">
          <p>
            User authentication, profile settings, notification preferences, and account deletion
            controls have not been implemented yet.
          </p>
          <p className="text-xs text-muted">
            Public frontend configuration uses only non-sensitive{" "}
            <code className="font-mono text-foreground">NEXT_PUBLIC_*</code> environment variables.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
