import type { Metadata } from "next";

import { InventoryView } from "@/components/inventory/inventory-view";

export const metadata: Metadata = {
  title: "موجودی و انبارها | سامانه برنامه‌ریزی تولید",
};

export default function InventoryPage() {
  return <InventoryView />;
}
