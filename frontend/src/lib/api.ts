export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function readError(response: Response): Promise<never> {
  let detail = `درخواست با خطای ${response.status} ناموفق بود.`;
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body?.detail === "string" && body.detail) {
      detail = body.detail;
    } else if (Array.isArray(body?.detail)) {
      detail = body.detail
        .map((item) => {
          const entry = item as { loc?: unknown[]; msg?: string };
          const location = (entry.loc ?? []).filter((part) => part !== "body").join(".");
          return location ? `${location}: ${entry.msg ?? ""}` : (entry.msg ?? "");
        })
        .join("؛ ");
    }
  } catch {
    /* پاسخ غیر JSON */
  }
  throw new ApiError(detail, response.status);
}

function buildUrl(path: string, params?: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const query = search.toString();
  return `/api/v1${path}${query ? `?${query}` : ""}`;
}

/**
 * تمام درخواست‌ها به مسیر نسبی /api/v1 می‌روند:
 * در توسعه، Next.js آن را به بک‌اند پروکسی می‌کند و در استقرار، Nginx.
 */
export async function apiGet<T>(
  path: string,
  params?: Record<string, string | number | undefined | null>,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(buildUrl(path, params), {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
  } catch {
    throw new ApiError("ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.", 0);
  }

  if (!response.ok) await readError(response);
  return (await response.json()) as T;
}

export async function apiSend<T>(
  method: "POST" | "PATCH" | "DELETE",
  path: string,
  body?: unknown,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(buildUrl(path), {
      method,
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    throw new ApiError("ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.", 0);
  }

  if (!response.ok) await readError(response);
  return (await response.json()) as T;
}

export async function apiUpload<T>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);

  let response: Response;
  try {
    response = await fetch(buildUrl(path), {
      method: "POST",
      headers: { Accept: "application/json" },
      body: form,
      cache: "no-store",
    });
  } catch {
    throw new ApiError("ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.", 0);
  }

  if (!response.ok) await readError(response);
  return (await response.json()) as T;
}

/** دریافت فایل (قالب اکسل) و ذخیره در سیستم کاربر. */
export async function apiDownload(
  path: string,
  fallbackName: string,
  params?: Record<string, string | number | undefined | null>,
): Promise<void> {
  let response: Response;
  try {
    response = await fetch(buildUrl(path, params), { cache: "no-store" });
  } catch {
    throw new ApiError("ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.", 0);
  }
  if (!response.ok) await readError(response);

  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/.exec(disposition);
  const name = match?.[1] ?? fallbackName;

  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
