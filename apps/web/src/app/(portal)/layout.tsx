"use client";

import * as React from "react";
import Link from "next/link";
import { LogOut } from "lucide-react";

import { useAuth } from "@/providers/auth-provider";
import { RequireRole } from "@/components/auth/require-role";
import { ThemeToggle } from "@/components/app/theme-toggle";
import { Button } from "@/components/ui/button";

export default function CustomerPortalLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user, role, logout } = useAuth();

  return (
    <RequireRole roles={["customer", "admin"]}>
      <div className="min-h-screen flex flex-col bg-background text-text">
        {/* Customer Portal Top Navigation */}
        <header className="sticky top-0 z-40 border-b border-border bg-surface/90 backdrop-blur-sm">
          <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4 sm:px-6">
            {/* Left: Brand + Nav */}
            <div className="flex items-center gap-6">
              <Link href="/portal" className="flex items-center gap-2">
                <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary text-primary-foreground font-bold text-xs shadow-sm">
                  B
                </div>
                <div className="flex flex-col">
                  <span className="font-semibold text-sm tracking-tight text-text leading-tight">
                    Bright<span className="text-primary">loop</span>
                  </span>
                  <span className="text-[10px] text-text-muted font-medium uppercase tracking-wider">
                    Customer Portal
                  </span>
                </div>
              </Link>

              <nav className="hidden sm:flex items-center gap-1 text-xs font-medium">
                <Button
                  asChild
                  variant="ghost"
                  size="sm"
                  className="h-8 text-text-muted hover:text-text"
                >
                  <Link href="/portal">Overview</Link>
                </Button>
                <Button
                  asChild
                  variant="ghost"
                  size="sm"
                  className="h-8 text-text-muted hover:text-text"
                >
                  <Link href="/portal/subscriptions">Subscriptions</Link>
                </Button>
                <Button
                  asChild
                  variant="ghost"
                  size="sm"
                  className="h-8 text-text-muted hover:text-text"
                >
                  <Link href="/portal/invoices">Invoices</Link>
                </Button>
                <Button
                  asChild
                  variant="ghost"
                  size="sm"
                  className="h-8 text-text-muted hover:text-text"
                >
                  <Link href="/portal/payments">Payments</Link>
                </Button>
                <Button
                  asChild
                  variant="ghost"
                  size="sm"
                  className="h-8 text-text-muted hover:text-text"
                >
                  <Link href="/portal/account">Account</Link>
                </Button>
              </nav>
            </div>

            {/* Right: User + Theme + Switch or Logout */}
            <div className="flex items-center gap-3">
              <ThemeToggle />

              {role === "admin" && (
                <Button
                  asChild
                  variant="outline"
                  size="sm"
                  className="h-8 text-xs"
                >
                  <Link href="/dashboard">Back to Staff Workspace</Link>
                </Button>
              )}

              <div className="flex items-center gap-2 border-l border-border pl-3">
                <div className="text-right hidden sm:block">
                  <div className="text-xs font-medium text-text leading-none">
                    {user?.full_name}
                  </div>
                  <div className="text-[10px] text-text-muted mt-0.5">
                    {user?.customer_profile?.company_name || user?.email}
                  </div>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => logout()}
                  className="h-8 text-xs text-destructive hover:bg-destructive/10"
                  title="Sign out"
                >
                  <LogOut className="h-3.5 w-3.5 sm:mr-1" />
                  <span className="hidden sm:inline">Sign Out</span>
                </Button>
              </div>
            </div>
          </div>
        </header>

        {/* Main Content Area */}
        <main className="flex-1 mx-auto w-full max-w-5xl p-4 sm:p-6 lg:p-8">
          {children}
        </main>

        <footer className="border-t border-border py-4 text-center text-xs text-text-muted">
          Brightloop Software Customer Portal &bull; Secure Self-Service &copy;
          2026
        </footer>
      </div>
    </RequireRole>
  );
}
