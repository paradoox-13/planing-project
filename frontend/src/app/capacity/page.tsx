import type { Metadata } from "next";

import { CapacityView } from "@/components/capacity/capacity-view";

export const metadata: Metadata = {
  title: "ظرفیت واقعی | سامانه برنامه‌ریزی تولید",
};

export default function CapacityPage() {
  return <CapacityView />;
}
