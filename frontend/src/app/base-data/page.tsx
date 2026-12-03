import type { Metadata } from "next";

import { BaseDataIndex } from "@/components/base-data/base-data-index";

export const metadata: Metadata = {
  title: "اطلاعات پایه | سامانه برنامه‌ریزی تولید",
};

export default function BaseDataPage() {
  return <BaseDataIndex />;
}
