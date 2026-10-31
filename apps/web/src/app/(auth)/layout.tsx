"use client";

import * as React from "react";
import Link from "next/link";
import { ThemeToggle } from "@/components/app/theme-toggle";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen flex-col bg-background text-text">
      {/* Auth Topbar */}
      <header className="flex h-14 items-center justify-between border-b border-border px-6">
        <Link href="/dashboard" className="flex items-center gap-2">
          <div className="flex h-6 w-6 items-center justify-center rounded-md bg-primary text-primary-foreground font-bold text-xs">
            B
          </div>
          <span className="font-semibold text-sm tracking-tight text-text">
            Bright<span className="text-primary">loop</span>
          </span>
        </Link>
        <ThemeToggle />
      </header>

      {/* Main Centered Content */}
      <main className="flex flex-1 items-center justify-center p-4 sm:p-8">
        <div className="w-full max-w-sm space-y-6">
          {children}
        </div>
      </main>

      {/* Footer */}
      <footer className="py-4 text-center text-xs text-text-muted border-t border-border">
        Brightloop Subscription Management &copy; 2026
      </footer>
    </div>
  );
}
