import type { HealthResponse, ReadinessResponse } from "@/types/api";

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000/api/v1";

/**
 * Returns the configured public API base URL without a trailing slash.
 * Never store private secrets in NEXT_PUBLIC_* environment variables.
 */
export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  const base = configured && configured.length > 0 ? configured : DEFAULT_API_BASE_URL;
  return base.replace(/\/+$/, "");
}

export class ApiClientError extends Error {
  readonly status: number | null;

  constructor(message: string, status: number | null = null) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
}

async function requestJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${getApiBaseUrl()}${normalizedPath}`;

  let response: Response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
      cache: "no-store",
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiClientError("Unable to reach the backend API. Confirm the FastAPI server is running.");
  }

  if (!response.ok) {
    throw new ApiClientError(`Backend responded with HTTP ${response.status}.`, response.status);
  }

  return (await response.json()) as T;
}

/**
 * Checks application liveness against the versioned backend health endpoint.
 */
export async function checkBackendHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health", signal);
}

/**
 * Checks infrastructure readiness (PostgreSQL and Redis) when needed.
 */
export async function checkBackendReadiness(signal?: AbortSignal): Promise<ReadinessResponse> {
  return requestJson<ReadinessResponse>("/health/ready", signal);
}
