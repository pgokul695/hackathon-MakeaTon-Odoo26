"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Eye, EyeOff, Loader2 } from "lucide-react";

import { useAuth } from "@/providers/auth-provider";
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
import { ApiError } from "@/lib/api-client";

const registerFormSchema = z.object({
  full_name: z.string().min(1, "Full name is required").max(120),
  email: z.string().email("Please enter a valid email address"),
  company_name: z.string().max(120).optional(),
  phone: z.string().max(40).optional(),
  password: passwordSchema,
});

type RegisterFormData = z.infer<typeof registerFormSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const { register: registerAuth } = useAuth();

  const [showPassword, setShowPassword] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [serverErrors, setServerErrors] = useState<string[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<RegisterFormData>({
    resolver: zodResolver(registerFormSchema),
    defaultValues: {
      full_name: "",
      email: "",
      company_name: "",
      phone: "",
      password: "",
    },
    mode: "onChange",
  });

  const currentPassword = watch("password") || "";

  const onSubmit = async (data: RegisterFormData) => {
    setIsSubmitting(true);
    setErrorMessage(null);
    setServerErrors([]);

    try {
      await registerAuth({
        email: data.email,
        password: data.password,
        full_name: data.full_name,
        company_name: data.company_name || undefined,
        phone: data.phone || undefined,
      });
      // Registration logs user in as customer -> redirect to customer portal
      router.push("/portal");
    } catch (err: unknown) {
      if (
        err instanceof ApiError &&
        err.code === "VALIDATION_ERROR" &&
        Array.isArray(err.details)
      ) {
        setServerErrors(err.details as string[]);
      } else {
        setErrorMessage(
          err instanceof Error
            ? err.message
            : "Registration failed. Please check the form and try again.",
        );
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Card className="border-border bg-card shadow-sm">
      <CardHeader className="space-y-1.5 pb-4">
        <div className="flex items-center gap-2 mb-1">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary text-primary-foreground font-bold text-sm">
            B
          </div>
          <span className="font-bold text-base tracking-tight text-text">
            Bright<span className="text-primary">loop</span>
          </span>
        </div>
        <CardTitle className="text-xl font-semibold tracking-tight text-text">
          Create Customer Account
        </CardTitle>
        <CardDescription className="text-xs text-text-muted">
          Register to access your Brightloop subscriptions, invoices, and
          billing portal.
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

          {serverErrors.length > 0 && (
            <div
              role="alert"
              className="rounded-md border border-destructive/20 bg-destructive/10 p-3 text-xs text-destructive space-y-1"
            >
              <div className="font-medium">
                Password policy requirements unmet:
              </div>
              <ul className="list-disc list-inside space-y-0.5">
                {serverErrors.map((rule, idx) => (
                  <li key={idx}>{rule}</li>
                ))}
              </ul>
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
              placeholder="e.g. Jane Doe"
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
            <Label htmlFor="email" className="text-xs font-medium text-text">
              Work Email Address *
            </Label>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              placeholder="name@company.com"
              disabled={isSubmitting}
              className="h-9 text-sm"
              {...register("email")}
            />
            {errors.email && (
              <p className="text-[11px] text-destructive">
                {errors.email.message}
              </p>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <Label
                htmlFor="company_name"
                className="text-xs font-medium text-text"
              >
                Company (Optional)
              </Label>
              <Input
                id="company_name"
                placeholder="Acme Corp"
                disabled={isSubmitting}
                className="h-9 text-sm"
                {...register("company_name")}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="phone" className="text-xs font-medium text-text">
                Phone (Optional)
              </Label>
              <Input
                id="phone"
                type="tel"
                placeholder="+1 555-0100"
                disabled={isSubmitting}
                className="h-9 text-sm"
                {...register("phone")}
              />
            </div>
          </div>

          <div className="space-y-1">
            <Label htmlFor="password" className="text-xs font-medium text-text">
              Password *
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

          {/* Live Password Rules Checklist */}
          <PasswordRulesChecklist password={currentPassword} />

          <Button
            type="submit"
            disabled={isSubmitting}
            className="w-full h-9 text-sm font-medium mt-2"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Creating Account...
              </>
            ) : (
              "Create Customer Account"
            )}
          </Button>
        </CardContent>
        <CardFooter className="flex flex-col gap-2 border-t border-border pt-4 text-center">
          <p className="text-xs text-text-muted">
            Already have an account?{" "}
            <Link
              href="/login"
              className="font-medium text-primary hover:underline"
            >
              Sign in
            </Link>
          </p>
        </CardFooter>
      </form>
    </Card>
  );
}
