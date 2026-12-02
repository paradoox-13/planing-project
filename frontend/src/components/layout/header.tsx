"use client";

import { Bell, Menu, Moon, Search, Sun } from "lucide-react";
import { usePathname } from "next/navigation";

import { Button } from "@/components/ui/button";
import { useTheme } from "@/components/providers/theme-provider";
import { NAV_GROUPS } from "@/lib/navigation";

function usePageTitle() {
  const pathname = usePathname();
  for (const group of NAV_GROUPS) {
    for (const item of group.items) {
      if (item.href && pathname.startsWith(item.href)) {
        return { group: group.title, title: item.label };
      }
    }
  }
  return { group: "سامانه", title: "داشبورد" };
}

export function Header({ onMenuClick }: { onMenuClick: () => void }) {
  const { group, title } = usePageTitle();
  const { theme, toggleTheme } = useTheme();

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-border bg-surface/85 px-4 backdrop-blur">
      <button
        type="button"
        onClick={onMenuClick}
        className="grid size-9 place-items-center rounded-lg border border-border text-muted-foreground lg:hidden"
        aria-label="باز کردن منو"
      >
        <Menu className="size-4" />
      </button>

      <nav aria-label="مسیر صفحه" className="flex min-w-0 items-center gap-1.5 text-xs">
        <span className="text-muted-foreground">{group}</span>
        <span className="text-border">/</span>
        <span className="truncate font-semibold text-foreground">{title}</span>
      </nav>

      <div className="relative mx-auto hidden w-full max-w-sm md:block">
        <Search className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <input
          type="search"
          disabled
          placeholder="جست‌وجوی سراسری (فاز ۲)"
          className="h-9 w-full cursor-not-allowed rounded-lg border border-border bg-muted/60 pr-9 pl-3 text-xs text-muted-foreground placeholder:text-muted-foreground/70"
        />
      </div>

      <div className="mr-auto flex items-center gap-1.5">
        <Button
          variant="ghost"
          size="icon"
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "ورود به حالت روشن" : "ورود به حالت تاریک"}
          title={theme === "dark" ? "حالت روشن" : "حالت تاریک"}
        >
          {theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
        </Button>

        <Button variant="ghost" size="icon" aria-label="اعلان‌ها" title="اعلان‌ها" disabled>
          <span className="relative">
            <Bell className="size-4" />
            <span className="absolute -right-1 -top-1 size-1.5 rounded-full bg-warning" />
          </span>
        </Button>

        <div className="mr-1 hidden items-center gap-2 rounded-lg border border-border px-2 py-1.5 sm:flex">
          <span className="grid size-6 place-items-center rounded-full bg-primary/15 text-[10px] font-bold text-primary">
            مد
          </span>
          <span className="leading-tight">
            <span className="block text-[11px] font-medium text-foreground">مدیر برنامه‌ریزی</span>
            <span className="block text-[10px] text-muted-foreground">نقش: Production Planner</span>
          </span>
        </div>
      </div>
    </header>
  );
}
