"use client";

import { Loader2 } from "lucide-react";
import { useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { JalaliDateInput } from "@/components/ui/jalali-date-input";
import { Modal } from "@/components/ui/modal";
import { useCreateRecord, useOptions, useUpdateRecord } from "@/features/base-data/hooks";
import type { FieldMeta, RecordRow, ResourceMeta } from "@/features/base-data/types";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";

const INPUT_CLASS =
  "h-9 w-full rounded-lg border border-border bg-surface px-2.5 text-xs text-foreground outline-none focus:border-primary/60 focus:ring-2 focus:ring-primary/20 disabled:cursor-not-allowed disabled:opacity-60";

function toLocalInput(value: unknown): string {
  if (typeof value !== "string" || !value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (input: number) => String(input).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function initialValues(spec: ResourceMeta, row: RecordRow | null): Record<string, unknown> {
  const values: Record<string, unknown> = {};
  for (const field of spec.fields) {
    if (!field.in_form) continue;
    const current = row?.[field.name];
    if (current !== undefined && current !== null) {
      values[field.name] = current;
    } else if (field.type === "boolean") {
      values[field.name] = field.name === "is_active" ? true : false;
    } else {
      values[field.name] = "";
    }
  }
  return values;
}

function RelationSelect({
  field,
  value,
  onChange,
}: {
  field: FieldMeta;
  value: unknown;
  onChange: (value: string) => void;
}) {
  const options = useOptions(field.resource);
  return (
    <select
      className={INPUT_CLASS}
      value={typeof value === "string" ? value : ""}
      onChange={(event) => onChange(event.target.value)}
      disabled={options.isLoading}
    >
      <option value="">{field.required ? "انتخاب کنید…" : "—"}</option>
      {(options.data?.items ?? []).map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  );
}

function FieldInput({
  field,
  value,
  onChange,
}: {
  field: FieldMeta;
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  if (field.type === "textarea") {
    return (
      <textarea
        className={cn(INPUT_CLASS, "h-20 py-2 leading-5")}
        value={typeof value === "string" ? value : ""}
        placeholder={field.placeholder ?? undefined}
        onChange={(event) => onChange(event.target.value)}
      />
    );
  }

  if (field.type === "boolean") {
    return (
      <label className="flex h-9 items-center gap-2 rounded-lg border border-border bg-surface px-2.5 text-xs">
        <input
          type="checkbox"
          className="size-3.5 accent-[var(--primary)]"
          checked={Boolean(value)}
          onChange={(event) => onChange(event.target.checked)}
        />
        <span className="text-muted-foreground">{Boolean(value) ? "فعال" : "غیرفعال"}</span>
      </label>
    );
  }

  if (field.type === "select") {
    return (
      <select
        className={INPUT_CLASS}
        value={typeof value === "string" ? value : ""}
        onChange={(event) => onChange(event.target.value)}
      >
        {field.required ? null : <option value="">—</option>}
        {field.options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    );
  }

  if (field.type === "fk") {
    return (
      <RelationSelect
        field={field}
        value={value}
        onChange={(next) => onChange(next || null)}
      />
    );
  }

  if (field.type === "date") {
    return (
      <JalaliDateInput
        value={typeof value === "string" ? value : ""}
        onChange={(iso) => onChange(iso)}
        label={field.label}
      />
    );
  }

  if (field.type === "time") {
    return (
      <input
        type="time"
        className={INPUT_CLASS}
        value={typeof value === "string" ? value.slice(0, 5) : ""}
        onChange={(event) => onChange(event.target.value || null)}
      />
    );
  }

  if (field.type === "datetime") {
    return (
      <input
        type="datetime-local"
        className={INPUT_CLASS}
        value={toLocalInput(value)}
        onChange={(event) =>
          onChange(event.target.value ? new Date(event.target.value).toISOString() : null)
        }
      />
    );
  }

  if (field.type === "number" || field.type === "decimal") {
    return (
      <input
        type="number"
        className={INPUT_CLASS}
        step={field.type === "number" ? "1" : "any"}
        value={value === "" || value === null || value === undefined ? "" : String(value)}
        placeholder={field.placeholder ?? undefined}
        onChange={(event) => onChange(event.target.value)}
      />
    );
  }

  return (
    <input
      type="text"
      className={INPUT_CLASS}
      value={typeof value === "string" ? value : ""}
      placeholder={field.placeholder ?? undefined}
      onChange={(event) => onChange(event.target.value)}
    />
  );
}

function buildPayload(spec: ResourceMeta, values: Record<string, unknown>): RecordRow {
  const payload: RecordRow = {};
  for (const field of spec.fields) {
    if (!field.in_form || field.read_only) continue;
    const raw = values[field.name];

    if (field.type === "boolean") {
      payload[field.name] = Boolean(raw);
      continue;
    }
    if (field.type === "number") {
      payload[field.name] = raw === "" || raw === null ? null : Number(raw);
      continue;
    }
    if (field.type === "decimal") {
      payload[field.name] = raw === "" || raw === null ? null : Number(raw);
      continue;
    }
    if (field.type === "fk" || field.type === "select" || field.type === "date") {
      payload[field.name] = raw === "" || raw === null ? null : raw;
      continue;
    }
    if (field.type === "datetime" || field.type === "time") {
      const text = raw === "" || raw === null ? null : String(raw);
      payload[field.name] = text && field.type === "time" ? text.padEnd(8, ":00") : text;
      continue;
    }
    payload[field.name] = raw === "" ? null : raw;
  }
  return payload;
}

export function RecordForm({
  spec,
  row,
  onClose,
}: {
  spec: ResourceMeta;
  row: RecordRow | null;
  onClose: () => void;
}) {
  const editingId = row ? String(row.id) : null;
  const [values, setValues] = useState<Record<string, unknown>>(() => initialValues(spec, row));
  const [error, setError] = useState<string | null>(null);

  const create = useCreateRecord(spec.name);
  const update = useUpdateRecord(spec.name);
  const pending = create.isPending || update.isPending;

  const fields = useMemo(() => spec.fields.filter((field) => field.in_form), [spec.fields]);

  const submit = async () => {
    setError(null);
    const payload = buildPayload(spec, values);
    try {
      if (editingId) {
        await update.mutateAsync({ id: editingId, payload });
      } else {
        await create.mutateAsync(payload);
      }
      onClose();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "ثبت رکورد ممکن نشد.");
    }
  };

  return (
    <Modal
      open
      wide
      title={editingId ? `ویرایش ${spec.singular}` : `افزودن ${spec.singular}`}
      description={spec.description}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={pending}>
            انصراف
          </Button>
          <Button variant="primary" onClick={() => void submit()} disabled={pending}>
            {pending ? <Loader2 className="size-3.5 animate-spin" /> : null}
            {editingId ? "ذخیره تغییرات" : "ثبت"}
          </Button>
        </>
      }
    >
      {error ? (
        <p className="mb-3 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
          {error}
        </p>
      ) : null}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {fields.map((field) => (
          <div
            key={field.name}
            className={cn(field.type === "textarea" ? "sm:col-span-2" : undefined)}
          >
            <label className="mb-1 flex items-center gap-1 text-[11px] font-medium text-muted-foreground">
              {field.label}
              {field.required ? <span className="text-danger">*</span> : null}
            </label>
            <FieldInput
              field={field}
              value={values[field.name]}
              onChange={(next) => setValues((current) => ({ ...current, [field.name]: next }))}
            />
            {field.help_text ? (
              <p className="mt-1 text-[10px] text-muted-foreground">{field.help_text}</p>
            ) : null}
          </div>
        ))}
      </div>
    </Modal>
  );
}
