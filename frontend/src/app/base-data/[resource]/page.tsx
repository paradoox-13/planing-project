import type { Metadata } from "next";

import { ResourcePage } from "@/components/base-data/resource-page";

export const metadata: Metadata = {
  title: "اطلاعات پایه | سامانه برنامه‌ریزی تولید",
};

export default async function BaseDataResourcePage({
  params,
}: {
  params: Promise<{ resource: string }>;
}) {
  const { resource } = await params;
  return <ResourcePage resource={resource} showRouteGraph={resource === "routes"} />;
}
