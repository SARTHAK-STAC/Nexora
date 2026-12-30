import {
  Bookmark,
  Briefcase,
  LayoutDashboard,
  Newspaper,
  Search,
  Settings,
  Sparkles,
  type LucideIcon,
} from "lucide-react";

export interface NavItemConfig {
  href: string;
  label: string;
  pageTitle: string;
  icon: LucideIcon;
  implemented: boolean;
  badge?: string;
}

export const NAV_ITEMS: NavItemConfig[] = [
  {
    href: "/",
    label: "Overview",
    pageTitle: "Overview",
    icon: LayoutDashboard,
    implemented: true,
  },
  {
    href: "/stocks",
    label: "Stock Research",
    pageTitle: "Stock Research",
    icon: Search,
    implemented: false,
    badge: "Soon",
  },
  {
    href: "/news",
    label: "Market News",
    pageTitle: "Market News",
    icon: Newspaper,
    implemented: false,
    badge: "Soon",
  },
  {
    href: "/watchlist",
    label: "Watchlist",
    pageTitle: "Watchlist",
    icon: Bookmark,
    implemented: false,
    badge: "Soon",
  },
  {
    href: "/portfolio",
    label: "Portfolio",
    pageTitle: "Portfolio",
    icon: Briefcase,
    implemented: false,
    badge: "Soon",
  },
  {
    href: "/ai-research",
    label: "AI Research",
    pageTitle: "AI Research Studio",
    icon: Sparkles,
    implemented: false,
    badge: "Soon",
  },
  {
    href: "/settings",
    label: "Settings",
    pageTitle: "Settings",
    icon: Settings,
    implemented: true,
  },
];

export function getPageTitle(pathname: string): string {
  const exact = NAV_ITEMS.find((item) => item.href === pathname);
  if (exact) {
    return exact.pageTitle;
  }
  const prefix = NAV_ITEMS.find((item) => item.href !== "/" && pathname.startsWith(item.href));
  return prefix ? prefix.pageTitle : "NEXORA";
}
