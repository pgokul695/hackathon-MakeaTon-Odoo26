import * as React from "react";
import Link from "next/link";
import { ThemeToggle } from "@/components/app/theme-toggle";
import { Button } from "@/components/ui/button";

export default function CustomerPortalLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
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
                <Link href="/portal/account">Account</Link>
              </Button>
            </nav>
          </div>

          {/* Right: Theme + Switch to Staff */}
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Button asChild variant="outline" size="sm" className="h-8 text-xs">
              <Link href="/dashboard">Back to Staff Workspace</Link>
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 mx-auto w-full max-w-5xl p-4 sm:p-6 lg:p-8">
        {children}
      </main>

      <footer className="border-t border-border py-4 text-center text-xs text-text-muted">
        Brightloop Software Customer Portal &bull; Secure Self-Service
      </footer>
    </div>
  );
}
