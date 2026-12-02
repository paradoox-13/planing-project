export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/**
 * تمام درخواست‌ها به مسیر نسبی /api/v1 می‌روند:
 * در توسعه، Next.js آن را به بک‌اند پروکسی می‌کند و در استقرار، Nginx.
 */
export async function apiGet<T>(
  path: string,
  params?: Record<string, string | undefined | null>,
): Promise<T> {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined && value !== null && value !== "") search.set(key, value);
  }
  const query = search.toString();
  const url = `/api/v1${path}${query ? `?${query}` : ""}`;

  let response: Response;
  try {
    response = await fetch(url, { headers: { Accept: "application/json" }, cache: "no-store" });
  } catch {
    throw new ApiError("ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.", 0);
  }

  if (!response.ok) {
    let detail = `درخواست با خطای ${response.status} ناموفق بود.`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      /* پاسخ غیر JSON */
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}
