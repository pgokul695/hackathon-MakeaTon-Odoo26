"use client";

import * as React from "react";
import { LogOut, Menu, Settings, User } from "lucide-react";
import { Button } from "@/components/ui/button";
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

export function Topbar({ onOpenMobileMenu }: TopbarProps) {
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
        <Breadcrumbs />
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
              BL
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-52">
            <DropdownMenuLabel>
              <div className="flex flex-col space-y-0.5">
                <p className="text-xs font-semibold text-text">
                  Brightloop Staff
                </p>
                <p className="text-[11px] text-text-muted truncate">
                  admin@brightloop.software
                </p>
              </div>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem className="text-xs cursor-pointer">
              <User className="mr-2 h-3.5 w-3.5" />
              <span>Staff Profile</span>
            </DropdownMenuItem>
            <DropdownMenuItem className="text-xs cursor-pointer">
              <Settings className="mr-2 h-3.5 w-3.5" />
              <span>Workspace Settings</span>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem className="text-xs text-danger cursor-pointer">
              <LogOut className="mr-2 h-3.5 w-3.5" />
              <span>Sign out</span>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
