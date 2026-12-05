import type { Metadata } from "next";

import { ExecutionView } from "@/components/execution/execution-view";

export const metadata: Metadata = {
  title: "اجرای تولید | سامانه برنامه‌ریزی تولید",
};

export default function ExecutionPage() {
  return <ExecutionView />;
}
