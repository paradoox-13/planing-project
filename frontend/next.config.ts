import type { NextConfig } from "next";

const backendInternalUrl = process.env.BACKEND_INTERNAL_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  reactStrictMode: true,
  // مرورگر فقط با Origin همین برنامه کار می‌کند؛ درخواست API سمت سرور Next پروکسی می‌شود.
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backendInternalUrl}/api/v1/:path*`,
      },
    ];
  },
  allowedDevOrigins: ["*.agent37.app", "localhost", "127.0.0.1"],
};

export default nextConfig;
