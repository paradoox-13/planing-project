"use client";

import { Database, Loader2, TriangleAlert, Trash2 } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Modal } from "@/components/ui/modal";
import {
  useLoadSampleData,
  usePurgeSampleData,
  useSystemMode,
} from "@/features/base-data/hooks";
import { ApiError } from "@/lib/api";
import { formatNumber } from "@/lib/format";

const SOURCE_LABELS: Record<string, string> = {
  empty: "پایگاه داده خالی",
  sample: "داده نمونه",
  live: "داده واقعی",
  mixed: "داده نمونه و واقعی",
};

export function SampleDataPanel() {
  const mode = useSystemMode();
  const load = useLoadSampleData();
  const purge = usePurgeSampleData();
  const [confirm, setConfirm] = useState<"load" | "purge" | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const data = mode.data;
  const busy = load.isPending || purge.isPending;

  const run = async (action: "load" | "purge") => {
    setError(null);
    setMessage(null);
    try {
      if (action === "load") {
        const result = await load.mutateAsync();
        setMessage(`داده نمونه با موفقیت بارگذاری شد (${formatNumber(result.total_rows)} ردیف).`);
      } else {
        const result = await purge.mutateAsync();
        setMessage(
          `داده نمونه پاک شد (${formatNumber(result.removed_rows)} ردیف). پایگاه داده خالی است و آماده ورود داده واقعی است.`,
        );
      }
      setConfirm(null);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "عملیات انجام نشد.");
      setConfirm(null);
    }
  };

  return (
    <Card>
      <CardHeader
        title="حالت داده: نمونه یا واقعی"
        description="داده نمونه و داده واقعی با هم مخلوط نمی‌شوند؛ هر بار یکی از دو حالت را انتخاب کنید."
        icon={Database}
        action={
          data ? (
            <Badge tone={data.data_source === "empty" ? "warning" : "info"} dot>
              {SOURCE_LABELS[data.data_source] ?? data.data_source}
            </Badge>
          ) : null
        }
      />
      <CardBody className="space-y-3">
        {mode.isLoading ? (
          <p className="text-xs text-muted-foreground">در حال بررسی وضعیت داده…</p>
        ) : data ? (
          <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
            <div className="rounded-lg bg-muted/60 px-3 py-2">
              <p className="text-[10px] text-muted-foreground">رکورد نمونه</p>
              <p className="mt-0.5 font-semibold text-foreground">
                {formatNumber(data.sample_rows)}
              </p>
            </div>
            <div className="rounded-lg bg-muted/60 px-3 py-2">
              <p className="text-[10px] text-muted-foreground">رکورد واقعی</p>
              <p className="mt-0.5 font-semibold text-foreground">
                {formatNumber(data.real_rows)}
              </p>
            </div>
            <div className="rounded-lg bg-muted/60 px-3 py-2">
              <p className="text-[10px] text-muted-foreground">محیط اجرا</p>
              <p className="mt-0.5 font-semibold text-foreground">{data.app_env}</p>
            </div>
            <div className="rounded-lg bg-muted/60 px-3 py-2">
              <p className="text-[10px] text-muted-foreground">اجازه داده نمونه</p>
              <p className="mt-0.5 font-semibold text-foreground">
                {data.sample_data_allowed ? "فعال" : "غیرفعال"}
              </p>
            </div>
          </div>
        ) : (
          <p className="text-xs text-muted-foreground">وضعیت داده دریافت نشد.</p>
        )}

        {message ? (
          <p className="rounded-lg border border-success/30 bg-success/10 px-3 py-2 text-xs text-success">
            {message}
          </p>
        ) : null}
        {error ? (
          <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
            {error}
          </p>
        ) : null}

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            size="sm"
            disabled={busy || !data?.sample_data_allowed || (data?.real_rows ?? 0) > 0}
            onClick={() => setConfirm("load")}
          >
            {load.isPending ? <Loader2 className="size-3.5 animate-spin" /> : <Database className="size-3.5" />}
            بارگذاری داده نمونه
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={busy || !data?.sample_data_allowed || (data?.sample_rows ?? 0) === 0}
            onClick={() => setConfirm("purge")}
          >
            {purge.isPending ? <Loader2 className="size-3.5 animate-spin" /> : <Trash2 className="size-3.5" />}
            پاک‌سازی نمونه و شروع داده واقعی
          </Button>
          {(data?.real_rows ?? 0) > 0 ? (
            <span className="flex items-center gap-1 text-[11px] text-warning">
              <TriangleAlert className="size-3.5" />
              داده واقعی ثبت شده است؛ برای جلوگیری از حذف، بارگذاری نمونه غیرفعال شد.
            </span>
          ) : null}
        </div>

        <p className="text-[11px] leading-5 text-muted-foreground">
          «داده واقعی» یعنی پایگاه داده خالی و ورود اطلاعات از همین صفحه‌ها یا فایل اکسل. برای
          ارائه با داده نمونه، «بارگذاری داده نمونه» را بزنید؛ همه رکوردها با پرچم نمونه ذخیره
          می‌شوند و داشبورد برچسب «داده نمونه» نشان می‌دهد.
        </p>
      </CardBody>

      <Modal
        open={confirm !== null}
        title={confirm === "load" ? "بارگذاری داده نمونه" : "پاک‌سازی داده نمونه"}
        description={
          confirm === "load"
            ? "همه داده‌های موجود پاک و مجموعه کامل داده نمونه درج می‌شود."
            : "همه رکوردها پاک می‌شوند و پایگاه داده خالی می‌ماند تا داده واقعی وارد کنید."
        }
        onClose={() => setConfirm(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirm(null)} disabled={busy}>
              انصراف
            </Button>
            <Button
              variant="primary"
              disabled={busy}
              onClick={() => void run(confirm === "load" ? "load" : "purge")}
            >
              {busy ? <Loader2 className="size-3.5 animate-spin" /> : null}
              تأیید و اجرا
            </Button>
          </>
        }
      >
        <p className="text-xs text-foreground">
          این عملیات قابل بازگشت نیست. اگر داده واقعی ثبت شده باشد، سرور انجام آن را رد می‌کند.
        </p>
      </Modal>
    </Card>
  );
}
