"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  CreditCard,
  FileText,
  Layers,
  LayoutDashboard,
  Package,
  PanelLeftClose,
  PanelLeftOpen,
  Percent,
  Receipt,
  Repeat,
  Settings,
  Sparkles,
  Tag,
  Users,
} from "lucide-react";

import { useAuth } from "@/providers/auth-provider";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

export interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  permission?: string | null;
}

export const navItems: NavItem[] = [
  {
    label: "Dashboard",
    href: "/dashboard",
    icon: LayoutDashboard,
    permission: null,
  },
  {
    label: "Customers",
    href: "/customers",
    icon: Users,
    permission: "subscription:read",
  },
  {
    label: "Subscriptions",
    href: "/subscriptions",
    icon: Repeat,
    permission: "subscription:read",
  },
  {
    label: "Quotation templates",
    href: "/quotation-templates",
    icon: FileText,
    permission: "template:read",
  },
  {
    label: "Invoices",
    href: "/invoices",
    icon: Receipt,
    permission: "invoice:read",
  },
  {
    label: "Payments",
    href: "/payments",
    icon: CreditCard,
    permission: "payment:read",
  },
  {
    label: "Products",
    href: "/products",
    icon: Package,
    permission: "product:read",
  },
  { label: "Plans", href: "/plans", icon: Layers, permission: "plan:read" },
  { label: "Taxes", href: "/taxes", icon: Percent, permission: "tax:read" },
  {
    label: "Discounts",
    href: "/discounts",
    icon: Tag,
    permission: "discount:read",
  },
  {
    label: "Team",
    href: "/settings/team",
    icon: Users,
    permission: "user:manage",
  },
  { label: "Settings", href: "/settings", icon: Settings, permission: null },
];

interface SidebarProps {
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  isMobileDrawer?: boolean;
  onCloseMobileDrawer?: () => void;
  className?: string;
}

export function Sidebar({
  collapsed = false,
  onToggleCollapse,
  isMobileDrawer = false,
  onCloseMobileDrawer,
  className,
}: SidebarProps) {
  const pathname = usePathname();
  const { hasPermission } = useAuth();

  const visibleNavItems = navItems.filter((item) => {
    if (!item.permission) return true;
    return hasPermission(item.permission);
  });

  return (
    <TooltipProvider delayDuration={100}>
      <aside
        id="app-sidebar"
        className={cn(
          "flex flex-col border-r border-border bg-surface transition-all duration-200 select-none",
          isMobileDrawer ? "w-full h-full" : collapsed ? "w-16" : "w-60",
          className,
        )}
      >
        {/* Brand Header */}
        <div className="flex h-14 items-center justify-between px-4 border-b border-border shrink-0">
          <Link
            href="/dashboard"
            onClick={onCloseMobileDrawer}
            className="flex items-center gap-2 overflow-hidden"
          >
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground font-bold text-sm shadow-sm">
              B
            </div>
            {(!collapsed || isMobileDrawer) && (
              <span className="font-semibold text-base tracking-tight text-text truncate">
                Bright<span className="text-primary">loop</span>
              </span>
            )}
          </Link>

          {!isMobileDrawer && onToggleCollapse && (
            <Button
              id="sidebar-collapse-toggle"
              variant="ghost"
              size="icon"
              onClick={onToggleCollapse}
              className="h-7 w-7 text-text-muted hover:text-text ml-auto"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {collapsed ? (
                <PanelLeftOpen className="h-4 w-4" />
              ) : (
                <PanelLeftClose className="h-4 w-4" />
              )}
            </Button>
          )}
        </div>

        {/* Navigation Items (Filtered by RBAC permission) */}
        <div className="flex-1 overflow-y-auto overflow-x-hidden p-2 space-y-1">
          {visibleNavItems.map((item) => {
            const Icon = item.icon;
            const isActive =
              pathname === item.href ||
              (item.href !== "/dashboard" && pathname.startsWith(item.href));

            const linkContent = (
              <Link
                key={item.href}
                href={item.href}
                onClick={onCloseMobileDrawer}
                className={cn(
                  "flex items-center gap-3 rounded-md px-2.5 py-2 text-xs font-medium transition-colors",
                  isActive
                    ? "bg-primary/10 text-primary font-semibold border border-primary/20"
                    : "text-text-muted hover:bg-surface-raised hover:text-text",
                  collapsed &&
                    !isMobileDrawer &&
                    "justify-center px-0 h-9 w-9 mx-auto",
                )}
              >
                <Icon
                  className={cn(
                    "h-4 w-4 shrink-0",
                    isActive ? "text-primary" : "text-text-muted",
                  )}
                />
                {(!collapsed || isMobileDrawer) && (
                  <span className="truncate">{item.label}</span>
                )}
              </Link>
            );

            if (collapsed && !isMobileDrawer) {
              return (
                <Tooltip key={item.href}>
                  <TooltipTrigger asChild>{linkContent}</TooltipTrigger>
                  <TooltipContent side="right" className="font-medium">
                    {item.label}
                  </TooltipContent>
                </Tooltip>
              );
            }

            return linkContent;
          })}
        </div>

        {/* Footer: Preview route & Developer aids */}
        <div className="border-t border-border p-2 space-y-1 shrink-0">
          {(() => {
            const isDesignActive = pathname === "/design";
            const designLink = (
              <Link
                href="/design"
                onClick={onCloseMobileDrawer}
                className={cn(
                  "flex items-center gap-3 rounded-md px-2.5 py-2 text-xs font-medium transition-colors",
                  isDesignActive
                    ? "bg-primary/10 text-primary font-semibold border border-primary/20"
                    : "text-text-muted hover:bg-surface-raised hover:text-text",
                  collapsed &&
                    !isMobileDrawer &&
                    "justify-center px-0 h-9 w-9 mx-auto",
                )}
              >
                <Sparkles className="h-4 w-4 shrink-0 text-primary" />
                {(!collapsed || isMobileDrawer) && (
                  <span className="truncate">Design Preview</span>
                )}
              </Link>
            );

            if (collapsed && !isMobileDrawer) {
              return (
                <Tooltip>
                  <TooltipTrigger asChild>{designLink}</TooltipTrigger>
                  <TooltipContent side="right">Design Preview</TooltipContent>
                </Tooltip>
              );
            }

            return designLink;
          })()}
        </div>
      </aside>
    </TooltipProvider>
  );
}
