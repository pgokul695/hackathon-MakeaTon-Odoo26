"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  CreditCard,
  Search,
  CheckCircle,
  AlertTriangle,
  RefreshCw,
  Ban,
  Clock,
  ExternalLink,
  ShieldAlert,
} from "lucide-react";
import { toast } from "sonner";

import { fetchApi } from "@/lib/api";
import { useAuth } from "@/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface PaymentItem {
  id: string;
  invoice_id: string;
  customer_id: string;
  amount: string;
  currency: string;
  method: string;
  payment_date: string;
  reference?: string | null;
  note?: string | null;
  status: string;
  invoice_number?: string | null;
  customer_name?: string | null;
  created_at: string;
}

interface PaymentListResponse {
  items: PaymentItem[];
  next_cursor?: string | null;
  has_more: boolean;
}

interface PaymentReviewItem {
  id: string;
  stripe_event_id: string;
  invoice_id?: string | null;
  reason: string;
  status: string;
  resolved_at?: string | null;
  resolution_notes?: string | null;
  details?: Record<string, any>;
  created_at: string;
}

interface PaymentSummary {
  total_count: number;
  total_amount: string;
  succeeded_count: number;
  succeeded_amount: string;
  voided_count: number;
  voided_amount: string;
  by_method: Record<string, { count: number; amount: string }>;
}

export default function PaymentsPage() {
  const queryClient = useQueryClient();
  const { role } = useAuth();

  const [activeTab, setActiveTab] = React.useState<string>("all");
  const [methodFilter, setMethodFilter] = React.useState<string>("all");
  const [statusFilter, setStatusFilter] = React.useState<string>("all");
  const [searchQuery, setSearchQuery] = React.useState<string>("");

  // Resolve review modal state
  const [isResolveOpen, setIsResolveOpen] = React.useState(false);
  const [selectedReview, setSelectedReview] = React.useState<PaymentReviewItem | null>(null);
  const [resolutionNotes, setResolutionNotes] = React.useState("");

  // Void payment modal state
  const [isVoidOpen, setIsVoidOpen] = React.useState(false);
  const [selectedPayment, setSelectedPayment] = React.useState<PaymentItem | null>(null);
  const [voidReason, setVoidReason] = React.useState("");

  // Fetch summary totals
  const { data: summary } = useQuery<PaymentSummary>({
    queryKey: ["payments", "summary"],
    queryFn: () => fetchApi<PaymentSummary>("/api/v1/payments/summary"),
  });

  // Fetch payments list
  const {
    data: paymentsData,
    isLoading: isLoadingPayments,
    refetch: refetchPayments,
  } = useQuery<PaymentListResponse>({
    queryKey: ["payments", "list", methodFilter, statusFilter, searchQuery],
    queryFn: () => {
      const params = new URLSearchParams();
      if (methodFilter && methodFilter !== "all") params.set("method", methodFilter);
      if (statusFilter && statusFilter !== "all") params.set("status", statusFilter);
      if (searchQuery.trim()) params.set("q", searchQuery.trim());
      return fetchApi<PaymentListResponse>(`/api/v1/payments?${params.toString()}`);
    },
    enabled: activeTab === "all",
  });

  // Fetch reviews list
  const {
    data: reviews = [],
    isLoading: isLoadingReviews,
    refetch: refetchReviews,
  } = useQuery<PaymentReviewItem[]>({
    queryKey: ["payments", "reviews"],
    queryFn: () => fetchApi<PaymentReviewItem[]>("/api/v1/payments/reviews"),
    enabled: activeTab === "reviews",
  });

  // Resolve review mutation
  const resolveMutation = useMutation({
    mutationFn: ({ reviewId, notes }: { reviewId: string; notes: string }) =>
      fetchApi(`/api/v1/payments/reviews/${reviewId}/resolve`, {
        method: "POST",
        body: JSON.stringify({ notes }),
      }),
    onSuccess: () => {
      toast.success("Payment review marked as resolved");
      setIsResolveOpen(false);
      setSelectedReview(null);
      setResolutionNotes("");
      queryClient.invalidateQueries({ queryKey: ["payments", "reviews"] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to resolve review"),
  });

  // Void mutation
  const voidMutation = useMutation({
    mutationFn: ({ paymentId, reason }: { paymentId: string; reason: string }) =>
      fetchApi(`/api/v1/payments/${paymentId}/void`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      }),
    onSuccess: () => {
      toast.success("Payment successfully voided");
      setIsVoidOpen(false);
      setSelectedPayment(null);
      setVoidReason("");
      queryClient.invalidateQueries({ queryKey: ["payments"] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to void payment"),
  });

  const openReviewsCount = reviews.filter((r) => r.status === "open").length;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-text">Payments</h1>
          <p className="text-xs text-text-muted mt-1">
            Reconciled collections across UPI, Stripe, Bank Transfer, Card, and Cash.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              refetchPayments();
              refetchReviews();
            }}
            className="h-8 text-xs gap-1.5"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>
      </div>

      {/* Summary KPI Strip */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Card className="border-border">
            <CardHeader className="p-3 pb-1">
              <CardTitle className="text-xs font-medium text-text-muted">Total Collections</CardTitle>
            </CardHeader>
            <CardContent className="p-3 pt-0">
              <div className="text-lg font-bold text-text">₹{summary.succeeded_amount}</div>
              <div className="text-[11px] text-emerald-600 dark:text-emerald-400">
                {summary.succeeded_count} successful payments
              </div>
            </CardContent>
          </Card>

          <Card className="border-border">
            <CardHeader className="p-3 pb-1">
              <CardTitle className="text-xs font-medium text-text-muted">UPI & Instant</CardTitle>
            </CardHeader>
            <CardContent className="p-3 pt-0">
              <div className="text-lg font-bold text-text">
                ₹{summary.by_method?.upi?.amount || "0.00"}
              </div>
              <div className="text-[11px] text-text-muted">
                {summary.by_method?.upi?.count || 0} transactions
              </div>
            </CardContent>
          </Card>

          <Card className="border-border">
            <CardHeader className="p-3 pb-1">
              <CardTitle className="text-xs font-medium text-text-muted">Stripe & Card</CardTitle>
            </CardHeader>
            <CardContent className="p-3 pt-0">
              <div className="text-lg font-bold text-text">
                ₹{parseFloat(summary.by_method?.stripe?.amount || "0") + parseFloat(summary.by_method?.card?.amount || "0")}
              </div>
              <div className="text-[11px] text-text-muted">
                {(summary.by_method?.stripe?.count || 0) + (summary.by_method?.card?.count || 0)} checkout links & cards
              </div>
            </CardContent>
          </Card>

          <Card className="border-border">
            <CardHeader className="p-3 pb-1">
              <CardTitle className="text-xs font-medium text-text-muted">Voided Entries</CardTitle>
            </CardHeader>
            <CardContent className="p-3 pt-0">
              <div className="text-lg font-bold text-destructive">₹{summary.voided_amount}</div>
              <div className="text-[11px] text-text-muted">{summary.voided_count} voided by admin</div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList className="bg-surface border border-border h-9">
          <TabsTrigger value="all" className="text-xs">
            All Payments
          </TabsTrigger>
          <TabsTrigger value="reviews" className="text-xs relative">
            Needs Review
            {openReviewsCount > 0 && (
              <span className="ml-1.5 flex h-4 w-4 items-center justify-center rounded-full bg-amber-500 text-[10px] font-bold text-white">
                {openReviewsCount}
              </span>
            )}
          </TabsTrigger>
        </TabsList>

        {/* Tab 1: All Payments */}
        <TabsContent value="all" className="space-y-4">
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 bg-surface p-3 rounded-lg border border-border">
            <div className="relative w-full max-w-sm">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-text-muted" />
              <Input
                placeholder="Search reference #, customer, or invoice..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-9 h-9 text-xs bg-background"
              />
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              <div className="flex rounded-md border border-border p-0.5 bg-background text-xs">
                {["all", "upi", "card", "stripe", "bank_transfer", "cash"].map((m) => (
                  <button
                    key={m}
                    onClick={() => setMethodFilter(m)}
                    className={`px-2.5 py-1 rounded capitalize font-medium transition-colors ${
                      methodFilter === m
                        ? "bg-primary text-primary-foreground"
                        : "text-text-muted hover:text-text"
                    }`}
                  >
                    {m === "bank_transfer" ? "Bank" : m}
                  </button>
                ))}
              </div>

              <div className="flex rounded-md border border-border p-0.5 bg-background text-xs">
                {["all", "succeeded", "voided"].map((s) => (
                  <button
                    key={s}
                    onClick={() => setStatusFilter(s)}
                    className={`px-2 py-1 rounded capitalize font-medium transition-colors ${
                      statusFilter === s
                        ? "bg-primary text-primary-foreground"
                        : "text-text-muted hover:text-text"
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-border bg-surface overflow-hidden">
            <Table>
              <TableHeader>
                <TableRow className="border-border">
                  <TableHead className="text-xs font-semibold">Date</TableHead>
                  <TableHead className="text-xs font-semibold">Invoice</TableHead>
                  <TableHead className="text-xs font-semibold">Customer</TableHead>
                  <TableHead className="text-xs font-semibold">Method</TableHead>
                  <TableHead className="text-xs font-semibold text-right">Amount</TableHead>
                  <TableHead className="text-xs font-semibold">Reference</TableHead>
                  <TableHead className="text-xs font-semibold">Status</TableHead>
                  <TableHead className="w-12"></TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {isLoadingPayments ? (
                  Array.from({ length: 5 }).map((_, i) => (
                    <TableRow key={i} className="border-border">
                      <TableCell><Skeleton className="h-4 w-20" /></TableCell>
                      <TableCell><Skeleton className="h-4 w-28" /></TableCell>
                      <TableCell><Skeleton className="h-4 w-32" /></TableCell>
                      <TableCell><Skeleton className="h-4 w-16" /></TableCell>
                      <TableCell><Skeleton className="h-4 w-20 ml-auto" /></TableCell>
                      <TableCell><Skeleton className="h-4 w-24" /></TableCell>
                      <TableCell><Skeleton className="h-5 w-16 rounded-full" /></TableCell>
                      <TableCell><Skeleton className="h-4 w-6" /></TableCell>
                    </TableRow>
                  ))
                ) : !paymentsData?.items?.length ? (
                  <TableRow>
                    <TableCell colSpan={8} className="h-32 text-center text-xs text-text-muted">
                      No payments found matching the selected filters.
                    </TableCell>
                  </TableRow>
                ) : (
                  paymentsData.items.map((pmt) => (
                    <TableRow key={pmt.id} className="border-border hover:bg-surface-elevated/50 text-xs">
                      <TableCell className="text-text-muted">{pmt.payment_date}</TableCell>
                      <TableCell className="font-mono font-medium text-text">
                        <Link href={`/invoices/${pmt.invoice_id}`} className="hover:text-primary hover:underline">
                          {pmt.invoice_number || "Invoice"}
                        </Link>
                      </TableCell>
                      <TableCell className="text-text">{pmt.customer_name || "-"}</TableCell>
                      <TableCell className="uppercase font-medium text-text">{pmt.method}</TableCell>
                      <TableCell className="text-right font-semibold text-text">₹{pmt.amount}</TableCell>
                      <TableCell className="font-mono text-text-muted text-[11px]">{pmt.reference || "-"}</TableCell>
                      <TableCell>
                        {pmt.status === "succeeded" ? (
                          <Badge variant="outline" className="bg-emerald-500/10 text-emerald-600 border-emerald-500/20 text-[10px]">
                            Succeeded
                          </Badge>
                        ) : (
                          <Badge variant="outline" className="bg-destructive/10 text-destructive border-destructive/20 text-[10px]">
                            Voided
                          </Badge>
                        )}
                      </TableCell>
                      <TableCell className="text-right">
                        {role === "admin" && pmt.status === "succeeded" && (
                          <Button
                            variant="ghost"
                            size="sm"
                            className="h-7 text-xs text-destructive hover:bg-destructive/10"
                            onClick={() => {
                              setSelectedPayment(pmt);
                              setIsVoidOpen(true);
                            }}
                          >
                            <Ban className="h-3 w-3 mr-1" />
                            Void
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </TabsContent>

        {/* Tab 2: Needs Review (Webhook Mismatches / Anomalies) */}
        <TabsContent value="reviews" className="space-y-4">
          <div className="rounded-lg border border-border bg-surface overflow-hidden">
            <Table>
              <TableHeader>
                <TableRow className="border-border">
                  <TableHead className="text-xs font-semibold">Reported At</TableHead>
                  <TableHead className="text-xs font-semibold">Stripe Event ID</TableHead>
                  <TableHead className="text-xs font-semibold">Issue Reason</TableHead>
                  <TableHead className="text-xs font-semibold">Status</TableHead>
                  <TableHead className="text-right text-xs font-semibold">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {isLoadingReviews ? (
                  Array.from({ length: 3 }).map((_, i) => (
                    <TableRow key={i} className="border-border">
                      <TableCell><Skeleton className="h-4 w-24" /></TableCell>
                      <TableCell><Skeleton className="h-4 w-32" /></TableCell>
                      <TableCell><Skeleton className="h-4 w-48" /></TableCell>
                      <TableCell><Skeleton className="h-5 w-16" /></TableCell>
                      <TableCell><Skeleton className="h-8 w-20 ml-auto" /></TableCell>
                    </TableRow>
                  ))
                ) : reviews.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={5} className="h-32 text-center text-xs text-text-muted">
                      <CheckCircle className="h-6 w-6 text-emerald-500 mx-auto mb-2" />
                      All webhook payments reconciled cleanly. No unresolved anomalies!
                    </TableCell>
                  </TableRow>
                ) : (
                  reviews.map((rev) => (
                    <TableRow key={rev.id} className="border-border text-xs">
                      <TableCell className="text-text-muted">
                        {new Date(rev.created_at).toLocaleString()}
                      </TableCell>
                      <TableCell className="font-mono text-text-muted text-[11px]">{rev.stripe_event_id}</TableCell>
                      <TableCell className="font-medium text-text">
                        <div className="flex items-center gap-1.5 text-amber-600 dark:text-amber-400">
                          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                          <span>{rev.reason}</span>
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant="outline"
                          className={
                            rev.status === "open"
                              ? "bg-amber-500/10 text-amber-600 border-amber-500/20"
                              : "bg-emerald-500/10 text-emerald-600 border-emerald-500/20"
                          }
                        >
                          {rev.status.toUpperCase()}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        {rev.status === "open" ? (
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-7 text-xs"
                            onClick={() => {
                              setSelectedReview(rev);
                              setIsResolveOpen(true);
                            }}
                          >
                            Resolve Issue
                          </Button>
                        ) : (
                          <span className="text-text-muted text-[11px]">
                            Resolved {rev.resolved_at ? new Date(rev.resolved_at).toLocaleDateString() : ""}
                          </span>
                        )}
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </TabsContent>
      </Tabs>

      {/* Resolve Review Dialog */}
      <Dialog open={isResolveOpen} onOpenChange={setIsResolveOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Resolve Payment Review</DialogTitle>
            <DialogDescription className="text-xs text-text-muted">
              Add staff reconciliation notes and close this webhook review ticket.
            </DialogDescription>
          </DialogHeader>

          {selectedReview && (
            <div className="space-y-4 py-2 text-xs">
              <div className="bg-surface-elevated p-3 rounded border border-border space-y-1">
                <div className="font-semibold text-text">Discrepancy: {selectedReview.reason}</div>
                <div className="text-[11px] text-text-muted font-mono">
                  Event: {selectedReview.stripe_event_id}
                </div>
              </div>

              <div className="space-y-1.5">
                <Label>Resolution Notes</Label>
                <Textarea
                  placeholder="e.g. Verified bank deposit manually, or refunded customer via Stripe dashboard."
                  value={resolutionNotes}
                  onChange={(e) => setResolutionNotes(e.target.value)}
                  className="text-xs resize-none h-20"
                />
              </div>
            </div>
          )}

          <DialogFooter className="gap-2 sm:gap-0">
            <Button variant="outline" size="sm" onClick={() => setIsResolveOpen(false)}>
              Cancel
            </Button>
            <Button
              size="sm"
              disabled={!resolutionNotes.trim() || resolveMutation.isPending}
              onClick={() => {
                if (selectedReview) {
                  resolveMutation.mutate({
                    reviewId: selectedReview.id,
                    notes: resolutionNotes.trim(),
                  });
                }
              }}
            >
              {resolveMutation.isPending ? "Resolving..." : "Mark Resolved"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Admin Void Payment Dialog */}
      <Dialog open={isVoidOpen} onOpenChange={setIsVoidOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-destructive flex items-center gap-2">
              <Ban className="h-5 w-5" />
              Void Payment Entry
            </DialogTitle>
            <DialogDescription className="text-xs text-text-muted">
              Mark this payment as voided. This will reopen the invoice balance and log an audit trail.
            </DialogDescription>
          </DialogHeader>

          {selectedPayment && (
            <div className="space-y-3 py-2 text-xs">
              <div className="p-3 bg-surface-elevated rounded border border-border">
                <p className="font-semibold text-text">
                  Invoice {selectedPayment.invoice_number || "Invoice"} &bull; ₹{selectedPayment.amount}
                </p>
                <p className="text-text-muted text-[11px] mt-0.5">
                  Method: {selectedPayment.method.toUpperCase()} | Ref: {selectedPayment.reference || "None"}
                </p>
              </div>

              <div className="space-y-1.5">
                <Label>Reason for Voiding (Required)</Label>
                <Textarea
                  placeholder="e.g. Transaction reversed by acquiring bank, or entry error."
                  value={voidReason}
                  onChange={(e) => setVoidReason(e.target.value)}
                  className="text-xs resize-none h-20"
                />
              </div>
            </div>
          )}

          <DialogFooter className="gap-2 sm:gap-0">
            <Button variant="outline" size="sm" onClick={() => setIsVoidOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              disabled={!voidReason.trim() || voidMutation.isPending}
              onClick={() => {
                if (selectedPayment) {
                  voidMutation.mutate({
                    paymentId: selectedPayment.id,
                    reason: voidReason.trim(),
                  });
                }
              }}
            >
              {voidMutation.isPending ? "Voiding..." : "Confirm Void"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
