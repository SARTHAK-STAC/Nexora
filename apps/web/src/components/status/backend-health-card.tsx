"use client";

import { Activity, AlertCircle, CheckCircle2, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { useBackendHealth } from "@/hooks/use-backend-health";
import { getApiBaseUrl } from "@/lib/api/client";

export function BackendHealthCard() {
  const { state, refresh } = useBackendHealth();
  const apiBaseUrl = getApiBaseUrl();

  return (
    <Card>
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2.5">
          <Activity className="h-4 w-4 text-accent" aria-hidden="true" />
          <div>
            <h2 className="text-sm font-semibold text-foreground">Backend API Status</h2>
            <p className="font-mono text-[11px] text-muted">{apiBaseUrl}/health</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {state.status === "ok" ? (
            <Badge variant="success">
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
              Connected
            </Badge>
          ) : state.status === "error" ? (
            <Badge variant="error">
              <AlertCircle className="h-3 w-3" aria-hidden="true" />
              Unreachable
            </Badge>
          ) : (
            <Badge variant="neutral">Checking</Badge>
          )}
          <Button
            size="sm"
            variant="secondary"
            onClick={refresh}
            disabled={state.status === "loading"}
            aria-label="Retry backend health check"
          >
            <RefreshCw
              className={state.status === "loading" ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
              aria-hidden="true"
            />
            Retry
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {state.status === "loading" || state.status === "idle" ? (
          <p className="text-sm text-secondary" role="status">
            Checking backend API liveness endpoint...
          </p>
        ) : state.status === "ok" ? (
          <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-xs text-muted">Service</dt>
              <dd className="mt-1 font-mono text-foreground">{state.data.service}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted">Version</dt>
              <dd className="mt-1 font-mono text-foreground">{state.data.version}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted">Environment</dt>
              <dd className="mt-1 font-mono text-foreground">{state.data.environment}</dd>
            </div>
          </dl>
        ) : (
          <p className="text-sm text-secondary" role="alert">
            {state.message} Start the FastAPI server from <code className="font-mono text-xs text-foreground">apps/api</code>{" "}
            to verify live connectivity.
          </p>
        )}
      </CardContent>
    </Card>
  );
}
