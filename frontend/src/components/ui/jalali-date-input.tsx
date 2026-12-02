"use client";

import { CalendarDays, ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  formatJalaliNumeric,
  isoToJalali,
  JALALI_MONTHS,
  JALALI_WEEKDAYS,
  jalaliFirstWeekday,
  jalaliMonthLength,
  jalaliToIso,
  parseJalaliInput,
  toPersianDigits,
  todayIso,
  todayJalali,
} from "@/lib/jalali";
import { cn } from "@/lib/utils";

interface JalaliDateInputProps {
  /** مقدار میلادی ISO (YYYY-MM-DD) — همان شکل ذخیره‌شده در دیتابیس. */
  value: string;
  onChange: (iso: string) => void;
  label?: string;
  className?: string;
}

const MIN_YEAR = 1300;
const MAX_YEAR = 1500;

export function JalaliDateInput({ value, onChange, label, className }: JalaliDateInputProps) {
  const selected = useMemo(() => isoToJalali(value), [value]);
  const [draft, setDraft] = useState(() => formatJalaliNumeric(value));
  const [invalid, setInvalid] = useState(false);
  const [open, setOpen] = useState(false);
  const [view, setView] = useState(() => {
    const base = isoToJalali(value) ?? todayJalali();
    return { jy: base.jy, jm: base.jm };
  });
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setDraft(formatJalaliNumeric(value));
    setInvalid(false);
  }, [value]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const commitDraft = (raw: string) => {
    setDraft(raw);
    const parsed = parseJalaliInput(raw);
    if (!parsed) {
      setInvalid(raw.trim().length > 0);
      return;
    }
    setInvalid(false);
    onChange(jalaliToIso(parsed.jy, parsed.jm, parsed.jd));
    setView({ jy: parsed.jy, jm: parsed.jm });
  };

  const openCalendar = () => {
    const base = isoToJalali(value) ?? todayJalali();
    setView({ jy: base.jy, jm: base.jm });
    setOpen(true);
  };

  const shiftMonth = useCallback((delta: number) => {
    setView((current) => {
      let month = current.jm + delta;
      let year = current.jy;
      while (month > 12) {
        month -= 12;
        year += 1;
      }
      while (month < 1) {
        month += 12;
        year -= 1;
      }
      if (year < MIN_YEAR || year > MAX_YEAR) return current;
      return { jy: year, jm: month };
    });
  }, []);

  const shiftYear = useCallback((delta: number) => {
    setView((current) => {
      const year = current.jy + delta;
      if (year < MIN_YEAR || year > MAX_YEAR) return current;
      return { ...current, jy: year };
    });
  }, []);

  const monthLength = jalaliMonthLength(view.jy, view.jm);
  const leadingBlanks = jalaliFirstWeekday(view.jy, view.jm);
  const today = todayJalali();

  const selectDay = (day: number) => {
    onChange(jalaliToIso(view.jy, view.jm, day));
    setOpen(false);
  };

  const selectToday = () => {
    onChange(todayIso());
    setOpen(false);
  };

  return (
    <div className={cn("relative", className)} ref={containerRef}>
      {label ? <span className="mb-1 block text-[10px] text-muted-foreground">{label}</span> : null}

      <div className="relative">
        <input
          value={draft}
          onChange={(event) => commitDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === "Escape") setOpen(false);
          }}
          inputMode="numeric"
          dir="ltr"
          placeholder="۱۴۰۵/۰۹/۰۹"
          aria-label={label ?? "تاریخ شمسی"}
          aria-invalid={invalid}
          className={cn(
            "num h-9 w-full rounded-lg border bg-surface pe-2 ps-8 text-xs text-foreground",
            "placeholder:text-muted-foreground/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40",
            invalid ? "border-danger focus-visible:ring-danger/40" : "border-border",
          )}
        />
        <button
          type="button"
          onClick={() => (open ? setOpen(false) : openCalendar())}
          aria-label="انتخاب تاریخ از تقویم شمسی"
          className="absolute start-1.5 top-1/2 grid size-6 -translate-y-1/2 place-items-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
        >
          <CalendarDays className="size-3.5" />
        </button>
      </div>

      {invalid ? (
        <p className="mt-1 text-[10px] text-danger">تاریخ شمسی معتبر نیست؛ نمونه: ۱۴۰۵/۰۹/۰۹</p>
      ) : null}

      {open ? (
        <div
          className="absolute end-0 top-full z-40 mt-1 w-[264px] rounded-xl border border-border bg-card p-2.5 shadow-xl"
          role="dialog"
          aria-label="تقویم شمسی"
        >
          <div className="mb-2 flex items-center justify-between">
            <div className="flex items-center gap-0.5">
              <button
                type="button"
                onClick={() => shiftYear(-1)}
                aria-label="سال قبل"
                className="grid size-6 place-items-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <ChevronsRight className="size-3.5" />
              </button>
              <button
                type="button"
                onClick={() => shiftMonth(-1)}
                aria-label="ماه قبل"
                className="grid size-6 place-items-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <ChevronRight className="size-3.5" />
              </button>
            </div>

            <span className="num text-xs font-semibold text-foreground">
              {JALALI_MONTHS[view.jm - 1]} {toPersianDigits(view.jy)}
            </span>

            <div className="flex items-center gap-0.5">
              <button
                type="button"
                onClick={() => shiftMonth(1)}
                aria-label="ماه بعد"
                className="grid size-6 place-items-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <ChevronLeft className="size-3.5" />
              </button>
              <button
                type="button"
                onClick={() => shiftYear(1)}
                aria-label="سال بعد"
                className="grid size-6 place-items-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <ChevronsLeft className="size-3.5" />
              </button>
            </div>
          </div>

          <div className="grid grid-cols-7 gap-0.5 text-center">
            {JALALI_WEEKDAYS.map((weekday, index) => (
              <span
                key={weekday}
                className={cn(
                  "py-0.5 text-[10px]",
                  index === 6 ? "text-danger/70" : "text-muted-foreground",
                )}
              >
                {weekday}
              </span>
            ))}

            {Array.from({ length: leadingBlanks }).map((_, index) => (
              <span key={`blank-${index}`} />
            ))}

            {Array.from({ length: monthLength }).map((_, index) => {
              const day = index + 1;
              const isSelected =
                selected?.jy === view.jy && selected?.jm === view.jm && selected?.jd === day;
              const isToday = today.jy === view.jy && today.jm === view.jm && today.jd === day;

              return (
                <button
                  key={day}
                  type="button"
                  onClick={() => selectDay(day)}
                  className={cn(
                    "num grid size-7 place-items-center rounded-md text-[11px] transition-colors",
                    isSelected
                      ? "bg-primary font-bold text-primary-foreground"
                      : isToday
                        ? "border border-primary/50 text-primary hover:bg-primary/10"
                        : "text-foreground hover:bg-muted",
                  )}
                >
                  {toPersianDigits(day)}
                </button>
              );
            })}
          </div>

          <div className="mt-2 flex items-center justify-between border-t border-border pt-2">
            <button
              type="button"
              onClick={selectToday}
              className="rounded-md px-2 py-1 text-[10px] font-medium text-primary hover:bg-primary/10"
            >
              امروز
            </button>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="rounded-md px-2 py-1 text-[10px] text-muted-foreground hover:bg-muted"
            >
              بستن
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
