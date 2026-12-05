import type { Metadata } from "next";

import { PlanningView } from "@/components/planning/planning-view";

export const metadata: Metadata = {
  title: "برنامه‌ریزی تولید | سامانه برنامه‌ریزی تولید",
};

export default function PlanningPage() {
  return <PlanningView />;
}
