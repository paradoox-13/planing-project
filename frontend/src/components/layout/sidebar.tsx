"use client";

import { Activity, Factory, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { NAV_GROUPS } from "@/lib/navigation";
import { cn } from "@/lib/utils";

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const pathname = usePathname();

  return (
    <>
      {open ? (
        <button
          type="button"
          aria-label="بستن منو"
          onClick={onClose}
          className="fixed inset-0 z-30 bg-slate-950/40 backdrop-blur-sm lg:hidden"
        />
      ) : null}

      <aside
        className={cn(
          "fixed inset-y-0 right-0 z-40 flex w-[272px] flex-col border-l border-border bg-surface transition-transform duration-200",
          "lg:translate-x-0",
          open ? "translate-x-0" : "translate-x-full",
        )}
      >
        <div className="flex h-16 items-center justify-between gap-2 border-b border-border px-4">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <span className="grid size-9 place-items-center rounded-xl bg-primary text-primary-foreground">
              <Factory className="size-5" />
            </span>
            <span className="leading-tight">
              <span className="block text-sm font-bold text-foreground">برنامه‌ریزی تولید</span>
              <span className="block text-[11px] text-muted-foreground">کارخانه قطعات خودرو</span>
            </span>
          </Link>
          <button
            type="button"
            onClick={onClose}
            className="grid size-8 place-items-center rounded-lg text-muted-foreground hover:bg-muted lg:hidden"
            aria-label="بستن منو"
          >
            <X className="size-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <p className="px-2 pb-1.5 text-[10px] font-semibold tracking-wide text-muted-foreground/80">
                {group.title}
              </p>
              <ul className="space-y-0.5">
                {group.items.map((item) => {
                  const active = item.href ? pathname === item.href : false;
                  const Icon = item.icon;

                  if (item.disabled || !item.href) {
                    return (
                      <li key={item.label}>
                        <span
                          title="در فازهای بعدی فعال می‌شود"
                          className="flex cursor-not-allowed items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-xs text-muted-foreground/70"
                        >
                          <span className="flex items-center gap-2">
                            <Icon className="size-4 shrink-0 opacity-70" />
                            {item.label}
                          </span>
                          <span className="rounded border border-border px-1 py-0 text-[9px] text-muted-foreground/70">
                            بعداً
                          </span>
                        </span>
                      </li>
                    );
                  }

                  return (
                    <li key={item.label}>
                      <Link
                        href={item.href}
                        onClick={onClose}
                        className={cn(
                          "flex items-center gap-2 rounded-lg px-2 py-1.5 text-xs font-medium transition-colors",
                          active
                            ? "bg-primary/10 text-primary"
                            : "text-muted-foreground hover:bg-muted hover:text-foreground",
                        )}
                      >
                        <Icon className="size-4 shrink-0" />
                        {item.label}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        <div className="border-t border-border p-3">
          <div className="flex items-center gap-2 rounded-lg bg-muted px-2.5 py-2">
            <Activity className="size-4 text-success" />
            <div className="leading-tight">
              <p className="text-[11px] font-medium text-foreground">وضعیت سامانه</p>
              <p className="text-[10px] text-muted-foreground">فاز ۲ و ۳ — اطلاعات پایه و موجودی</p>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
