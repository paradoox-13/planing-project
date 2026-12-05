import {
  AlertTriangle,
  ArrowLeftRight,
  ArrowUpFromLine,
  BarChart3,
  Boxes,
  CalendarDays,
  CalendarRange,
  CircleGauge,
  ClipboardCheck,
  ClipboardList,
  Factory,
  FileSpreadsheet,
  GitBranch,
  Layers,
  LayoutDashboard,
  LayoutList,
  Package,
  PackageSearch,
  Scale,
  Settings,
  SlidersHorizontal,
  Timer,
  UserCog,
  Users,
  Warehouse,
  Wrench,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export interface NavItem {
  label: string;
  href?: string;
  icon: LucideIcon;
  disabled?: boolean;
}

export interface NavGroup {
  title: string;
  items: NavItem[];
}

/** ساختار منوی سند نیازمندی‌ها؛ فعال‌سازی هر آیتم با تکمیل فاز مربوطه انجام می‌شود. */
export const NAV_GROUPS: NavGroup[] = [
  {
    title: "پایش",
    items: [{ label: "داشبورد مدیریتی", href: "/dashboard", icon: LayoutDashboard }],
  },
  {
    title: "اطلاعات پایه",
    items: [
      { label: "فهرست اطلاعات پایه", href: "/base-data", icon: LayoutList },
      { label: "محصولات", href: "/base-data/products", icon: Package },
      { label: "سفارشات تولید", href: "/base-data/orders", icon: ClipboardList },
      { label: "خطوط تولید", href: "/base-data/lines", icon: Layers },
      { label: "پرس‌ها و ماشین‌آلات", href: "/base-data/machines", icon: Factory },
      { label: "قالب‌ها", href: "/base-data/molds", icon: PackageSearch },
      { label: "کامپاند و مواد اولیه", href: "/base-data/compounds", icon: SlidersHorizontal },
      { label: "مراحل تولید", href: "/base-data/stages", icon: Boxes },
      { label: "روابط پرس و قالب", href: "/base-data/compatibilities", icon: ArrowLeftRight },
      { label: "قابلیت‌های تولید", href: "/base-data/capabilities", icon: BarChart3 },
      { label: "مسیر تولید محصولات", href: "/base-data/routes", icon: GitBranch },
      { label: "عملیات مسیر", href: "/base-data/route-operations", icon: GitBranch },
      { label: "روابط قطعات ورودی", href: "/base-data/inputs", icon: GitBranch },
      { label: "محل‌های نگهداری", href: "/base-data/locations", icon: Warehouse },
      { label: "شیفت‌ها", href: "/base-data/shifts", icon: Users },
      {
        label: "ظرفیت نیروی انسانی",
        href: "/base-data/operator-availability",
        icon: UserCog,
      },
      { label: "تعمیرات و توقفات", href: "/base-data/maintenance", icon: AlertTriangle },
      { label: "ماتریس تعویض", href: "/base-data/setup-matrix", icon: Timer },
      { label: "ورود داده از اکسل", href: "/imports", icon: FileSpreadsheet },
    ],
  },
  {
    title: "موجودی",
    items: [
      { label: "موجودی لحظه‌ای", href: "/inventory", icon: Scale },
      { label: "گردش و انتقال مواد", href: "/inventory/transactions", icon: ArrowUpFromLine },
      { label: "موجودی در جریان تولید", href: "/inventory/wip", icon: CircleGauge },
    ],
  },
  {
    title: "برنامه‌ریزی",
    items: [
      { label: "برنامه‌ریزی کل کارخانه", href: "/planning", icon: CalendarRange },
      { label: "برنامه‌ریزی خط انتخابی", icon: CalendarDays, disabled: true },
      { label: "گانت برنامه تولید", icon: BarChart3, disabled: true },
      { label: "مقایسه نسخه‌ها", icon: GitBranch, disabled: true },
    ],
  },
  {
    title: "اجرای تولید",
    items: [
      { label: "ثبت تولید و ضایعات", href: "/execution", icon: ClipboardCheck },
    ],
  },
  {
    title: "ماشین‌آلات و نیروی انسانی",
    items: [
      { label: "ظرفیت واقعی تولید", href: "/capacity", icon: CircleGauge },
      { label: "وضعیت تجهیزات", href: "/base-data/machines", icon: Wrench },
      {
        label: "شیفت‌ها و اپراتورها",
        href: "/base-data/operator-availability",
        icon: Users,
      },
    ],
  },
  {
    title: "گزارش‌ها و تنظیمات",
    items: [
      { label: "گزارش‌های مدیریتی", href: "/reports", icon: BarChart3 },
      { label: "کاربران و دسترسی‌ها", icon: UserCog, disabled: true },
      { label: "تنظیمات سیستم", icon: Settings, disabled: true },
    ],
  },
];

/** طولانی‌ترین مسیر منطبق، تا زیرمسیرها عنوان درست بگیرند. */
export function matchNavItem(pathname: string): { group: string; title: string } | null {
  let best: { group: string; title: string; length: number } | null = null;
  for (const group of NAV_GROUPS) {
    for (const item of group.items) {
      if (!item.href) continue;
      const matches = pathname === item.href || pathname.startsWith(`${item.href}/`);
      if (matches && (best === null || item.href.length > best.length)) {
        best = { group: group.title, title: item.label, length: item.href.length };
      }
    }
  }
  return best ? { group: best.group, title: best.title } : null;
}
