import {
  AlertTriangle,
  ArrowLeftRight,
  ArrowUpFromLine,
  BarChart3,
  CalendarDays,
  CalendarRange,
  CircleGauge,
  ClipboardCheck,
  ClipboardList,
  Factory,
  GitBranch,
  Layers,
  LayoutDashboard,
  Package,
  PackageSearch,
  PlayCircle,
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
      { label: "محصولات", icon: Package, disabled: true },
      { label: "سفارشات تولید", icon: ClipboardList, disabled: true },
      { label: "خطوط تولید", icon: Layers, disabled: true },
      { label: "پرس‌ها و ماشین‌آلات", icon: Factory, disabled: true },
      { label: "قالب‌ها", icon: PackageSearch, disabled: true },
      { label: "کامپاند و مواد اولیه", icon: SlidersHorizontal, disabled: true },
      { label: "روابط پرس و قالب", icon: ArrowLeftRight, disabled: true },
      { label: "روابط قطعات ورودی", icon: GitBranch, disabled: true },
      { label: "مسیر تولید محصولات", icon: GitBranch, disabled: true },
      { label: "ماتریس تعویض", icon: Timer, disabled: true },
      { label: "محل‌های نگهداری", icon: Warehouse, disabled: true },
    ],
  },
  {
    title: "موجودی",
    items: [
      { label: "موجودی لحظه‌ای", icon: Scale, disabled: true },
      { label: "گردش و انتقال مواد", icon: ArrowUpFromLine, disabled: true },
      { label: "موجودی در جریان تولید", icon: CircleGauge, disabled: true },
    ],
  },
  {
    title: "برنامه‌ریزی",
    items: [
      { label: "برنامه‌ریزی کل کارخانه", icon: CalendarRange, disabled: true },
      { label: "برنامه‌ریزی خط انتخابی", icon: CalendarDays, disabled: true },
      { label: "گانت برنامه تولید", icon: BarChart3, disabled: true },
      { label: "مقایسه نسخه‌ها", icon: GitBranch, disabled: true },
    ],
  },
  {
    title: "اجرای تولید",
    items: [
      { label: "برنامه ابلاغ‌شده", icon: PlayCircle, disabled: true },
      { label: "ثبت تولید و ضایعات", icon: ClipboardCheck, disabled: true },
    ],
  },
  {
    title: "ماشین‌آلات و نیروی انسانی",
    items: [
      { label: "وضعیت تجهیزات", icon: Wrench, disabled: true },
      { label: "تعمیرات و توقفات", icon: AlertTriangle, disabled: true },
      { label: "شیفت‌ها و اپراتورها", icon: Users, disabled: true },
    ],
  },
  {
    title: "گزارش‌ها و تنظیمات",
    items: [
      { label: "گزارش‌های مدیریتی", icon: BarChart3, disabled: true },
      { label: "کاربران و دسترسی‌ها", icon: UserCog, disabled: true },
      { label: "تنظیمات سیستم", icon: Settings, disabled: true },
    ],
  },
];
