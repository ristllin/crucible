"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import {
  Shield,
  Play,
  Database,
  BarChart3,
  Clock,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: Shield },
  { href: "/runs/", label: "Runs", icon: Play },
  { href: "/cves/", label: "CVE Browser", icon: Database },
  { href: "/benchmarks/", label: "Benchmarks", icon: BarChart3 },
  { href: "/history/", label: "History", icon: Clock },
] as const;

export function AppNav() {
  const pathname = usePathname();

  return (
    <nav className="flex w-56 flex-col border-r border-border bg-card">
      <div className="flex h-14 items-center gap-2 border-b border-border px-4">
        <Shield className="h-6 w-6 text-accent" />
        <span className="text-lg font-semibold text-card-foreground">
          Crucible
        </span>
      </div>
      <div className="flex flex-1 flex-col gap-1 p-2">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active =
            href === "/"
              ? pathname === "/" || pathname === ""
              : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
                active
                  ? "bg-accent/10 text-accent"
                  : "text-muted-foreground hover:bg-muted hover:text-card-foreground"
              )}
            >
              <Icon className="h-4 w-4" />
              {label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
