"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, Loader2, ShieldAlert } from "lucide-react";

import { apiFetch } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");

  const [status, setStatus] = useState<"loading" | "success" | "error">(
    token ? "loading" : "error",
  );
  const [errorMessage, setErrorMessage] = useState<string | null>(
    token ? null : "Missing email verification token.",
  );

  useEffect(() => {
    if (!token) return;

    let isMounted = true;
    async function verify() {
      try {
        await apiFetch("/api/v1/auth/verify-email", {
          method: "POST",
          body: JSON.stringify({ token }),
        });
        if (isMounted) setStatus("success");
      } catch (err: unknown) {
        if (isMounted) {
          const msg =
            err instanceof Error
              ? err.message
              : "Email verification failed. The link may have expired.";
          setErrorMessage(msg);
          setStatus("error");
        }
      }
    }

    verify();

    return () => {
      isMounted = false;
    };
  }, [token]);

  return (
    <Card className="border-border bg-card shadow-sm text-center">
      <CardHeader className="space-y-3 pb-4">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-primary/10 text-primary">
          {status === "loading" && (
            <Loader2 className="h-6 w-6 animate-spin text-primary" />
          )}
          {status === "success" && (
            <CheckCircle2 className="h-6 w-6 text-success" />
          )}
          {status === "error" && (
            <ShieldAlert className="h-6 w-6 text-destructive" />
          )}
        </div>
        <CardTitle className="text-xl font-semibold tracking-tight text-text">
          {status === "loading" && "Verifying Email Address"}
          {status === "success" && "Email Address Verified"}
          {status === "error" && "Verification Failed"}
        </CardTitle>
        <CardDescription className="text-xs text-text-muted leading-relaxed">
          {status === "loading" &&
            "Please wait while we verify your email address..."}
          {status === "success" &&
            "Thank you for confirming your email address. Your Brightloop account is fully activated."}
          {status === "error" &&
            (errorMessage ||
              "The verification link is invalid, expired, or has already been used.")}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 pt-0">
        {status === "success" && (
          <Button asChild className="w-full h-9 text-xs">
            <Link href="/login">Continue to Sign In</Link>
          </Button>
        )}
        {status === "error" && (
          <Button asChild variant="outline" className="w-full h-9 text-xs">
            <Link href="/login">Return to Sign In</Link>
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense
      fallback={
        <Card className="border-border bg-card shadow-sm p-8 text-center flex flex-col items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-primary mb-2" />
          <p className="text-xs text-text-muted">Loading verification...</p>
        </Card>
      }
    >
      <VerifyEmailContent />
    </Suspense>
  );
}
