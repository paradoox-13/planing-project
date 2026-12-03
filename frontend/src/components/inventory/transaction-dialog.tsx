"use client";

import { ArrowLeftRight, Loader2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { useCreateTransaction, useOptions } from "@/features/base-data/hooks";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";

const INPUT =
  "h-9 w-full rounded-lg border border-border bg-surface px-2.5 text-xs text-foreground outline-none focus:border-primary/60";

const TRANSACTION_TYPES = [
  { value: "receipt", label: "رسید دریافت (ورود به انبار)", from: false, to: true },
  { value: "issue", label: "حواله مصرف (خروج از انبار)", from: true, to: false },
  { value: "transfer", label: "انتقال بین محل‌ها", from: true, to: true },
  { value: "consumption", label: "مصرف در تولید", from: true, to: false },
  { value: "production", label: "ورود از تولید", from: false, to: true },
  { value: "scrap", label: "ثبت ضایعات", from: true, to: false },
  { value: "adjustment", label: "اصلاح موجودی", from: true, to: true },
  { value: "return_to_production", label: "برگشت از قرنطینه", from: false, to: true },
  { value: "quality_hold", label: "انتقال به قرنطینه", from: true, to: false },
  { value: "shipment", label: "ارسال به مشتری", from: true, to: false },
];

export function TransactionDialog({ onClose }: { onClose: () => void }) {
  const locations = useOptions("locations");
  const products = useOptions("products");
  const compounds = useOptions("compounds");
  const create = useCreateTransaction();

  const [kind, setKind] = useState("receipt");
  const [itemType, setItemType] = useState<"product" | "compound">("compound");
  const [itemId, setItemId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [fromLocation, setFromLocation] = useState("");
  const [toLocation, setToLocation] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);

  const config = TRANSACTION_TYPES.find((item) => item.value === kind) ?? TRANSACTION_TYPES[0];

  const submit = async () => {
    setError(null);
    try {
      await create.mutateAsync({
        transaction_type: kind,
        item_type: itemType,
        product_id: itemType === "product" ? itemId || null : null,
        compound_id: itemType === "compound" ? itemId || null : null,
        quantity: Number(quantity),
        from_location_id: fromLocation || null,
        to_location_id: toLocation || null,
        notes: notes || null,
      });
      onClose();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "ثبت تراکنش ممکن نشد.");
    }
  };

  return (
    <Modal
      open
      wide
      title="ثبت تراکنش موجودی"
      description="هر تراکنش مانده موجودی مبدا و مقصد را به‌روز می‌کند و سابقه آن حفظ می‌شود."
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={create.isPending}>
            انصراف
          </Button>
          <Button
            variant="primary"
            onClick={() => void submit()}
            disabled={create.isPending || !itemId || !quantity}
          >
            {create.isPending ? <Loader2 className="size-3.5 animate-spin" /> : <ArrowLeftRight className="size-3.5" />}
            ثبت تراکنش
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
        <div className="sm:col-span-2">
          <label className="mb-1 block text-[11px] font-medium text-muted-foreground">نوع تراکنش</label>
          <select className={INPUT} value={kind} onChange={(event) => setKind(event.target.value)}>
            {TRANSACTION_TYPES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium text-muted-foreground">نوع قلم</label>
          <select
            className={INPUT}
            value={itemType}
            onChange={(event) => {
              setItemType(event.target.value as "product" | "compound");
              setItemId("");
            }}
          >
            <option value="compound">کامپاند</option>
            <option value="product">قطعه / محصول</option>
          </select>
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium text-muted-foreground">
            {itemType === "compound" ? "کامپاند" : "قطعه / محصول"}
          </label>
          <select className={INPUT} value={itemId} onChange={(event) => setItemId(event.target.value)}>
            <option value="">انتخاب کنید…</option>
            {(itemType === "compound" ? compounds.data?.items : products.data?.items)?.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium text-muted-foreground">مقدار</label>
          <input
            type="number"
            step="any"
            className={INPUT}
            value={quantity}
            onChange={(event) => setQuantity(event.target.value)}
            placeholder="مثلاً ۱۲۵۰"
          />
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium text-muted-foreground">
            محل مبدا {config.from ? <span className="text-danger">*</span> : null}
          </label>
          <select
            className={cn(INPUT, config.from ? undefined : "opacity-60")}
            value={fromLocation}
            onChange={(event) => setFromLocation(event.target.value)}
          >
            <option value="">—</option>
            {(locations.data?.items ?? []).map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium text-muted-foreground">
            محل مقصد {config.to ? <span className="text-danger">*</span> : null}
          </label>
          <select
            className={cn(INPUT, config.to ? undefined : "opacity-60")}
            value={toLocation}
            onChange={(event) => setToLocation(event.target.value)}
          >
            <option value="">—</option>
            {(locations.data?.items ?? []).map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="sm:col-span-2">
          <label className="mb-1 block text-[11px] font-medium text-muted-foreground">توضیحات</label>
          <textarea
            className={cn(INPUT, "h-20 py-2")}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
          />
        </div>
      </div>
    </Modal>
  );
}
