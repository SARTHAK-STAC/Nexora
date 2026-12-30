"use client";

import { useState, type FormEvent } from "react";
import { ArrowRight, Info, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function OverviewSearchEntry() {
  const [query, setQuery] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = query.trim();
    setNotice(
      trimmed.length > 0
        ? `Search for "${trimmed}" cannot run yet because no NSE/BSE market data source is connected.`
        : "Company search will activate once the initial 20–50 company dataset is loaded in Phase 2.",
    );
  }

  return (
    <form onSubmit={handleSubmit} role="search" aria-label="Stock research entry point" className="space-y-3">
      <div className="flex flex-col gap-2.5 sm:flex-row">
        <div className="relative flex-1">
          <label htmlFor="overview-stock-search" className="sr-only">
            Enter an NSE symbol, BSE code, or Indian company name
          </label>
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
            aria-hidden="true"
          />
          <Input
            id="overview-stock-search"
            type="search"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              if (notice) {
                setNotice(null);
              }
            }}
            placeholder="Enter company name, NSE symbol, or BSE code..."
            className="h-10 pl-9"
            aria-describedby={notice ? "overview-search-notice" : undefined}
          />
        </div>
        <Button type="submit" variant="primary" className="h-10 shrink-0 px-5">
          Research Stock
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Button>
      </div>
      {notice ? (
        <p
          id="overview-search-notice"
          role="status"
          className="flex items-start gap-2 rounded-md border border-border bg-surface-elevated px-3 py-2 text-xs leading-relaxed text-secondary"
        >
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
          <span>{notice}</span>
        </p>
      ) : null}
    </form>
  );
}
