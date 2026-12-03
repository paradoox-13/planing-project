import type { Metadata } from "next";

import { WipView } from "@/components/inventory/wip-view";

export const metadata: Metadata = {
  title: "موجودی در جریان تولید | سامانه برنامه‌ریزی تولید",
};

export default function InventoryWipPage() {
  return <WipView />;
}
