"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CheckCircle,
  Pause,
  Play,
  XCircle,
  RefreshCw,
  AlertCircle,
  FileText,
  Calendar,
} from "lucide-react";
import { toast } from "sonner";

import { fetchApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface SubLine {
  id: string;
  product_name: string;
  quantity: number;
  unit_price: string;
  subtotal: string;
  tax_total: string;
  total: string;
}

interface AllowedAction {
  action: string;
  allowed: boolean;
  disabled_reason?: string | null;
}

interface SubscriptionDetail {
  id: string;
  number: string;
  status: string;
  is_paused: boolean;
  start_date: string;
  expiry_date: string;
  plan: {
    id: string;
    name: string;
    billing_period: string;
    price: string;
    pausable: boolean;
    closable: boolean;
    renewable: boolean;
  };
  lines: SubLine[];
  subtotal: string;
  discount_total: string;
  tax_total: string;
  grand_total: string;
  allowed_actions?: AllowedAction[];
  timeline?: any[];
}

export default function PortalSubscriptionDetailPage() {
  const params = useParams();
  const router = useRouter();
  const queryClient = useQueryClient();
  const subId = params.id as string;

  const [isCloseModalOpen, setIsCloseModalOpen] = React.useState(false);
  const [closeReason, setCloseReason] = React.useState("");

  const { data: sub, isLoading, isError, refetch } = useQuery<SubscriptionDetail>({
    queryKey: ["me", "subscriptions", subId],
    queryFn: () => fetchApi<SubscriptionDetail>(`/api/v1/me/subscriptions/${subId}`),
  });

  const acceptMutation = useMutation({
    mutationFn: () => fetchApi(`/api/v1/me/subscriptions/${subId}/accept-quotation`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Quotation accepted! Your subscription is confirmed.");
      queryClient.invalidateQueries({ queryKey: ["me", "subscriptions", subId] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to accept quotation"),
  });

  const pauseMutation = useMutation({
    mutationFn: () => fetchApi(`/api/v1/me/subscriptions/${subId}/pause`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Subscription paused");
      queryClient.invalidateQueries({ queryKey: ["me", "subscriptions", subId] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to pause subscription"),
  });

  const resumeMutation = useMutation({
    mutationFn: () => fetchApi(`/api/v1/me/subscriptions/${subId}/resume`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Subscription resumed");
      queryClient.invalidateQueries({ queryKey: ["me", "subscriptions", subId] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to resume subscription"),
  });

  const closeMutation = useMutation({
    mutationFn: (reason: string) =>
      fetchApi(`/api/v1/me/subscriptions/${subId}/close`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      }),
    onSuccess: () => {
      toast.success("Subscription closed");
      setIsCloseModalOpen(false);
      setCloseReason("");
      queryClient.invalidateQueries({ queryKey: ["me", "subscriptions", subId] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to close subscription"),
  });

  const renewMutation = useMutation({
    mutationFn: () => fetchApi(`/api/v1/me/subscriptions/${subId}/renew`, { method: "POST" }),
    onSuccess: (data: any) => {
      toast.success("Subscription renewal created");
      if (data?.id) {
        router.push(`/portal/subscriptions/${data.id}`);
      } else {
        queryClient.invalidateQueries({ queryKey: ["me", "subscriptions"] });
      }
    },
    onError: (err: any) => toast.error(err.message || "Failed to renew subscription"),
  });

  if (isLoading) {
    return (
      <div className="space-y-4 max-w-4xl mx-auto">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-[400px] w-full rounded-xl" />
      </div>
    );
  }

  if (isError || !sub) {
    return (
      <div className="p-8 text-center text-text-muted">
        <AlertCircle className="h-10 w-10 text-destructive mx-auto mb-2" />
        <h2 className="text-base font-semibold text-text">Subscription Not Found</h2>
        <Button asChild variant="outline" size="sm" className="mt-4">
          <Link href="/portal/subscriptions">Back to Subscriptions</Link>
        </Button>
      </div>
    );
  }

  const isQuotation = sub.status === "quotation";
  const isActive = sub.status === "active";
  const isPaused = sub.is_paused;
  const isClosed = sub.status === "closed";

  return (
    <div className="space-y-6 max-w-4xl mx-auto pb-12">
      {/* Header & Self-service Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <Button asChild variant="ghost" size="sm" className="gap-1.5 w-fit text-text-muted hover:text-text">
          <Link href="/portal/subscriptions">
            <ArrowLeft className="h-4 w-4" />
            Back to Subscriptions
          </Link>
        </Button>

        <div className="flex flex-wrap items-center gap-2">
          {/* Action 1: Accept Quotation */}
          {isQuotation && (
            <Button
              size="sm"
              className="gap-1.5 text-xs bg-emerald-600 hover:bg-emerald-700 text-white"
              onClick={() => acceptMutation.mutate()}
              disabled={acceptMutation.isPending}
            >
              <CheckCircle className="h-3.5 w-3.5" />
              Accept Quotation
            </Button>
          )}

          {/* Action 2: Pause / Resume */}
          {isActive && !isPaused && sub.plan?.pausable && (
            <Button
              size="sm"
              variant="outline"
              className="gap-1.5 text-xs"
              onClick={() => pauseMutation.mutate()}
              disabled={pauseMutation.isPending}
            >
              <Pause className="h-3.5 w-3.5" />
              Pause Plan
            </Button>
          )}

          {isActive && isPaused && sub.plan?.pausable && (
            <Button
              size="sm"
              variant="outline"
              className="gap-1.5 text-xs bg-emerald-500/10 text-emerald-600 border-emerald-500/20"
              onClick={() => resumeMutation.mutate()}
              disabled={resumeMutation.isPending}
            >
              <Play className="h-3.5 w-3.5" />
              Resume Plan
            </Button>
          )}

          {/* Action 3: Renew */}
          {isActive && sub.plan?.renewable && (
            <Button
              size="sm"
              variant="outline"
              className="gap-1.5 text-xs"
              onClick={() => renewMutation.mutate()}
              disabled={renewMutation.isPending}
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Renew
            </Button>
          )}

          {/* Action 4: Close Subscription */}
          {!isClosed && sub.plan?.closable && (
            <Button
              size="sm"
              variant="outline"
              className="gap-1.5 text-xs text-destructive hover:bg-destructive/10"
              onClick={() => setIsCloseModalOpen(true)}
            >
              <XCircle className="h-3.5 w-3.5" />
              Cancel Subscription
            </Button>
          )}
        </div>
      </div>

      {/* Main Details Card */}
      <Card className="border-border bg-surface">
        <CardHeader className="p-6 border-b border-border flex flex-col sm:flex-row justify-between sm:items-center gap-4">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-xl font-bold text-text">{sub.number}</h1>
              <Badge
                variant="outline"
                className={
                  isPaused
                    ? "bg-amber-500/10 text-amber-600 border-amber-500/20"
                    : isActive
                    ? "bg-emerald-500/10 text-emerald-600 border-emerald-500/20"
                    : isQuotation
                    ? "bg-blue-500/10 text-blue-600 border-blue-500/20"
                    : "text-text-muted border-border"
                }
              >
                {isPaused ? "PAUSED" : sub.status.toUpperCase()}
              </Badge>
            </div>
            <p className="text-xs text-text-muted mt-1">Plan: {sub.plan?.name}</p>
          </div>

          <div className="text-left sm:text-right space-y-1 text-xs">
            <div>
              <span className="text-text-muted">Start Date: </span>
              <span className="font-medium text-text">{sub.start_date}</span>
            </div>
            <div>
              <span className="text-text-muted">Renewal / Expiry: </span>
              <span className="font-semibold text-text">{sub.expiry_date}</span>
            </div>
          </div>
        </CardHeader>

        {/* Line Items Table */}
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow className="border-border">
                <TableHead className="text-xs font-semibold">Service Line</TableHead>
                <TableHead className="text-xs font-semibold text-right">Quantity</TableHead>
                <TableHead className="text-xs font-semibold text-right">Rate</TableHead>
                <TableHead className="text-xs font-semibold text-right">Taxes</TableHead>
                <TableHead className="text-xs font-semibold text-right">Total</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sub.lines && sub.lines.length > 0 ? (
                sub.lines.map((l) => (
                  <TableRow key={l.id} className="border-border text-xs">
                    <TableCell className="font-medium text-text">{l.product_name}</TableCell>
                    <TableCell className="text-right text-text-muted">{l.quantity}</TableCell>
                    <TableCell className="text-right text-text-muted">₹{l.unit_price}</TableCell>
                    <TableCell className="text-right text-text-muted">₹{l.tax_total}</TableCell>
                    <TableCell className="text-right font-medium text-text">₹{l.total}</TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={5} className="h-16 text-center text-xs text-text-muted">
                    Base Plan Subscription ({sub.plan?.name})
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>

          {/* Totals */}
          <div className="flex justify-end p-6 border-t border-border">
            <div className="w-56 space-y-1.5 text-xs">
              <div className="flex justify-between text-text-muted">
                <span>Subtotal:</span>
                <span>₹{sub.subtotal}</span>
              </div>
              <div className="flex justify-between text-text-muted">
                <span>Taxes:</span>
                <span>₹{sub.tax_total}</span>
              </div>
              <div className="flex justify-between font-bold text-sm text-text border-t border-border pt-2">
                <span>Recurring Grand Total:</span>
                <span>₹{sub.grand_total}</span>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Close Confirmation Dialog */}
      <Dialog open={isCloseModalOpen} onOpenChange={setIsCloseModalOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-destructive">Cancel Subscription</DialogTitle>
            <DialogDescription className="text-xs text-text-muted">
              Please share the reason for terminating this subscription plan.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-3 py-2 text-xs">
            <Label>Cancellation Reason (Required)</Label>
            <Textarea
              placeholder="e.g. Switched project scope, budget revision, or moving to internal tooling."
              value={closeReason}
              onChange={(e) => setCloseReason(e.target.value)}
              className="text-xs resize-none h-20"
            />
          </div>

          <DialogFooter className="gap-2 sm:gap-0">
            <Button variant="outline" size="sm" onClick={() => setIsCloseModalOpen(false)}>
              Keep Subscription
            </Button>
            <Button
              variant="danger"
              size="sm"
              disabled={!closeReason.trim() || closeMutation.isPending}
              onClick={() => closeMutation.mutate(closeReason.trim())}
            >
              {closeMutation.isPending ? "Cancelling..." : "Confirm Cancellation"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
