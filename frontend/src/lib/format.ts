import {
  gregorianToJalali,
  isoToJalali,
  JALALI_MONTHS,
  toPersianDigits,
} from "./jalali";

const integerFormatter = new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 0 });
const decimalFormatter = new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 1 });
const compactFormatter = new Intl.NumberFormat("fa-IR", {
  notation: "compact",
  maximumFractionDigits: 1,
});

export function formatNumber(value: number | null | undefined, fractionDigits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return fractionDigits > 0 ? decimalFormatter.format(value) : integerFormatter.format(value);
}

export function formatCompact(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return compactFormatter.format(value);
}

export function formatPercent(value: number | null | undefined, fractionDigits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${new Intl.NumberFormat("fa-IR", {
    maximumFractionDigits: fractionDigits,
  }).format(value)}٪`;
}

/**
 * نمایش تاریخ شمسی. ورودی همیشه میلادی ISO است (همان چیزی که در دیتابیس ذخیره می‌شود)
 * و تبدیل با محاسبات تقویم جلالی انجام می‌شود؛ بنابراین وابسته به منطقه زمانی مرورگر نیست.
 */
export function formatJalali(
  iso: string | null | undefined,
  style: "short" | "long" = "short",
): string {
  const parts = isoToJalali(iso);
  if (!parts) return "—";

  const day = toPersianDigits(String(parts.jd).padStart(2, "0"));
  const month = JALALI_MONTHS[parts.jm - 1];
  return style === "long" ? `${day} ${month} ${toPersianDigits(parts.jy)}` : `${day} ${month}`;
}

/** تاریخ و ساعت شمسی برای زمان‌های دقیق (مثل زمان وقوع هشدار). */
export function formatJalaliDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";

  const parts = gregorianToJalali(date.getFullYear(), date.getMonth() + 1, date.getDate());
  const time = `${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;

  return `${toPersianDigits(parts.jd)} ${JALALI_MONTHS[parts.jm - 1]} ${toPersianDigits(parts.jy)} — ${toPersianDigits(time)}`;
}

/** تاریخ محلی (نه UTC) به‌صورت ISO؛ مبنا برای پارامترهای API. */
export function toIsoDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function daysAgo(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() - days);
  return toIsoDate(date);
}

export const PRIORITY_LABELS: Record<string, string> = {
  normal: "عادی",
  important: "مهم",
  urgent: "فوری",
};

export const ORDER_STATUS_LABELS: Record<string, string> = {
  active: "فعال",
  completed: "تکمیل‌شده",
  cancelled: "لغوشده",
};

export const MACHINE_STATUS_LABELS: Record<string, string> = {
  ready: "آماده به کار",
  running: "در حال تولید",
  reserved: "رزرو شده",
  broken: "خراب",
  repairing: "در تعمیر",
  scheduled_service: "سرویس دوره‌ای",
  out_of_service: "خارج از سرویس",
  inactive: "غیرفعال",
};

export const SHIFT_LABELS: Record<string, string> = {
  morning: "شیفت صبح (۸ ساعته)",
  evening: "شیفت عصر (۸ ساعته)",
  night: "شیفت شب (۸ ساعته)",
  "12h-a": "شیفت ۱۲ ساعته اول",
  "12h-b": "شیفت ۱۲ ساعته دوم",
};

export const SEVERITY_LABELS: Record<string, string> = {
  critical: "بحرانی",
  warning: "هشدار",
  info: "اطلاع",
  success: "موفق",
};
