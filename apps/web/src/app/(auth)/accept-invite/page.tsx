"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Eye, EyeOff, Loader2, ShieldAlert, UserCheck } from "lucide-react";

import { apiFetch, setAccessToken } from "@/lib/api-client";
import { useAuth } from "@/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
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

const acceptInviteFormSchema = z
  .object({
    full_name: z.string().min(1, "Full name is required").max(120),
    password: passwordSchema,
    confirmPassword: z.string().min(1, "Please confirm your password"),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

type AcceptInviteFormData = z.infer<typeof acceptInviteFormSchema>;

function AcceptInviteContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const { refreshUser } = useAuth();

  const [inviteDetails, setInviteDetails] = useState<{
    email: string;
    role: string;
    full_name?: string;
  } | null>(null);
  const [isValidating, setIsValidating] = useState(true);
  const [validateError, setValidateError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<AcceptInviteFormData>({
    resolver: zodResolver(acceptInviteFormSchema),
    defaultValues: {
      full_name: "",
      password: "",
      confirmPassword: "",
    },
    mode: "onChange",
  });

  const currentPassword = watch("password") || "";

  useEffect(() => {
    if (!token) {
      setIsValidating(false);
      setValidateError("Missing invitation token");
      return;
    }

    let isMounted = true;
    async function validate() {
      try {
        const details = await apiFetch<{
          email: string;
          role: string;
          full_name?: string;
        }>(`/api/v1/auth/invite/${token}`);
        if (isMounted) {
          setInviteDetails(details);
          if (details.full_name) {
            setValue("full_name", details.full_name);
          }
        }
      } catch (err: unknown) {
        if (isMounted) {
          setValidateError(
            err instanceof Error
              ? err.message
              : "Invitation link is invalid, expired, or has already been used.",
          );
        }
      } finally {
        if (isMounted) setIsValidating(false);
      }
    }

    validate();

    return () => {
      isMounted = false;
    };
  }, [token, setValue]);

  if (isValidating) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center p-8">
        <div className="flex flex-col items-center gap-3 text-text-muted">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
          <span className="text-sm">Validating invitation link...</span>
        </div>
      </div>
    );
  }

  if (validateError || !inviteDetails) {
    return (
      <Card className="border-border bg-card shadow-sm text-center">
        <CardHeader className="space-y-3 pb-4">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-destructive/10 text-destructive">
            <ShieldAlert className="h-6 w-6" />
          </div>
          <CardTitle className="text-xl font-semibold tracking-tight text-text">
            Invalid Invitation
          </CardTitle>
          <CardDescription className="text-xs text-text-muted leading-relaxed">
            {validateError || "This invitation link is invalid or has expired."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 pt-0">
          <Button asChild variant="outline" className="w-full h-9 text-xs">
            <Link href="/login">Return to Sign In</Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  const onSubmit = async (data: AcceptInviteFormData) => {
    setIsSubmitting(true);
    setSubmitError(null);

    try {
      const response = await apiFetch<{
        access_token: string;
      }>("/api/v1/auth/accept-invite", {
        method: "POST",
        body: JSON.stringify({
          token,
          full_name: data.full_name,
          password: data.password,
        }),
      });

      setAccessToken(response.access_token);
      await refreshUser();
      // Staff lands on internal dashboard
      router.push("/");
    } catch (err: unknown) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Failed to accept invitation. Please try again.",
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
            <UserCheck className="h-4 w-4" />
          </div>
          <span className="font-bold text-base tracking-tight text-text">
            Bright<span className="text-primary">loop</span>
          </span>
        </div>
        <div className="flex items-center justify-between">
          <CardTitle className="text-xl font-semibold tracking-tight text-text">
            Accept Staff Invitation
          </CardTitle>
          <Badge variant="outline" className="text-xs uppercase font-medium">
            {inviteDetails.role}
          </Badge>
        </div>
        <CardDescription className="text-xs text-text-muted">
          You have been invited to join the internal Brightloop team as{" "}
          <strong>{inviteDetails.email}</strong>.
        </CardDescription>
      </CardHeader>
      <form onSubmit={handleSubmit(onSubmit)}>
        <CardContent className="space-y-3.5 pt-0">
          {submitError && (
            <div
              role="alert"
              className="rounded-md border border-destructive/20 bg-destructive/10 p-3 text-xs text-destructive"
            >
              {submitError}
            </div>
          )}

          <div className="space-y-1">
            <Label
              htmlFor="full_name"
              className="text-xs font-medium text-text"
            >
              Full Name *
            </Label>
            <Input
              id="full_name"
              placeholder="e.g. Alex Morgan"
              disabled={isSubmitting}
              className="h-9 text-sm"
              {...register("full_name")}
            />
            {errors.full_name && (
              <p className="text-[11px] text-destructive">
                {errors.full_name.message}
              </p>
            )}
          </div>

          <div className="space-y-1">
            <Label htmlFor="password" className="text-xs font-medium text-text">
              Set Password *
            </Label>
            <div className="relative">
              <Input
                id="password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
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
              Confirm Password *
            </Label>
            <Input
              id="confirmPassword"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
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
                Creating Staff Account...
              </>
            ) : (
              "Activate Staff Account"
            )}
          </Button>
        </CardContent>
        <CardFooter className="flex justify-center border-t border-border pt-4">
          <Link
            href="/login"
            className="text-xs text-text-muted hover:text-text transition-colors"
          >
            Already have an active account? Sign in
          </Link>
        </CardFooter>
      </form>
    </Card>
  );
}

export default function AcceptInvitePage() {
  return (
    <Suspense
      fallback={
        <Card className="border-border bg-card shadow-sm p-8 text-center flex flex-col items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-primary mb-2" />
          <p className="text-xs text-text-muted">Loading invitation...</p>
        </Card>
      }
    >
      <AcceptInviteContent />
    </Suspense>
  );
}
