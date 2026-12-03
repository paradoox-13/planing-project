"use client";

import { Plus } from "lucide-react";
import { useState } from "react";

import { ResourcePage } from "@/components/base-data/resource-page";
import { Button } from "@/components/ui/button";
import { TransactionDialog } from "@/components/inventory/transaction-dialog";

export function TransactionsPage() {
  const [open, setOpen] = useState(false);

  return (
    <>
      <ResourcePage
        resource="transactions"
        headerExtra={
          <Button variant="primary" size="sm" onClick={() => setOpen(true)}>
            <Plus className="size-3.5" /> ثبت تراکنش
          </Button>
        }
      />
      {open ? <TransactionDialog onClose={() => setOpen(false)} /> : null}
    </>
  );
}
