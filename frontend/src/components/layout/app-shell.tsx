"use client";

import { useState, type ReactNode } from "react";

import { Header } from "./header";
import { Sidebar } from "./sidebar";

export function AppShell({ children }: { children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-background">
      <Sidebar open={menuOpen} onClose={() => setMenuOpen(false)} />
      <div className="lg:pr-[272px]">
        <Header onMenuClick={() => setMenuOpen(true)} />
        <main className="mx-auto w-full max-w-[1680px] px-4 py-5 lg:px-6">{children}</main>
      </div>
    </div>
  );
}
