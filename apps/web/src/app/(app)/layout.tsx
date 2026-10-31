"use client";

import * as React from "react";
import { Sidebar } from "@/components/app/sidebar";
import { Topbar } from "@/components/app/topbar";
import { Sheet, SheetContent } from "@/components/ui/sheet";

const emptySubscribe = (callback: () => void) => {
  window.addEventListener("storage", callback);
  window.addEventListener("sidebar-state-change", callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener("sidebar-state-change", callback);
  };
};

const getSidebarSnapshot = () => {
  try {
    return localStorage.getItem("brightloop_sidebar_collapsed") === "true";
  } catch {
    return false;
  }
};

const getServerSnapshot = () => false;

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const collapsed = React.useSyncExternalStore(
    emptySubscribe,
    getSidebarSnapshot,
    getServerSnapshot,
  );
  const [mobileDrawerOpen, setMobileDrawerOpen] = React.useState(false);

  const handleToggleCollapse = React.useCallback(() => {
    try {
      const next = !getSidebarSnapshot();
      localStorage.setItem("brightloop_sidebar_collapsed", String(next));
      window.dispatchEvent(new Event("sidebar-state-change"));
    } catch {
      // Ignore
    }
  }, []);

  return (
    <div className="flex h-screen w-full overflow-hidden bg-background">
      {/* Desktop Persistent / Collapsible Sidebar */}
      <div className="hidden md:flex shrink-0">
        <React.Suspense fallback={<div className="w-16 h-full bg-surface" />}>
          <Sidebar
            collapsed={collapsed}
            onToggleCollapse={handleToggleCollapse}
          />
        </React.Suspense>
      </div>

      {/* Mobile Drawer Sidebar (<768px, including 375px) */}
      <Sheet open={mobileDrawerOpen} onOpenChange={setMobileDrawerOpen}>
        <SheetContent
          side="left"
          className="p-0 w-64 border-r border-border bg-surface"
        >
          <React.Suspense fallback={<div className="w-64 h-full bg-surface" />}>
            <Sidebar
              isMobileDrawer={true}
              onCloseMobileDrawer={() => setMobileDrawerOpen(false)}
            />
          </React.Suspense>
        </SheetContent>
      </Sheet>

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col overflow-hidden min-w-0">
        <Topbar onOpenMobileMenu={() => setMobileDrawerOpen(true)} />
        <main className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-7xl">{children}</div>
        </main>
      </div>
    </div>
  );
}
