"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  ShieldAlert,
} from "lucide-react";

import { apiFetch } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { passwordSchema } from "@/lib/password-policy";
import { PasswordRulesChecklist } from "@/components/auth/password-rules-checklist";

const resetPasswordFormSchema = z
  .object({
    password: passwordSchema,
    confirmPassword: z.string().min(1, "Please confirm your password"),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

type ResetPasswordFormData = z.infer<typeof resetPasswordFormSchema>;

function ResetPasswordContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");

  const [showPassword, setShowPassword] = useState(false);
  const [isSuccess, setIsSuccess] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<ResetPasswordFormData>({
    resolver: zodResolver(resetPasswordFormSchema),
    defaultValues: {
      password: "",
      confirmPassword: "",
    },
    mode: "onChange",
  });

  const currentPassword = watch("password") || "";

  if (!token) {
    return (
      <Card className="border-border bg-card shadow-sm text-center">
        <CardHeader className="space-y-3 pb-4">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-destructive/10 text-destructive">
            <ShieldAlert className="h-6 w-6" />
          </div>
          <CardTitle className="text-xl font-semibold tracking-tight text-text">
            Invalid Reset Link
          </CardTitle>
          <CardDescription className="text-xs text-text-muted leading-relaxed">
            The password reset link is missing a valid token. It may have
            expired or been improperly formatted.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 pt-0">
          <Button asChild className="w-full h-9 text-xs">
            <Link href="/forgot-password">Request a New Reset Link</Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  if (isSuccess) {
    return (
      <Card className="border-border bg-card shadow-sm text-center">
        <CardHeader className="space-y-3 pb-4">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-success/10 text-success">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <CardTitle className="text-xl font-semibold tracking-tight text-text">
            Password Updated
          </CardTitle>
          <CardDescription className="text-xs text-text-muted leading-relaxed">
            Your password has been reset successfully. All other active sessions
            have been signed out.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 pt-0">
          <Button asChild className="w-full h-9 text-xs">
            <Link href="/login">Sign In with New Password</Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  const onSubmit = async (data: ResetPasswordFormData) => {
    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      await apiFetch("/api/v1/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({
          token,
          new_password: data.password,
        }),
      });
      setIsSuccess(true);
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Password reset failed. The link may have expired.",
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Card className="border-border bg-card shadow-sm">
      <CardHeader className="space-y-1.5 pb-4">
        <div className="flex items-center gap-2 mb-1">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary text-primary-foreground font-bold text-sm">
            <KeyRound className="h-4 w-4" />
          </div>
          <span className="font-bold text-base tracking-tight text-text">
            Bright<span className="text-primary">loop</span>
          </span>
        </div>
        <CardTitle className="text-xl font-semibold tracking-tight text-text">
          Set New Password
        </CardTitle>
        <CardDescription className="text-xs text-text-muted">
          Choose a strong password satisfying the security policy below.
        </CardDescription>
      </CardHeader>
      <form onSubmit={handleSubmit(onSubmit)}>
        <CardContent className="space-y-3.5 pt-0">
          {errorMessage && (
            <div
              role="alert"
              className="rounded-md border border-destructive/20 bg-destructive/10 p-3 text-xs text-destructive"
            >
              {errorMessage}
            </div>
          )}

          <div className="space-y-1">
            <Label htmlFor="password" className="text-xs font-medium text-text">
              New Password *
            </Label>
            <div className="relative">
              <Input
                id="password"
                type={showPassword ? "text" : "password"}
                placeholder="••••••••••••"
                disabled={isSubmitting}
                className="h-9 pr-9 text-sm"
                {...register("password")}
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-text-muted hover:text-text focus:outline-hidden"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" />
                ) : (
                  <Eye className="h-4 w-4" />
                )}
              </button>
            </div>
            {errors.password && (
              <p className="text-[11px] text-destructive">
                {errors.password.message}
              </p>
            )}
          </div>

          <div className="space-y-1">
            <Label
              htmlFor="confirmPassword"
              className="text-xs font-medium text-text"
            >
              Confirm New Password *
            </Label>
            <Input
              id="confirmPassword"
              type={showPassword ? "text" : "password"}
              placeholder="••••••••••••"
              disabled={isSubmitting}
              className="h-9 text-sm"
              {...register("confirmPassword")}
            />
            {errors.confirmPassword && (
              <p className="text-[11px] text-destructive">
                {errors.confirmPassword.message}
              </p>
            )}
          </div>

          <PasswordRulesChecklist password={currentPassword} />

          <Button
            type="submit"
            disabled={isSubmitting}
            className="w-full h-9 text-sm font-medium mt-2"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Updating Password...
              </>
            ) : (
              "Save New Password"
            )}
          </Button>
        </CardContent>
        <CardFooter className="flex justify-center border-t border-border pt-4">
          <Link
            href="/login"
            className="text-xs text-text-muted hover:text-text transition-colors"
          >
            Back to Sign In
          </Link>
        </CardFooter>
      </form>
    </Card>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense
      fallback={
        <Card className="border-border bg-card shadow-sm p-8 text-center flex flex-col items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-primary mb-2" />
          <p className="text-xs text-text-muted">Loading password reset...</p>
        </Card>
      }
    >
      <ResetPasswordContent />
    </Suspense>
  );
}
