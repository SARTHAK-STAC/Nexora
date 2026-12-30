"use client";

import { useState, type FormEvent, type RefObject } from "react";
import { usePathname } from "next/navigation";
import { Menu, Search, UserRound } from "lucide-react";
import { getPageTitle } from "@/components/navigation/nav-items";
import { Input } from "@/components/ui/input";

export interface HeaderProps {
  onOpenMobileMenu: () => void;
  mobileMenuOpen: boolean;
  mobileMenuButtonRef: RefObject<HTMLButtonElement | null>;
}

export function Header({
  onOpenMobileMenu,
  mobileMenuOpen,
  mobileMenuButtonRef,
}: HeaderProps) {
  const pathname = usePathname();
  const pageTitle = getPageTitle(pathname);
  const [query, setQuery] = useState("");
  const [searchNotice, setSearchNotice] = useState<string | null>(null);

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSearchNotice("Company search is not connected to a data source yet.");
  }

  return (
    <header className="sticky top-0 z-20 border-b border-border bg-background/95 backdrop-blur-sm">
      <div className="flex h-16 items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-3">
          <button
            ref={mobileMenuButtonRef}
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            aria-expanded={mobileMenuOpen}
            aria-controls="mobile-navigation-drawer"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border bg-surface text-secondary transition-colors hover:border-accent/40 hover:text-foreground lg:hidden"
          >
            <Menu className="h-4 w-4" aria-hidden="true" />
          </button>
          <span className="truncate text-sm font-semibold tracking-tight text-foreground sm:text-base">
            {pageTitle}
          </span>
        </div>

        <form
          onSubmit={handleSearchSubmit}
          role="search"
          aria-label="Company search"
          className="relative hidden w-full max-w-sm md:block"
        >
          <label htmlFor="header-stock-search" className="sr-only">
            Search NSE or BSE company (not connected yet)
          </label>
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
            aria-hidden="true"
          />
          <Input
            id="header-stock-search"
            type="search"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              if (searchNotice) {
                setSearchNotice(null);
              }
            }}
            onKeyDown={(event) => {
              if (event.key === "Escape" && searchNotice) {
                setSearchNotice(null);
              }
            }}
            onBlur={() => {
              if (searchNotice) {
                setSearchNotice(null);
              }
            }}
            placeholder="Search NSE / BSE company (unavailable)"
            className="pl-9 text-xs"
            aria-describedby={searchNotice ? "header-search-notice" : undefined}
          />
          {searchNotice ? (
            <p
              id="header-search-notice"
              role="status"
              className="absolute left-0 right-0 top-10 rounded-md border border-border bg-surface-elevated px-3 py-2 text-[11px] text-secondary shadow-lg"
            >
              {searchNotice}
            </p>
          ) : null}
        </form>

        <div className="flex shrink-0 items-center gap-2.5">
          <div
            className="flex items-center gap-2 rounded-md border border-border bg-surface px-2.5 py-1.5"
            aria-label="Account status: not signed in"
          >
            <UserRound className="h-4 w-4 text-muted" aria-hidden="true" />
            <span className="hidden text-xs font-medium text-secondary sm:inline">
              Account Unavailable
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
