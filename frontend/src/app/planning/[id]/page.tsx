import type { Metadata } from "next";

import { PlanDetailView } from "@/components/planning/plan-detail-view";

export const metadata: Metadata = {
  title: "جزئیات برنامه | سامانه برنامه‌ریزی تولید",
};

export default async function PlanPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <PlanDetailView planId={id} />;
}
