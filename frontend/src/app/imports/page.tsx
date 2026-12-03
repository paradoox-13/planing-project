import type { Metadata } from "next";

import { ImportView } from "@/components/base-data/import-view";

export const metadata: Metadata = {
  title: "ورود داده و راه‌اندازی | سامانه برنامه‌ریزی تولید",
};

export default function ImportsPage() {
  return <ImportView />;
}
