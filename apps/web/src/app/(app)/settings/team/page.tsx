"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { formatDistanceToNow, parseISO } from "date-fns";
import {
  AlertTriangle,
  Clock,
  Loader2,
  Plus,
  RefreshCw,
  Trash2,
  UserCheck,
  UserX,
} from "lucide-react";
import { toast } from "sonner";

import { apiFetch } from "@/lib/api-client";
import { useAuth } from "@/providers/auth-provider";
import { RequireRole } from "@/components/auth/require-role";
import { PageHeader } from "@/components/app/page-header";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

interface TeamUser {
  id: string;
  email: string;
  full_name: string;
  role: "admin" | "staff" | "customer";
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
}

interface Invitation {
  id: string;
  email: string;
  role: string;
  full_name?: string | null;
  expires_at: string;
  accepted_at?: string | null;
  revoked_at?: string | null;
  created_at: string;
}

export default function TeamSettingsPage() {
  return (
    <RequireRole roles={["admin"]}>
      <TeamManagementContent />
    </RequireRole>
  );
}

function TeamManagementContent() {
  const { user: currentUser } = useAuth();

  const {
    data: teamData,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: ["admin", "team"],
    queryFn: async () => {
      const [usersData, invitesData] = await Promise.all([
        apiFetch<{ items: TeamUser[] }>("/api/v1/admin/users?limit=100"),
        apiFetch<Invitation[]>("/api/v1/admin/staff/invitations"),
      ]);
      const teamOnly = usersData.items.filter(
        (u) => u.role === "admin" || u.role === "staff",
      );
      return {
        users: teamOnly,
        invitations: invitesData,
      };
    },
  });

  const users = teamData?.users ?? [];
  const invitations = teamData?.invitations ?? [];

  // Invite Dialog State
  const [isInviteOpen, setIsInviteOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteName, setInviteName] = useState("");
  const [isInviting, setIsInviting] = useState(false);
  const [inviteError, setInviteError] = useState<string | null>(null);

  // Deactivate/Activate Confirmation Dialog State
  const [targetUser, setTargetUser] = useState<TeamUser | null>(null);
  const [confirmAction, setConfirmAction] = useState<
    "deactivate" | "activate" | null
  >(null);
  const [isActionPending, setIsActionPending] = useState(false);

  // Count active administrators to enforce protection
  const activeAdminCount = users.filter(
    (u) => u.role === "admin" && u.is_active,
  ).length;

  const handleSendInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsInviting(true);
    setInviteError(null);

    try {
      await apiFetch("/api/v1/admin/staff/invitations", {
        method: "POST",
        body: JSON.stringify({
          email: inviteEmail.trim(),
          full_name: inviteName.trim() || undefined,
        }),
      });
      toast.success(`Invitation sent to ${inviteEmail}`);
      setIsInviteOpen(false);
      setInviteEmail("");
      setInviteName("");
      void refetch();
    } catch (err: unknown) {
      setInviteError(
        err instanceof Error ? err.message : "Failed to send invitation",
      );
    } finally {
      setIsInviting(false);
    }
  };

  const handleResendInvite = async (invitationId: string, email: string) => {
    try {
      await apiFetch(`/api/v1/admin/staff/invitations/${invitationId}/resend`, {
        method: "POST",
      });
      toast.success(`Invitation resent to ${email}`);
      void refetch();
    } catch (err: unknown) {
      toast.error(
        err instanceof Error ? err.message : "Failed to resend invitation",
      );
    }
  };

  const handleRevokeInvite = async (invitationId: string) => {
    try {
      await apiFetch(`/api/v1/admin/staff/invitations/${invitationId}`, {
        method: "DELETE",
      });
      toast.success("Invitation revoked");
      void refetch();
    } catch (err: unknown) {
      toast.error(
        err instanceof Error ? err.message : "Failed to revoke invitation",
      );
    }
  };

  const handleConfirmToggleActive = async () => {
    if (!targetUser || !confirmAction) return;
    setIsActionPending(true);

    try {
      if (confirmAction === "deactivate") {
        await apiFetch(`/api/v1/admin/users/${targetUser.id}/deactivate`, {
          method: "POST",
        });
        toast.success(`User ${targetUser.email} has been deactivated`);
      } else {
        await apiFetch(`/api/v1/admin/users/${targetUser.id}/activate`, {
          method: "POST",
        });
        toast.success(`User ${targetUser.email} has been activated`);
      }
      setTargetUser(null);
      setConfirmAction(null);
      void refetch();
    } catch (err: unknown) {
      toast.error(
        err instanceof Error
          ? err.message
          : `Failed to ${confirmAction || "update"} user`,
      );
    } finally {
      setIsActionPending(false);
    }
  };

  const pendingInvitations = invitations.filter(
    (i) => !i.accepted_at && !i.revoked_at,
  );

  return (
    <TooltipProvider delayDuration={150}>
      <div className="space-y-6 max-w-5xl mx-auto">
        <PageHeader
          title="Team & Permissions"
          description="Manage workspace administrators, internal staff members, and invitations."
          actions={
            <Button
              onClick={() => setIsInviteOpen(true)}
              size="sm"
              className="h-8 text-xs font-medium gap-1.5"
            >
              <Plus className="h-3.5 w-3.5" />
              <span>Invite Staff Member</span>
            </Button>
          }
        />

        <Tabs defaultValue="members" className="w-full">
          <TabsList className="mb-4">
            <TabsTrigger value="members" className="text-xs">
              Staff & Admins ({users.length})
            </TabsTrigger>
            <TabsTrigger value="invitations" className="text-xs">
              Pending Invitations ({pendingInvitations.length})
            </TabsTrigger>
          </TabsList>

          {/* Members Tab */}
          <TabsContent value="members">
            <Card className="border-border bg-card shadow-xs">
              <CardHeader className="pb-3">
                <CardTitle className="text-base font-semibold text-text">
                  Team Members
                </CardTitle>
                <CardDescription className="text-xs text-text-muted">
                  Users with access to the internal workspace. Public customer
                  accounts are excluded.
                </CardDescription>
              </CardHeader>
              <CardContent className="p-0">
                {isLoading ? (
                  <div className="flex h-32 items-center justify-center text-text-muted">
                    <Loader2 className="h-5 w-5 animate-spin mr-2 text-primary" />
                    <span className="text-xs">Loading team members...</span>
                  </div>
                ) : users.length === 0 ? (
                  <div className="p-8 text-center text-xs text-text-muted">
                    No team members found.
                  </div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead className="text-xs font-semibold">
                          User
                        </TableHead>
                        <TableHead className="text-xs font-semibold">
                          Role
                        </TableHead>
                        <TableHead className="text-xs font-semibold">
                          Status
                        </TableHead>
                        <TableHead className="text-xs font-semibold">
                          Last Login
                        </TableHead>
                        <TableHead className="text-right text-xs font-semibold">
                          Actions
                        </TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {users.map((member) => {
                        const isSelf = currentUser?.id === member.id;
                        const isLastAdmin =
                          member.role === "admin" &&
                          member.is_active &&
                          activeAdminCount <= 1;

                        const cannotDeactivate = isSelf || isLastAdmin;
                        const disabledReason = isSelf
                          ? "You cannot deactivate your own account"
                          : isLastAdmin
                            ? "Cannot deactivate the last active administrator"
                            : null;

                        return (
                          <TableRow key={member.id} className="text-xs">
                            <TableCell className="py-3">
                              <div className="font-medium text-text">
                                {member.full_name}
                                {isSelf && (
                                  <span className="ml-2 text-[10px] text-text-muted font-normal">
                                    (You)
                                  </span>
                                )}
                              </div>
                              <div className="text-[11px] text-text-muted">
                                {member.email}
                              </div>
                            </TableCell>
                            <TableCell>
                              <Badge
                                variant={
                                  member.role === "admin"
                                    ? "default"
                                    : "secondary"
                                }
                                className="text-[10px] uppercase font-bold"
                              >
                                {member.role}
                              </Badge>
                            </TableCell>
                            <TableCell>
                              {member.is_active ? (
                                <span className="inline-flex items-center gap-1.5 text-success font-medium text-[11px]">
                                  <span className="h-1.5 w-1.5 rounded-full bg-success" />
                                  Active
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1.5 text-text-muted font-medium text-[11px]">
                                  <span className="h-1.5 w-1.5 rounded-full bg-border" />
                                  Deactivated
                                </span>
                              )}
                            </TableCell>
                            <TableCell className="text-text-muted text-[11px]">
                              {member.last_login_at
                                ? `${formatDistanceToNow(parseISO(member.last_login_at))} ago`
                                : "Never"}
                            </TableCell>
                            <TableCell className="text-right">
                              {member.is_active ? (
                                cannotDeactivate ? (
                                  <Tooltip>
                                    <TooltipTrigger asChild>
                                      <span>
                                        <Button
                                          variant="ghost"
                                          size="sm"
                                          disabled
                                          className="h-7 text-xs text-text-muted"
                                        >
                                          <UserX className="h-3.5 w-3.5 mr-1" />
                                          Deactivate
                                        </Button>
                                      </span>
                                    </TooltipTrigger>
                                    <TooltipContent
                                      side="left"
                                      className="text-xs"
                                    >
                                      {disabledReason}
                                    </TooltipContent>
                                  </Tooltip>
                                ) : (
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => {
                                      setTargetUser(member);
                                      setConfirmAction("deactivate");
                                    }}
                                    className="h-7 text-xs text-destructive hover:text-destructive hover:bg-destructive/10"
                                  >
                                    <UserX className="h-3.5 w-3.5 mr-1" />
                                    Deactivate
                                  </Button>
                                )
                              ) : (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => {
                                    setTargetUser(member);
                                    setConfirmAction("activate");
                                  }}
                                  className="h-7 text-xs text-success hover:text-success hover:bg-success/10"
                                >
                                  <UserCheck className="h-3.5 w-3.5 mr-1" />
                                  Reactivate
                                </Button>
                              )}
                            </TableCell>
                          </TableRow>
                        );
                      })}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Pending Invitations Tab */}
          <TabsContent value="invitations">
            <Card className="border-border bg-card shadow-xs">
              <CardHeader className="pb-3">
                <CardTitle className="text-base font-semibold text-text">
                  Pending Staff Invitations
                </CardTitle>
                <CardDescription className="text-xs text-text-muted">
                  Invitations remain active for 7 days. Once accepted, the staff
                  member joins the workspace.
                </CardDescription>
              </CardHeader>
              <CardContent className="p-0">
                {isLoading ? (
                  <div className="flex h-32 items-center justify-center text-text-muted">
                    <Loader2 className="h-5 w-5 animate-spin mr-2 text-primary" />
                    <span className="text-xs">Loading invitations...</span>
                  </div>
                ) : pendingInvitations.length === 0 ? (
                  <div className="p-8 text-center text-xs text-text-muted">
                    No pending invitations. Click &quot;Invite Staff
                    Member&quot; to invite someone.
                  </div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead className="text-xs font-semibold">
                          Invitee Email
                        </TableHead>
                        <TableHead className="text-xs font-semibold">
                          Name
                        </TableHead>
                        <TableHead className="text-xs font-semibold">
                          Expires
                        </TableHead>
                        <TableHead className="text-right text-xs font-semibold">
                          Actions
                        </TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {pendingInvitations.map((invite) => {
                        const isExpired =
                          new Date(invite.expires_at) <= new Date();
                        return (
                          <TableRow key={invite.id} className="text-xs">
                            <TableCell className="font-medium text-text py-3">
                              {invite.email}
                            </TableCell>
                            <TableCell className="text-text-muted">
                              {invite.full_name || "—"}
                            </TableCell>
                            <TableCell>
                              {isExpired ? (
                                <Badge variant="danger" className="text-[10px]">
                                  Expired
                                </Badge>
                              ) : (
                                <span className="inline-flex items-center gap-1 text-text-muted text-[11px]">
                                  <Clock className="h-3 w-3" />
                                  {formatDistanceToNow(
                                    parseISO(invite.expires_at),
                                    { addSuffix: true },
                                  )}
                                </span>
                              )}
                            </TableCell>
                            <TableCell className="text-right space-x-1">
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() =>
                                  handleResendInvite(invite.id, invite.email)
                                }
                                className="h-7 text-xs text-primary hover:bg-primary/10"
                              >
                                <RefreshCw className="h-3.5 w-3.5 mr-1" />
                                Resend
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleRevokeInvite(invite.id)}
                                className="h-7 text-xs text-destructive hover:bg-destructive/10"
                              >
                                <Trash2 className="h-3.5 w-3.5 mr-1" />
                                Revoke
                              </Button>
                            </TableCell>
                          </TableRow>
                        );
                      })}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>

        {/* Invite Dialog */}
        <Dialog open={isInviteOpen} onOpenChange={setIsInviteOpen}>
          <DialogContent className="sm:max-w-md">
            <form onSubmit={handleSendInvite}>
              <DialogHeader>
                <DialogTitle className="text-base font-semibold">
                  Invite Staff Member
                </DialogTitle>
                <DialogDescription className="text-xs text-text-muted">
                  Send an email invitation link to add an internal team member
                  with staff permissions.
                </DialogDescription>
              </DialogHeader>

              <div className="space-y-3.5 py-4">
                {inviteError && (
                  <div className="rounded-md border border-destructive/20 bg-destructive/10 p-2.5 text-xs text-destructive">
                    {inviteError}
                  </div>
                )}

                <div className="space-y-1">
                  <Label htmlFor="invite_email" className="text-xs font-medium">
                    Work Email Address *
                  </Label>
                  <Input
                    id="invite_email"
                    type="email"
                    placeholder="colleague@brightloop.software"
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                    required
                    disabled={isInviting}
                    className="h-9 text-sm"
                  />
                </div>

                <div className="space-y-1">
                  <Label htmlFor="invite_name" className="text-xs font-medium">
                    Full Name (Optional)
                  </Label>
                  <Input
                    id="invite_name"
                    placeholder="e.g. Alex Morgan"
                    value={inviteName}
                    onChange={(e) => setInviteName(e.target.value)}
                    disabled={isInviting}
                    className="h-9 text-sm"
                  />
                </div>
              </div>

              <DialogFooter>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setIsInviteOpen(false)}
                  disabled={isInviting}
                  className="h-8 text-xs"
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  disabled={isInviting || !inviteEmail.trim()}
                  className="h-8 text-xs font-medium"
                >
                  {isInviting ? (
                    <>
                      <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                      Sending Invite...
                    </>
                  ) : (
                    "Send Invitation"
                  )}
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>

        {/* Deactivate / Reactivate Confirmation Dialog */}
        <Dialog
          open={targetUser !== null}
          onOpenChange={(open) => {
            if (!open) {
              setTargetUser(null);
              setConfirmAction(null);
            }
          }}
        >
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-5 w-5 text-warning" />
                <DialogTitle className="text-base font-semibold">
                  Confirm Account{" "}
                  {confirmAction === "deactivate"
                    ? "Deactivation"
                    : "Reactivation"}
                </DialogTitle>
              </div>
              <DialogDescription className="text-xs text-text-muted leading-relaxed pt-2">
                {confirmAction === "deactivate" ? (
                  <>
                    Are you sure you want to deactivate{" "}
                    <strong>{targetUser?.email}</strong>? All active sessions
                    will be terminated immediately, and they will be blocked
                    from logging in.
                  </>
                ) : (
                  <>
                    Are you sure you want to reactivate{" "}
                    <strong>{targetUser?.email}</strong>? They will regain
                    access to their workspace account.
                  </>
                )}
              </DialogDescription>
            </DialogHeader>

            <DialogFooter className="mt-4">
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setTargetUser(null);
                  setConfirmAction(null);
                }}
                disabled={isActionPending}
                className="h-8 text-xs"
              >
                Cancel
              </Button>
              <Button
                variant={confirmAction === "deactivate" ? "danger" : "default"}
                size="sm"
                onClick={handleConfirmToggleActive}
                disabled={isActionPending}
                className="h-8 text-xs font-medium"
              >
                {isActionPending ? (
                  <>
                    <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                    Processing...
                  </>
                ) : confirmAction === "deactivate" ? (
                  "Deactivate User"
                ) : (
                  "Reactivate User"
                )}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </TooltipProvider>
  );
}
