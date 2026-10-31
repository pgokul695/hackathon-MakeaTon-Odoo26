"use client";

import React from "react";
import Link from "next/link";
import { ShieldAlert, ArrowLeft } from "lucide-react";
import { useAuth, UserRole } from "@/providers/auth-provider";
import { Button } from "@/components/ui/button";

interface RequireRoleProps {
  roles: UserRole[];
  children: React.ReactNode;
}

export function RequireRole({ roles, children }: RequireRoleProps) {
  const { user, role, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center p-8">
        <div className="flex flex-col items-center gap-3 text-text-muted">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          <span className="text-sm">Verifying access...</span>
        </div>
      </div>
    );
  }

  if (!user || !role || !roles.includes(role)) {
    const returnPath = role === "customer" ? "/portal" : "/";
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center p-8 text-center">
        <div className="rounded-full bg-destructive/10 p-4 text-destructive mb-4">
          <ShieldAlert className="h-10 w-10" />
        </div>
        <h1 className="text-2xl font-semibold text-text tracking-tight mb-2">
          Access Restricted (403)
        </h1>
        <p className="max-w-md text-sm text-text-muted mb-6">
          Your current account role (<strong>{role || "guest"}</strong>) does
          not have permission to access this section. If you believe this is in
          error, please contact an administrator.
        </p>
        <Button asChild variant="outline">
          <Link href={returnPath} className="flex items-center gap-2">
            <ArrowLeft className="h-4 w-4" />
            <span>
              Return to {role === "customer" ? "Customer Portal" : "Dashboard"}
            </span>
          </Link>
        </Button>
      </div>
    );
  }

  return <>{children}</>;
}
