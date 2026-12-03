import type { Metadata } from "next";

import { TransactionsPage } from "@/components/inventory/transactions-page";

export const metadata: Metadata = {
  title: "گردش و انتقال مواد | سامانه برنامه‌ریزی تولید",
};

export default function InventoryTransactionsPage() {
  return <TransactionsPage />;
}
