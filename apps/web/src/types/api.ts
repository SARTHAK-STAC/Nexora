/**
 * Typed API response contracts aligned with apps/api/app/api/routes/health.py.
 */

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
}

export interface ReadinessChecks {
  database: "ok" | "unavailable";
  redis: "ok" | "unavailable";
}

export interface ReadinessResponse {
  status: "ready" | "not_ready";
  checks: ReadinessChecks;
}

export type HealthCheckState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "ok"; data: HealthResponse }
  | { status: "error"; message: string };
