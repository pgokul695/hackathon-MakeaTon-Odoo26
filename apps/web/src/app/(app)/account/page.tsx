"use client";

import React, { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  LogOut,
  ShieldCheck,
  User,
} from "lucide-react";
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

const profileSchema = z.object({
  full_name: z.string().min(1, "Name is required").max(120),
});

type ProfileFormData = z.infer<typeof profileSchema>;

const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, "Current password is required"),
    new_password: passwordSchema,
    confirm_password: z.string().min(1, "Please confirm your new password"),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "New passwords do not match",
    path: ["confirm_password"],
  });

type ChangePasswordFormData = z.infer<typeof changePasswordSchema>;

export default function AccountPage() {
  const { user, role, logoutAll, refreshUser } = useAuth();

  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [isUpdatingProfile, setIsUpdatingProfile] = useState(false);
  const [isChangingPassword, setIsChangingPassword] = useState(false);
  const [isLoggingOutAll, setIsLoggingOutAll] = useState(false);

  // Profile Form
  const {
    register: registerProfile,
    handleSubmit: handleSubmitProfile,
    formState: { errors: profileErrors },
  } = useForm<ProfileFormData>({
    resolver: zodResolver(profileSchema),
    values: {
      full_name: user?.full_name || "",
    },
  });

  // Password Form
  const {
    register: registerPassword,
    handleSubmit: handleSubmitPassword,
    reset: resetPasswordForm,
    watch: watchPassword,
    formState: { errors: passwordErrors },
  } = useForm<ChangePasswordFormData>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: {
      current_password: "",
      new_password: "",
      confirm_password: "",
    },
    mode: "onChange",
  });

  const newPasswordValue = watchPassword("new_password") || "";

  const onUpdateProfile = async (data: ProfileFormData) => {
    setIsUpdatingProfile(true);
    try {
      await apiFetch("/api/v1/me", {
        method: "PATCH",
        body: JSON.stringify({ full_name: data.full_name }),
      });
      await refreshUser();
      toast.success("Profile updated successfully");
    } catch (err: unknown) {
      toast.error(
        err instanceof Error ? err.message : "Failed to update profile",
      );
    } finally {
      setIsUpdatingProfile(false);
    }
  };

  const onChangePassword = async (data: ChangePasswordFormData) => {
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
      toast.success(
        "Password changed successfully. Other sessions have been signed out.",
      );
    } catch (err: unknown) {
      toast.error(
        err instanceof Error ? err.message : "Failed to change password",
      );
    } finally {
      setIsChangingPassword(false);
    }
  };

  const onSignOutAll = async () => {
    if (!confirm("Are you sure you want to sign out of all devices?")) return;
    setIsLoggingOutAll(true);
    try {
      await logoutAll();
    } catch (err: unknown) {
      toast.error(
        err instanceof Error
          ? err.message
          : "Failed to sign out of all devices",
      );
      setIsLoggingOutAll(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <PageHeader
        title="Account Profile"
        description="Manage your personal details, credentials, and security preferences."
      />

      <div className="grid gap-6">
        {/* Profile Card */}
        <Card className="border-border bg-card shadow-xs">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <User className="h-5 w-5 text-primary" />
                <CardTitle className="text-base font-semibold text-text">
                  Personal Information
                </CardTitle>
              </div>
              {role && (
                <Badge
                  variant="outline"
                  className="text-xs uppercase font-semibold"
                >
                  {role}
                </Badge>
              )}
            </div>
            <CardDescription className="text-xs text-text-muted">
              Update your display name. Email address is managed by workspace
              administrators.
            </CardDescription>
          </CardHeader>
          <form onSubmit={handleSubmitProfile(onUpdateProfile)}>
            <CardContent className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label
                    htmlFor="full_name"
                    className="text-xs font-medium text-text"
                  >
                    Full Name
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
                    Email Address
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
                Change Password
              </CardTitle>
            </div>
            <CardDescription className="text-xs text-text-muted">
              Ensure your new password satisfies the Brightloop password policy.
            </CardDescription>
          </CardHeader>
          <form onSubmit={handleSubmitPassword(onChangePassword)}>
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

              {/* Password Rules Checklist */}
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
                    Updating Password...
                  </>
                ) : (
                  "Update Password"
                )}
              </Button>
            </CardFooter>
          </form>
        </Card>

        {/* Security & Sessions Card */}
        <Card className="border-border bg-card shadow-xs">
          <CardHeader>
            <div className="flex items-center gap-2 text-destructive">
              <ShieldCheck className="h-5 w-5" />
              <CardTitle className="text-base font-semibold text-text">
                Session Security
              </CardTitle>
            </div>
            <CardDescription className="text-xs text-text-muted">
              Revoke all active refresh sessions across all computers, tablets,
              and phones.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-text-muted leading-relaxed max-w-xl">
              If you suspect unauthorized access or have signed in from a shared
              computer, you can terminate all other active login sessions
              immediately.
            </p>
          </CardContent>
          <CardFooter className="flex justify-start border-t border-border pt-4">
            <Button
              type="button"
              variant="danger"
              onClick={onSignOutAll}
              disabled={isLoggingOutAll}
              className="h-8 text-xs font-medium"
            >
              {isLoggingOutAll ? (
                <>
                  <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                  Signing out...
                </>
              ) : (
                <>
                  <LogOut className="mr-2 h-3.5 w-3.5" />
                  Sign Out of All Devices
                </>
              )}
            </Button>
          </CardFooter>
        </Card>
      </div>
    </div>
  );
}
