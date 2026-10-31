"use client";

import * as React from "react";
import Link from "next/link";
import { LogOut, Menu, User as UserIcon, Users } from "lucide-react";

import { useAuth } from "@/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Breadcrumbs } from "@/components/app/breadcrumbs";
import { ThemeToggle } from "@/components/app/theme-toggle";
import { ApiStatusBadge } from "@/components/app/api-status-badge";

interface TopbarProps {
  onOpenMobileMenu?: () => void;
}

function getInitials(name: string): string {
  if (!name) return "BL";
  const parts = name.trim().split(" ");
  if (parts.length >= 2) {
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
}

export function Topbar({ onOpenMobileMenu }: TopbarProps) {
  const { user, role, logout } = useAuth();

  const displayName = user?.full_name || "Brightloop User";
  const displayEmail = user?.email || "";
  const initials = getInitials(displayName);

  return (
    <header className="sticky top-0 z-40 flex h-14 items-center justify-between border-b border-border bg-surface/90 px-4 backdrop-blur-sm">
      {/* Left section: Mobile menu + Breadcrumbs */}
      <div className="flex items-center gap-3">
        <Button
          id="mobile-drawer-toggle"
          variant="ghost"
          size="icon"
          onClick={onOpenMobileMenu}
          className="md:hidden h-8 w-8 text-text-muted hover:text-text"
          aria-label="Open mobile navigation drawer"
        >
          <Menu className="h-5 w-5" />
        </Button>
        <React.Suspense fallback={<div className="h-4 w-24" />}>
          <Breadcrumbs />
        </React.Suspense>
      </div>

      {/* Right section: API Status + Theme Toggle + User Menu */}
      <div className="flex items-center gap-2.5">
        <ApiStatusBadge />
        <ThemeToggle />

        {/* User Profile Menu */}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              id="user-menu-button"
              variant="ghost"
              size="sm"
              className="relative h-8 w-8 rounded-full bg-primary/10 text-primary font-semibold text-xs border border-primary/20 hover:bg-primary/20 p-0"
              aria-label="User account menu"
            >
              {initials}
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-56">
            <DropdownMenuLabel>
              <div className="flex flex-col space-y-1">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold text-text truncate">
                    {displayName}
                  </p>
                  {role && (
                    <Badge
                      variant="secondary"
                      className="text-[10px] uppercase font-bold px-1.5 py-0"
                    >
                      {role}
                    </Badge>
                  )}
                </div>
                <p className="text-[11px] text-text-muted truncate">
                  {displayEmail}
                </p>
              </div>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem asChild className="text-xs cursor-pointer">
              <Link href="/account" className="flex items-center">
                <UserIcon className="mr-2 h-3.5 w-3.5 text-text-muted" />
                <span>Account Profile</span>
              </Link>
            </DropdownMenuItem>

            {role === "admin" && (
              <DropdownMenuItem asChild className="text-xs cursor-pointer">
                <Link href="/settings/team" className="flex items-center">
                  <Users className="mr-2 h-3.5 w-3.5 text-text-muted" />
                  <span>Team & Staff</span>
                </Link>
              </DropdownMenuItem>
            )}

            <DropdownMenuSeparator />
            <DropdownMenuItem
              onClick={() => logout()}
              className="text-xs text-destructive hover:text-destructive cursor-pointer"
            >
              <LogOut className="mr-2 h-3.5 w-3.5" />
              <span>Sign out</span>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
