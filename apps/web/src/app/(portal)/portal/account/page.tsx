"use client";

import React, { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Building2, Eye, EyeOff, KeyRound, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { apiFetch } from "@/lib/api-client";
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
import { PageHeader } from "@/components/app/page-header";
import { passwordSchema } from "@/lib/password-policy";
import { PasswordRulesChecklist } from "@/components/auth/password-rules-checklist";

const customerProfileSchema = z.object({
  full_name: z.string().min(1, "Name is required").max(120),
  company_name: z.string().max(120).optional(),
  phone: z.string().max(40).optional(),
  tax_id: z.string().max(50).optional(),
});

type CustomerProfileFormData = z.infer<typeof customerProfileSchema>;

const passwordChangeSchema = z
  .object({
    current_password: z.string().min(1, "Current password is required"),
    new_password: passwordSchema,
    confirm_password: z.string().min(1, "Please confirm your password"),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "New passwords do not match",
    path: ["confirm_password"],
  });

type PasswordChangeFormData = z.infer<typeof passwordChangeSchema>;

export default function PortalAccountPage() {
  const { user, refreshUser } = useAuth();

  const [isUpdatingProfile, setIsUpdatingProfile] = useState(false);
  const [isChangingPassword, setIsChangingPassword] = useState(false);
  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);

  // Profile Form
  const {
    register: registerProfile,
    handleSubmit: handleProfileSubmit,
    formState: { errors: profileErrors },
  } = useForm<CustomerProfileFormData>({
    resolver: zodResolver(customerProfileSchema),
    values: {
      full_name: user?.full_name || "",
      company_name: user?.customer_profile?.company_name || "",
      phone: user?.customer_profile?.phone || "",
      tax_id: user?.customer_profile?.tax_id || "",
    },
  });

  // Password Form
  const {
    register: registerPassword,
    handleSubmit: handlePasswordSubmit,
    reset: resetPasswordForm,
    watch: watchPassword,
    formState: { errors: passwordErrors },
  } = useForm<PasswordChangeFormData>({
    resolver: zodResolver(passwordChangeSchema),
    defaultValues: {
      current_password: "",
      new_password: "",
      confirm_password: "",
    },
    mode: "onChange",
  });

  const newPasswordValue = watchPassword("new_password") || "";

  const onUpdateProfile = async (data: CustomerProfileFormData) => {
    setIsUpdatingProfile(true);
    try {
      await apiFetch("/api/v1/me", {
        method: "PATCH",
        body: JSON.stringify(data),
      });
      await refreshUser();
      toast.success("Profile and billing contact updated");
    } catch (err: unknown) {
      toast.error(
        err instanceof Error ? err.message : "Failed to update profile",
      );
    } finally {
      setIsUpdatingProfile(false);
    }
  };

  const onChangePassword = async (data: PasswordChangeFormData) => {
    setIsChangingPassword(true);
    try {
      await apiFetch("/api/v1/me/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: data.current_password,
          new_password: data.new_password,
        }),
      });
      resetPasswordForm();
      toast.success("Password changed successfully");
    } catch (err: unknown) {
      toast.error(
        err instanceof Error ? err.message : "Failed to change password",
      );
    } finally {
      setIsChangingPassword(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Account & Billing Information"
        description="Manage company details, tax registration, and security credentials."
        badge={<Badge variant="secondary">Customer Portal</Badge>}
      />

      <div className="grid gap-6">
        {/* Customer Information Card */}
        <Card className="border-border bg-card shadow-xs">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Building2 className="h-5 w-5 text-primary" />
              <CardTitle className="text-base font-semibold text-text">
                Billing Entity & Contact
              </CardTitle>
            </div>
            <CardDescription className="text-xs text-text-muted">
              These details appear on your subscription invoices and tax
              receipts.
            </CardDescription>
          </CardHeader>
          <form onSubmit={handleProfileSubmit(onUpdateProfile)}>
            <CardContent className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label
                    htmlFor="full_name"
                    className="text-xs font-medium text-text"
                  >
                    Primary Contact Name *
                  </Label>
                  <Input
                    id="full_name"
                    disabled={isUpdatingProfile}
                    className="h-9 text-sm"
                    {...registerProfile("full_name")}
                  />
                  {profileErrors.full_name && (
                    <p className="text-[11px] text-destructive">
                      {profileErrors.full_name.message}
                    </p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label
                    htmlFor="email"
                    className="text-xs font-medium text-text"
                  >
                    Registered Email Address
                  </Label>
                  <Input
                    id="email"
                    type="email"
                    value={user?.email || ""}
                    disabled
                    readOnly
                    className="h-9 text-sm bg-surface-raised cursor-not-allowed text-text-muted"
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <Label
                    htmlFor="company_name"
                    className="text-xs font-medium text-text"
                  >
                    Company Name
                  </Label>
                  <Input
                    id="company_name"
                    placeholder="Acme Inc."
                    disabled={isUpdatingProfile}
                    className="h-9 text-sm"
                    {...registerProfile("company_name")}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label
                    htmlFor="phone"
                    className="text-xs font-medium text-text"
                  >
                    Billing Phone
                  </Label>
                  <Input
                    id="phone"
                    type="tel"
                    placeholder="+1 (555) 0100"
                    disabled={isUpdatingProfile}
                    className="h-9 text-sm"
                    {...registerProfile("phone")}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label
                    htmlFor="tax_id"
                    className="text-xs font-medium text-text"
                  >
                    Tax ID / GSTIN
                  </Label>
                  <Input
                    id="tax_id"
                    placeholder="e.g. 29ABCDE1234F1Z5"
                    disabled={isUpdatingProfile}
                    className="h-9 text-sm"
                    {...registerProfile("tax_id")}
                  />
                </div>
              </div>
            </CardContent>
            <CardFooter className="flex justify-end border-t border-border pt-4">
              <Button
                type="submit"
                disabled={isUpdatingProfile}
                className="h-8 text-xs font-medium"
              >
                {isUpdatingProfile ? (
                  <>
                    <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                    Saving...
                  </>
                ) : (
                  "Save Changes"
                )}
              </Button>
            </CardFooter>
          </form>
        </Card>

        {/* Change Password Card */}
        <Card className="border-border bg-card shadow-xs">
          <CardHeader>
            <div className="flex items-center gap-2">
              <KeyRound className="h-5 w-5 text-primary" />
              <CardTitle className="text-base font-semibold text-text">
                Update Password
              </CardTitle>
            </div>
            <CardDescription className="text-xs text-text-muted">
              Keep your customer account secure by choosing a password
              satisfying the security policy.
            </CardDescription>
          </CardHeader>
          <form onSubmit={handlePasswordSubmit(onChangePassword)}>
            <CardContent className="space-y-4">
              <div className="space-y-1.5 max-w-md">
                <Label
                  htmlFor="current_password"
                  className="text-xs font-medium text-text"
                >
                  Current Password
                </Label>
                <div className="relative">
                  <Input
                    id="current_password"
                    type={showCurrentPassword ? "text" : "password"}
                    disabled={isChangingPassword}
                    className="h-9 pr-9 text-sm"
                    {...registerPassword("current_password")}
                  />
                  <button
                    type="button"
                    onClick={() => setShowCurrentPassword((prev) => !prev)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-text-muted hover:text-text focus:outline-hidden"
                    aria-label={
                      showCurrentPassword ? "Hide password" : "Show password"
                    }
                  >
                    {showCurrentPassword ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                </div>
                {passwordErrors.current_password && (
                  <p className="text-[11px] text-destructive">
                    {passwordErrors.current_password.message}
                  </p>
                )}
              </div>

              <div className="grid gap-4 sm:grid-cols-2 max-w-2xl">
                <div className="space-y-1.5">
                  <Label
                    htmlFor="new_password"
                    className="text-xs font-medium text-text"
                  >
                    New Password
                  </Label>
                  <div className="relative">
                    <Input
                      id="new_password"
                      type={showNewPassword ? "text" : "password"}
                      disabled={isChangingPassword}
                      className="h-9 pr-9 text-sm"
                      {...registerPassword("new_password")}
                    />
                    <button
                      type="button"
                      onClick={() => setShowNewPassword((prev) => !prev)}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 text-text-muted hover:text-text focus:outline-hidden"
                      aria-label={
                        showNewPassword ? "Hide password" : "Show password"
                      }
                    >
                      {showNewPassword ? (
                        <EyeOff className="h-4 w-4" />
                      ) : (
                        <Eye className="h-4 w-4" />
                      )}
                    </button>
                  </div>
                  {passwordErrors.new_password && (
                    <p className="text-[11px] text-destructive">
                      {passwordErrors.new_password.message}
                    </p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label
                    htmlFor="confirm_password"
                    className="text-xs font-medium text-text"
                  >
                    Confirm New Password
                  </Label>
                  <Input
                    id="confirm_password"
                    type={showNewPassword ? "text" : "password"}
                    disabled={isChangingPassword}
                    className="h-9 text-sm"
                    {...registerPassword("confirm_password")}
                  />
                  {passwordErrors.confirm_password && (
                    <p className="text-[11px] text-destructive">
                      {passwordErrors.confirm_password.message}
                    </p>
                  )}
                </div>
              </div>

              <div className="max-w-md pt-1">
                <PasswordRulesChecklist password={newPasswordValue} />
              </div>
            </CardContent>
            <CardFooter className="flex justify-end border-t border-border pt-4">
              <Button
                type="submit"
                disabled={isChangingPassword}
                className="h-8 text-xs font-medium"
              >
                {isChangingPassword ? (
                  <>
                    <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                    Updating...
                  </>
                ) : (
                  "Change Password"
                )}
              </Button>
            </CardFooter>
          </form>
        </Card>
      </div>
    </div>
  );
}
