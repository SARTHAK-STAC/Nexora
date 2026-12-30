"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiClientError, checkBackendHealth } from "@/lib/api/client";
import type { HealthCheckState } from "@/types/api";

/**
 * Fetches backend liveness status using the centralized API client.
 * Cancels superseded in-flight requests on manual retry and on unmount.
 */
export function useBackendHealth() {
  const [state, setState] = useState<HealthCheckState>({ status: "idle" });
  const abortRef = useRef<AbortController | null>(null);

  const runCheck = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setState({ status: "loading" });
    try {
      const data = await checkBackendHealth(controller.signal);
      if (controller.signal.aborted) {
        return;
      }
      setState({ status: "ok", data });
    } catch (error) {
      if (
        controller.signal.aborted ||
        (error instanceof DOMException && error.name === "AbortError")
      ) {
        return;
      }
      const message =
        error instanceof ApiClientError
          ? error.message
          : "Unexpected error while checking backend status.";
      setState({ status: "error", message });
    }
  }, []);

  useEffect(() => {
    void runCheck();
    return () => {
      abortRef.current?.abort();
      abortRef.current = null;
    };
  }, [runCheck]);

  const refresh = useCallback(() => {
    void runCheck();
  }, [runCheck]);

  return { state, refresh };
}
