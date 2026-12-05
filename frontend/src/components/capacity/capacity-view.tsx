"use client";

import { CircleGauge, Loader2, Scale, Sparkles, Wrench } from "lucide-react";
import { useState } from "react";

import { PeriodPicker, isoShift, isoToday } from "@/components/planning/period-picker";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { useOptions } from "@/features/base-data/hooks";
import { useActualCapacity, useCapacityScenario, useLineBalance } from "@/features/planning/hooks";
import { formatNumber, formatPercent } from "@/lib/format";

const CELL_INPUT =
  "h-8 min-w-[140px] rounded-lg border border-border bg-surface px-2 text-xs text-foreground outline-none focus:border-primary/60";

export function CapacityView() {
  const [period, setPeriod] = useState({ start: isoToday(), end: isoShift(6) });
  const [lineId, setLineId] = useState("");
  const lines = useOptions("lines");
  const capacity = useActualCapacity({
    start: period.start,
    end: period.end,
    lineId: lineId || undefined,
  });
  const scenario = useCapacityScenario();
  const balance = useLineBalance();
  const [extraHours, setExtraHours] = useState(0);
  const [headcount, setHeadcount] = useState(1);
  const [downtime, setDowntime] = useState(1);
  const [efficiency, setEfficiency] = useState(1);

  const data = capacity.data;
  const scenarioData = scenario.data;
  const balanceData = balance.data;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-foreground">ظرفیت واقعی تولید</h1>
          <p className="mt-1 max-w-3xl text-xs text-muted-foreground">
            ظرفیت هر دستگاه و هر محصول بر پایه شیفت‌های فعال، تقویم کاری، توقفات تعمیرات و حضور
            واقعی اپراتورها؛ سپس تبدیل به قطعه با حفره، زمان سیکل، ضریب عملکرد و راندمان هر قابلیت.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <PeriodPicker start={period.start} end={period.end} onChange={setPeriod} />
          <select
            className={CELL_INPUT}
            value={lineId}
            onChange={(event) => setLineId(event.target.value)}
          >
            <option value="">همه خطوط</option>
            {(lines.data?.items ?? []).map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {capacity.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-16 text-xs text-muted-foreground">
          <Loader2 className="size-4 animate-spin" /> در حال محاسبه ظرفیت…
        </div>
      ) : capacity.error ? (
        <EmptyState
          title="محاسبه ظرفیت ناموفق بود"
          description="پیش از محاسبه، حداقل یک شیفت فعال و یک قابلیت تولید ثبت کنید."
        />
      ) : !data ? null : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
            {[
              {
                label: "ساعت ظرفیت قابل استفاده",
                value: formatNumber(data.summary.available_hours, 1),
              },
              {
                label: "دستگاه‌های قابل استفاده",
                value: `${formatNumber(data.summary.usable_machines)} از ${formatNumber(
                  data.summary.machines,
                )}`,
              },
              {
                label: "ساعت توقف تعمیرات",
                value: formatNumber(data.summary.maintenance_hours, 1),
              },
              {
                label: "روز کاری / شیفت",
                value: `${formatNumber(data.period.working_days)} / ${formatNumber(
                  data.period.shift_count,
                )}`,
              },
              { label: "محصولات دارای ظرفیت", value: formatNumber(data.summary.products) },
            ].map((item) => (
              <article
                key={item.label}
                className="rounded-xl border border-border bg-card p-3.5 surface-shadow"
              >
                <p className="text-[11px] text-muted-foreground">{item.label}</p>
                <p className="mt-1.5 text-lg font-bold text-foreground">{item.value}</p>
              </article>
            ))}
          </div>

          {data.summary.notes.length ? (
            <div className="rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] leading-5 text-warning">
              {data.summary.notes.map((note) => (
                <p key={note}>• {note}</p>
              ))}
            </div>
          ) : null}

          <Card>
            <CardHeader
              title="ظرفیت هر دستگاه"
              description={`بازه ${data.period.start} تا ${data.period.end} — جمع زمان شیفت‌ها ${formatNumber(
                data.parameters.shift_minutes_total,
              )} دقیقه`}
              icon={CircleGauge}
            />
            <CardBody className="p-0">
              {data.machines.length === 0 ? (
                <div className="p-4">
                  <EmptyState title="دستگاهی برای این بازه یافت نشد" />
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-right text-xs">
                    <thead>
                      <tr className="border-b border-border bg-muted/40 text-[11px] text-muted-foreground">
                        <th className="whitespace-nowrap px-3 py-2 font-medium">دستگاه</th>
                        <th className="whitespace-nowrap px-3 py-2 font-medium">خط</th>
                        <th className="whitespace-nowrap px-3 py-2 font-medium">وضعیت</th>
                        <th className="whitespace-nowrap px-3 py-2 font-medium">شیفت</th>
                        <th className="whitespace-nowrap px-3 py-2 font-medium">تعمیرات (دقیقه)</th>
                        <th className="whitespace-nowrap px-3 py-2 font-medium">نیروی انسانی</th>
                        <th className="whitespace-nowrap px-3 py-2 font-medium">ساعت مؤثر</th>
                        <th className="whitespace-nowrap px-3 py-2 font-medium">محصول / ظرفیت بازه</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.machines.map((machine) => (
                        <tr
                          key={machine.machine_id}
                          className="border-b border-border/60 align-top last:border-0 hover:bg-muted/30"
                        >
                          <td className="whitespace-nowrap px-3 py-2">
                            <p className="font-medium text-foreground">{machine.name}</p>
                            <p className="text-[10px] text-muted-foreground">{machine.code}</p>
                          </td>
                          <td className="whitespace-nowrap px-3 py-2 text-muted-foreground">
                            {machine.line_code ?? "—"}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2">
                            <Badge tone={machine.is_usable ? "success" : "danger"}>
                              {machine.status}
                            </Badge>
                          </td>
                          <td className="whitespace-nowrap px-3 py-2">
                            {formatNumber(machine.shift_count)}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2">
                            {formatNumber(machine.maintenance_minutes)}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2">
                            {formatPercent(machine.labour_ratio * 100)}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2 font-medium">
                            {formatNumber(machine.effective_hours, 1)}
                          </td>
                          <td className="px-3 py-2">
                            {machine.products.length === 0 ? (
                              <span className="text-muted-foreground">قابلیتی ثبت نشده</span>
                            ) : (
                              <div className="space-y-1">
                                {machine.products.map((product) => (
                                  <div
                                    key={product.capability_id}
                                    className="flex flex-wrap items-center gap-2"
                                  >
                                    <span className="text-foreground">{product.product_label}</span>
                                    <Badge tone="primary">
                                      {formatNumber(product.capacity_quantity)} قطعه
                                    </Badge>
                                    <span className="text-[10px] text-muted-foreground">
                                      {formatNumber(product.parts_per_hour, 1)} عدد/ساعت · در هر
                                      شیفت {formatNumber(product.capacity_per_shift)}
                                    </span>
                                    {product.data_status === "unverified" ? (
                                      <Badge tone="warning">تأییدنشده</Badge>
                                    ) : null}
                                  </div>
                                ))}
                              </div>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardBody>
          </Card>

          <div className="grid gap-3 lg:grid-cols-2">
            <Card>
              <CardHeader
                title="ظرفیت تجمیعی محصولات"
                description="جمع ظرفیت همه دستگاه‌های سازگار در بازه"
                icon={CircleGauge}
              />
              <CardBody className="p-0">
                {data.product_capacity.length === 0 ? (
                  <div className="p-4">
                    <EmptyState title="قابلیت تولیدی در این بازه وجود ندارد" />
                  </div>
                ) : (
                  <div className="divide-y divide-border/60">
                    {data.product_capacity.map((item) => (
                      <div
                        key={item.product_id}
                        className="flex items-center justify-between gap-2 px-4 py-2.5 text-xs"
                      >
                        <span className="text-foreground">{item.product_label}</span>
                        <span className="font-semibold text-foreground">
                          {formatNumber(item.capacity_quantity)}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader
                title="محدودیت نیروی انسانی"
                description="نسبت نیروی حاضر به نیروی مورد نیاز هر خط"
                icon={Wrench}
              />
              <CardBody className="p-0">
                {data.lines.length === 0 ? (
                  <div className="p-4">
                    <EmptyState title="خطی برای این بازه وجود ندارد" />
                  </div>
                ) : (
                  <div className="divide-y divide-border/60">
                    {data.lines.map((line) => (
                      <div key={line.line_id} className="px-4 py-2.5">
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span className="text-foreground">
                            {line.name} <span className="text-muted-foreground">({line.code})</span>
                          </span>
                          <Badge
                            tone={
                              line.labour_ratio >= 0.99
                                ? "success"
                                : line.labour_ratio >= 0.8
                                  ? "warning"
                                  : "danger"
                            }
                          >
                            {formatPercent(line.labour_ratio * 100)}
                          </Badge>
                        </div>
                        <p className="mt-1 text-[10px] text-muted-foreground">
                          نیاز {formatNumber(line.operators_required)} اپراتور برای{" "}
                          {formatNumber(line.machines)} دستگاه — دقایق نیروی موجود{" "}
                          {formatNumber(line.operator_minutes_available)} از{" "}
                          {formatNumber(line.operator_minutes_required)}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </CardBody>
            </Card>
          </div>
          <Card>
            <CardHeader
              title="شبیه‌سازی سناریو"
              description="اثر شیفت اضافه، نیرو، توقف و راندمان بر ظرفیت همین بازه؛ داده اصلی تغییر نمی‌کند"
              icon={Sparkles}
            />
            <CardBody className="space-y-3">
              <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
                {[
                  {
                    label: "شیفت اضافه (ساعت در روز)",
                    value: extraHours,
                    set: setExtraHours,
                    min: 0,
                    max: 24,
                    step: 0.5,
                  },
                  {
                    label: "ضریب نیروی انسانی",
                    value: headcount,
                    set: setHeadcount,
                    min: 0.5,
                    max: 3,
                    step: 0.1,
                  },
                  {
                    label: "ضریب توقف (کمتر = تعمیر کمتر)",
                    value: downtime,
                    set: setDowntime,
                    min: 0,
                    max: 1,
                    step: 0.1,
                  },
                  {
                    label: "ضریب راندمان تولید",
                    value: efficiency,
                    set: setEfficiency,
                    min: 0.5,
                    max: 2,
                    step: 0.1,
                  },
                ].map((input) => (
                  <label key={input.label} className="block text-[11px] text-muted-foreground">
                    {input.label}
                    <input
                      type="number"
                      className={`${CELL_INPUT} mt-1 w-full`}
                      value={input.value}
                      min={input.min}
                      max={input.max}
                      step={input.step}
                      onChange={(event) => input.set(Number(event.target.value))}
                    />
                  </label>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-primary px-3 text-xs font-medium text-primary-foreground disabled:opacity-60"
                  disabled={scenario.isPending}
                  onClick={() =>
                    scenario.mutate({
                      start: period.start,
                      end: period.end,
                      line_id: lineId || undefined,
                      extra_shift_hours_per_day: extraHours,
                      headcount_factor: headcount,
                      downtime_factor: downtime,
                      efficiency_factor: efficiency,
                    })
                  }
                >
                  {scenario.isPending ? (
                    <Loader2 className="size-3.5 animate-spin" />
                  ) : (
                    <Sparkles className="size-3.5" />
                  )}
                  محاسبه سناریو
                </button>
                {scenario.error ? (
                  <span className="text-[11px] text-danger">{scenario.error.message}</span>
                ) : null}
              </div>

              {scenarioData ? (
                <div className="space-y-2 rounded-lg border border-border bg-muted/30 p-3">
                  <div className="grid gap-2 text-xs sm:grid-cols-3">
                    <p>
                      ظرفیت فعلی:{" "}
                      <span className="font-semibold text-foreground">
                        {formatNumber(scenarioData.base.total_quantity)} قطعه
                      </span>
                    </p>
                    <p>
                      در سناریو:{" "}
                      <span className="font-semibold text-foreground">
                        {formatNumber(scenarioData.scenario.total_quantity)} قطعه
                      </span>
                    </p>
                    <p>
                      تغییر:{" "}
                      <span
                        className={
                          scenarioData.delta.total_quantity >= 0
                            ? "font-semibold text-success"
                            : "font-semibold text-danger"
                        }
                      >
                        {formatNumber(scenarioData.delta.total_quantity)} ({formatPercent(
                          scenarioData.delta.percent,
                        )})
                      </span>
                    </p>
                  </div>
                  <div className="divide-y divide-border/60">
                    {scenarioData.products.slice(0, 6).map((product) => (
                      <div
                        key={product.product_id}
                        className="flex items-center justify-between gap-2 py-1.5 text-[11px]"
                      >
                        <span className="text-foreground">{product.product_label}</span>
                        <span className="text-muted-foreground">
                          {formatNumber(product.base_quantity)} → {formatNumber(product.scenario_quantity)}
                          {" "}
                          <span className={product.delta >= 0 ? "text-success" : "text-danger"}>
                            ({product.delta >= 0 ? "+" : ""}
                            {formatNumber(product.delta)})
                          </span>
                        </span>
                      </div>
                    ))}
                  </div>
                  {scenarioData.notes.length ? (
                    <p className="text-[10px] leading-5 text-muted-foreground">
                      {scenarioData.notes.join(" • ")}
                    </p>
                  ) : null}
                </div>
              ) : null}
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="توزیع بهینه سفارش‌ها بین خطوط (CP-SAT)"
              description="کمینه‌سازی گلوگاه با OR-Tools؛ فقط پیشنهاد است و برنامه را تغییر نمی‌دهد"
              icon={Scale}
            />
            <CardBody className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-xs font-medium text-foreground disabled:opacity-60"
                  disabled={balance.isPending}
                  onClick={() =>
                    balance.mutate({
                      start: period.start,
                      end: period.end,
                      line_id: lineId || undefined,
                    })
                  }
                >
                  {balance.isPending ? (
                    <Loader2 className="size-3.5 animate-spin" />
                  ) : (
                    <Scale className="size-3.5" />
                  )}
                  محاسبه توزیع
                </button>
                {balanceData ? (
                  <Badge tone={balanceData.assignments.length ? "success" : "warning"}>
                    وضعیت حل‌گر: {balanceData.solver_status}
                  </Badge>
                ) : null}
                {balance.error ? (
                  <span className="text-[11px] text-danger">{balance.error.message}</span>
                ) : null}
              </div>

              {balanceData && balanceData.lines.length ? (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-right text-xs">
                    <thead>
                      <tr className="border-b border-border bg-muted/40 text-[11px] text-muted-foreground">
                        <th className="px-3 py-2 font-medium">خط</th>
                        <th className="px-3 py-2 font-medium">ظرفیت بازه</th>
                        <th className="px-3 py-2 font-medium">تخصیص‌یافته</th>
                        <th className="px-3 py-2 font-medium">بار / ظرفیت</th>
                      </tr>
                    </thead>
                    <tbody>
                      {balanceData.lines.map((line) => (
                        <tr key={line.line_id} className="border-b border-border/60 last:border-0">
                          <td className="px-3 py-2">{line.code ?? "—"}</td>
                          <td className="px-3 py-2">{formatNumber(line.capacity_quantity)}</td>
                          <td className="px-3 py-2">{formatNumber(line.assigned_quantity)}</td>
                          <td className="px-3 py-2">{formatPercent(line.load_ratio * 100)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}

              {balanceData?.assignments.length ? (
                <div className="max-h-64 overflow-y-auto rounded-lg border border-border">
                  <table className="w-full border-collapse text-right text-[11px]">
                    <thead className="sticky top-0 bg-muted/60 text-muted-foreground">
                      <tr>
                        <th className="px-3 py-1.5 font-medium">سفارش</th>
                        <th className="px-3 py-1.5 font-medium">محصول</th>
                        <th className="px-3 py-1.5 font-medium">مقدار</th>
                        <th className="px-3 py-1.5 font-medium">خط پیشنهادی</th>
                      </tr>
                    </thead>
                    <tbody>
                      {balanceData.assignments.map((item) => (
                        <tr key={item.order_id} className="border-t border-border/60">
                          <td className="px-3 py-1.5">{item.order_code}</td>
                          <td className="px-3 py-1.5">{item.product_label}</td>
                          <td className="px-3 py-1.5">{formatNumber(item.quantity)}</td>
                          <td className="px-3 py-1.5 font-medium">{item.line_code ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}

              {balanceData?.bottlenecks?.length ? (
                <p className="text-[11px] leading-5 text-danger">
                  گلوگاه ظرفیت:{" "}
                  {balanceData.bottlenecks
                    .map(
                      (item) =>
                        `${item.product_label} (کمبود ${formatNumber(item.gap_quantity)})`,
                    )
                    .join(" • ")}
                </p>
              ) : null}

              {balanceData?.notes.length ? (
                <p className="text-[10px] leading-5 text-muted-foreground">
                  {balanceData.notes.join(" • ")}
                </p>
              ) : null}
            </CardBody>
          </Card>
        </>
      )}
    </div>
  );
}
