"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useAuth } from "@/providers/auth-provider";
import {
  fetchSubscription,
  sendQuotation,
  extendValidity,
  confirmSubscription,
  activateSubscription,
  pauseSubscription,
  resumeSubscription,
  closeSubscription,
  cancelSubscription,
  renewSubscription,
  changeSubscriptionLines,
  deleteDraftSubscription,
  SubscriptionDetail,
} from "@/lib/subscriptions-api";
import { fetchProducts, ProductItem } from "@/lib/catalog-api";
import { StatusStepper } from "@/components/subscriptions/status-stepper";
import { EventTimeline } from "@/components/subscriptions/event-timeline";
import { LinesEditor, EditorLineState } from "@/components/subscriptions/lines-editor";
import { PricingPanel } from "@/components/subscriptions/pricing-panel";
import { StatusBadge } from "@/components/app/status-badge";
import { Money } from "@/components/app/money";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  ChevronLeft,
  Calendar,
  Send,
  CheckCircle2,
  Play,
  Pause,
  XCircle,
  RotateCw,
  Edit,
  Trash2,
  CalendarClock,
  Building,
  Mail,
  Phone,
  Layers,
  CreditCard,
  ExternalLink,
  ShieldAlert,
  Info,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";

export default function SubscriptionDetailPage() {
  const params = useParams<{ id: string }>();
  const subscriptionId = params?.id as string;
  const router = useRouter();
  const queryClient = useQueryClient();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("subscription:write");
  const canConfirm = hasPermission("subscription:confirm");
  const canClose = hasPermission("subscription:close");

  // Query Subscription Details
  const {
    data: sub,
    isLoading,
    error,
  } = useQuery({
    queryKey: ["subscription", subscriptionId],
    queryFn: () => fetchSubscription(subscriptionId),
    enabled: Boolean(subscriptionId),
  });

  // Query active products for the change lines dialog
  const { data: productsData } = useQuery({
    queryKey: ["products", "active"],
    queryFn: () => fetchProducts({ is_active: true, limit: 100 }),
    enabled: Boolean(sub),
  });
  const activeProducts = productsData?.items ?? [];

  // Dialog States
  const [sendQuoteOpen, setSendQuoteOpen] = React.useState(false);
  const [sendQuoteEmail, setSendQuoteEmail] = React.useState(true);

  const [extendValidityOpen, setExtendValidityOpen] = React.useState(false);
  const [newValidUntil, setNewValidUntil] = React.useState("");

  const [pauseOpen, setPauseOpen] = React.useState(false);
  const [pauseReason, setPauseReason] = React.useState("");

  const [closeOpen, setCloseOpen] = React.useState(false);
  const [closeReason, setCloseReason] = React.useState("completed");
  const [closeNote, setCloseNote] = React.useState("");

  const [cancelOpen, setCancelOpen] = React.useState(false);
  const [cancelReason, setCancelReason] = React.useState("");

  const [changeLinesOpen, setChangeLinesOpen] = React.useState(false);
  const [changeLinesState, setChangeLinesState] = React.useState<EditorLineState[]>([]);
  const [changeLinesReason, setChangeLinesReason] = React.useState("");

  const [deleteOpen, setDeleteOpen] = React.useState(false);

  // Initialize change lines editor state from current sub
  const openChangeLinesDialog = () => {
    if (!sub) return;
    const initialLines: EditorLineState[] = sub.lines.map((l, i) => ({
      product_id: l.product_id,
      quantity: l.quantity,
      unit_price_override: l.unit_price,
      selected_variant_ids: l.selected_variants ? l.selected_variants.map((v) => v.id) : [],
      sort_order: i,
    }));
    setChangeLinesState(initialLines);
    setChangeLinesReason("");
    setChangeLinesOpen(true);
  };

  // Generic mutation helper
  const executeAction = async (actionFn: () => Promise<unknown>, successMsg: string) => {
    try {
      await actionFn();
      toast.success(successMsg);
      queryClient.invalidateQueries({ queryKey: ["subscription", subscriptionId] });
      queryClient.invalidateQueries({ queryKey: ["subscriptions"] });
    } catch (err) {
      if (err instanceof ApiError) {
        toast.error(err.message);
      } else {
        toast.error(err instanceof Error ? err.message : "Action failed.");
      }
    }
  };

  if (isLoading) {
    return (
      <div className="p-8 text-center text-xs text-text-muted animate-pulse">
        Loading subscription details...
      </div>
    );
  }

  if (error || !sub) {
    return (
      <div className="space-y-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/subscriptions")}
          className="gap-1.5 text-xs text-text-muted"
        >
          <ChevronLeft className="h-4 w-4" /> Back to Subscriptions
        </Button>
        <div className="rounded-xl border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-6 text-center text-xs text-[var(--danger)]">
          {error instanceof Error ? error.message : "Subscription not found."}
        </div>
      </div>
    );
  }

  // Capability map for actions
  const capMap = new Map<string, { allowed: boolean; reason: string | null }>();
  sub.allowed_actions.forEach((cap) => {
    capMap.set(cap.action, { allowed: cap.allowed, reason: cap.disabled_reason });
  });

  const isActionAllowed = (action: string) => capMap.get(action)?.allowed ?? false;
  const getDisabledReason = (action: string) =>
    capMap.get(action)?.reason ?? "Action is not available in current state.";

  // Render an Action Button with Tooltip if disabled
  const renderActionButton = (
    action: string,
    label: string,
    icon: React.ReactNode,
    onClick: () => void,
    variant: "default" | "outline" | "destructive" = "outline",
    permRequired = true
  ) => {
    if (!permRequired) return null;
    const allowed = isActionAllowed(action);
    const reason = getDisabledReason(action);

    const button = (
      <Button
        variant={variant === "destructive" ? "outline" : variant}
        size="sm"
        disabled={!allowed}
        onClick={onClick}
        className={`gap-1.5 text-xs h-8 ${
          variant === "destructive" ? "text-[var(--danger)] hover:bg-[var(--danger-subtle)]" : ""
        }`}
      >
        {icon}
        {label}
      </Button>
    );

    if (!allowed) {
      return (
        <Tooltip key={action}>
          <TooltipTrigger asChild>
            <span tabIndex={0} className="inline-block cursor-not-allowed">
              {button}
            </span>
          </TooltipTrigger>
          <TooltipContent className="text-xs max-w-xs bg-surface border border-border text-text">
            {reason}
          </TooltipContent>
        </Tooltip>
      );
    }

    return <div key={action}>{button}</div>;
  };

  return (
    <TooltipProvider>
      <div className="space-y-6">
        {/* Back navigation */}
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/subscriptions")}
          className="gap-1.5 text-xs text-text-muted hover:text-text h-8 px-2"
        >
          <ChevronLeft className="h-4 w-4" /> Back to Subscriptions
        </Button>

        {/* Top Header Card */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 p-5 rounded-xl border border-border bg-surface shadow-xs">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl font-bold font-mono tracking-tight text-text">
                {sub.number}
              </h1>
              <StatusBadge status={sub.status} />

              {sub.is_paused && (
                <Badge
                  variant="outline"
                  className="text-[10px] font-semibold border-[var(--warning-border)] text-[var(--warning)] bg-[var(--warning-subtle)]"
                >
                  Active, Paused
                </Badge>
              )}

              {sub.quotation_expired && sub.status === "quotation" && (
                <Badge
                  variant="outline"
                  className="text-[10px] font-semibold border-[var(--danger-border)] text-[var(--danger)] bg-[var(--danger-subtle)]"
                >
                  Quotation Expired
                </Badge>
              )}

              {sub.past_expiry && sub.status === "active" && (
                <Badge
                  variant="outline"
                  className="text-[10px] font-semibold border-[var(--danger-border)] text-[var(--danger)] bg-[var(--danger-subtle)]"
                >
                  Past Expiry
                </Badge>
              )}

              {sub.renewal_of_id && (
                <Badge
                  variant="outline"
                  className="text-[10px] border-primary/50 text-primary bg-primary/5 gap-1"
                >
                  <RotateCw className="h-3 w-3" /> Renewal
                </Badge>
              )}
            </div>

            <p className="text-xs text-text-muted">
              Created on {new Date(sub.created_at).toLocaleDateString()}
              {sub.template_id ? " from quotation template" : " from scratch"}
            </p>
          </div>

          {/* Quick Context Summary */}
          <div className="flex items-center gap-6 text-xs">
            <div>
              <span className="text-[10px] text-text-muted uppercase tracking-wider block">
                Billing Period
              </span>
              <span className="font-semibold text-text capitalize">
                {sub.plan.billing_period}
              </span>
            </div>
            <div>
              <span className="text-[10px] text-text-muted uppercase tracking-wider block">
                Grand Total
              </span>
              <span className="font-bold text-sm text-primary">
                <Money amount={sub.grand_total} />
              </span>
            </div>
          </div>
        </div>

        {/* Status Stepper Progression */}
        <StatusStepper
          status={sub.status}
          isPaused={sub.is_paused}
          quotationExpired={sub.quotation_expired}
          pastExpiry={sub.past_expiry}
          closeReason={sub.close_reason}
        />

        {/* Main Grid: Left Details & Right Actions/Pricing */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Column (8 cols): Info, Lines, Timeline */}
          <div className="lg:col-span-8 space-y-6">
            {/* Customer & Plan Cards */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Customer Info Card */}
              <Card className="bg-surface border-border">
                <CardHeader className="pb-2.5">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-xs font-semibold text-text uppercase tracking-wider flex items-center gap-1.5">
                      <Building className="h-3.5 w-3.5 text-text-muted" /> Customer
                    </CardTitle>
                    <Link
                      href={`/customers/${sub.customer.id}`}
                      className="text-[11px] text-primary hover:underline flex items-center gap-1"
                    >
                      View Profile <ExternalLink className="h-2.5 w-2.5" />
                    </Link>
                  </div>
                </CardHeader>
                <CardContent className="space-y-2 text-xs">
                  <div className="font-semibold text-text text-sm">
                    {sub.customer.name}
                  </div>
                  {sub.customer.company_name && (
                    <div className="text-text-muted">
                      {sub.customer.company_name}
                    </div>
                  )}
                  <div className="font-mono text-text-muted text-[11px]">
                    {sub.customer.email}
                  </div>
                </CardContent>
              </Card>

              {/* Plan & Contract Terms Card */}
              <Card className="bg-surface border-border">
                <CardHeader className="pb-2.5">
                  <CardTitle className="text-xs font-semibold text-text uppercase tracking-wider flex items-center gap-1.5">
                    <Layers className="h-3.5 w-3.5 text-text-muted" /> Plan & Capabilities
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2 text-xs">
                  <div className="flex justify-between items-center font-semibold text-text">
                    <span>{sub.plan.name}</span>
                    <span className="capitalize text-text-muted font-normal">
                      {sub.plan.billing_period}
                    </span>
                  </div>

                  {/* Plan Capability Badges */}
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    <Badge
                      variant="outline"
                      className={`text-[10px] ${
                        sub.plan.pausable
                          ? "border-[var(--success-border)] text-[var(--success)] bg-[var(--success-subtle)]"
                          : "border-border text-text-muted bg-muted/40"
                      }`}
                    >
                      {sub.plan.pausable ? "✓ Pausable" : "✗ Not Pausable"}
                    </Badge>
                    <Badge
                      variant="outline"
                      className={`text-[10px] ${
                        sub.plan.renewable
                          ? "border-[var(--success-border)] text-[var(--success)] bg-[var(--success-subtle)]"
                          : "border-border text-text-muted bg-muted/40"
                      }`}
                    >
                      {sub.plan.renewable ? "✓ Renewable" : "✗ Not Renewable"}
                    </Badge>
                    <Badge
                      variant="outline"
                      className={`text-[10px] ${
                        sub.plan.closable
                          ? "border-[var(--success-border)] text-[var(--success)] bg-[var(--success-subtle)]"
                          : "border-border text-text-muted bg-muted/40"
                      }`}
                    >
                      {sub.plan.closable ? "✓ Closable" : "✗ Not Closable"}
                    </Badge>
                    <Badge
                      variant="outline"
                      className={`text-[10px] ${
                        sub.plan.auto_close
                          ? "border-primary/40 text-primary bg-primary/5"
                          : "border-border text-text-muted bg-muted/40"
                      }`}
                    >
                      {sub.plan.auto_close ? "Auto-close on expiry" : "Manual close"}
                    </Badge>
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Dates & Payment Schedule Card */}
            <Card className="bg-surface border-border">
              <CardHeader className="pb-2.5">
                <CardTitle className="text-xs font-semibold text-text uppercase tracking-wider flex items-center gap-1.5">
                  <Calendar className="h-3.5 w-3.5 text-text-muted" /> Contract Dates & Payment Schedule
                </CardTitle>
              </CardHeader>
              <CardContent className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div>
                  <span className="text-[10px] text-text-muted uppercase block">Start Date</span>
                  <span className="font-mono font-medium text-text">{sub.start_date}</span>
                </div>
                <div>
                  <span className="text-[10px] text-text-muted uppercase block">Expiry Date</span>
                  <span className="font-mono font-medium text-text">{sub.expiry_date}</span>
                </div>
                <div>
                  <span className="text-[10px] text-text-muted uppercase block">Next Billing</span>
                  <span className="font-mono font-medium text-text">
                    {sub.next_billing_date || "—"}
                  </span>
                </div>
                <div>
                  <span className="text-[10px] text-text-muted uppercase block">Payment Term</span>
                  <span className="font-medium text-text">
                    {sub.payment_term
                      ? `${sub.payment_term.name} (${sub.payment_term.days_due}d)`
                      : "Immediate"}
                  </span>
                </div>

                {sub.quotation_date && (
                  <div className="pt-2 border-t border-border/50 sm:col-span-2">
                    <span className="text-[10px] text-text-muted uppercase block">Quotation Sent</span>
                    <span className="font-mono text-text">{sub.quotation_date}</span>
                  </div>
                )}
                {sub.valid_until && (
                  <div className="pt-2 border-t border-border/50 sm:col-span-2">
                    <span className="text-[10px] text-text-muted uppercase block">Valid Until</span>
                    <span
                      className={`font-mono ${
                        sub.quotation_expired ? "text-[var(--danger)] font-bold" : "text-text"
                      }`}
                    >
                      {sub.valid_until}
                      {sub.quotation_expired && " (Expired)"}
                    </span>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Lines Table Card */}
            <div className="rounded-xl border border-border bg-surface p-5 space-y-4 shadow-xs">
              <div className="flex items-center justify-between pb-2 border-b border-border">
                <div>
                  <h2 className="text-sm font-semibold text-text">Contract Lines</h2>
                  <p className="text-xs text-text-muted">
                    Products and quantities locked for this subscription agreement.
                  </p>
                </div>
                {(sub.status === "confirmed" || sub.status === "active") && (
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!isActionAllowed("change_lines")}
                    onClick={openChangeLinesDialog}
                    className="gap-1.5 text-xs h-8"
                  >
                    <Edit className="h-3.5 w-3.5" /> Change Lines
                  </Button>
                )}
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-border bg-muted/40 font-medium text-text-muted">
                      <th className="py-2.5 px-3">Product</th>
                      <th className="py-2.5 px-3">Variants</th>
                      <th className="py-2.5 px-3">Qty</th>
                      <th className="py-2.5 px-3">Unit Price (Locked)</th>
                      <th className="py-2.5 px-3">Taxes</th>
                      <th className="py-2.5 px-3 text-right">Amount</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/50">
                    {sub.lines.map((ln) => (
                      <tr key={ln.id} className="hover:bg-surface-raised">
                        <td className="py-3 px-3 font-semibold text-text">
                          {ln.product_name}
                        </td>
                        <td className="py-3 px-3 text-text-muted">
                          {ln.selected_variants && ln.selected_variants.length > 0 ? (
                            <div className="flex flex-wrap gap-1">
                              {ln.selected_variants.map((v) => (
                                <Badge
                                  key={v.id}
                                  variant="outline"
                                  className="text-[10px] px-1.5 py-0 border-border bg-surface"
                                >
                                  {v.attribute}: {v.value}
                                </Badge>
                              ))}
                            </div>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="py-3 px-3 font-mono font-medium text-text">
                          x{ln.quantity}
                        </td>
                        <td className="py-3 px-3 font-mono text-text">
                          ₹{ln.unit_price}
                        </td>
                        <td className="py-3 px-3 text-text-muted">
                          {ln.taxes && ln.taxes.length > 0 ? (
                            <span className="text-[11px]">
                              {ln.taxes.map((t) => `${t.name} (${t.rate_percent}%)`).join(", ")}
                            </span>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="py-3 px-3 text-right font-semibold text-text">
                          <Money amount={ln.gross_amount} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Event Timeline */}
            <EventTimeline events={sub.events} />
          </div>

          {/* Right Column (4 cols): Context Actions & Pricing Engine Breakdown */}
          <div className="lg:col-span-4 sticky top-6 space-y-5">
            {/* Context-aware Actions Card */}
            <div className="rounded-xl border border-border bg-surface p-5 shadow-xs space-y-4">
              <div className="pb-2 border-b border-border">
                <h3 className="text-sm font-bold text-text">Available Actions</h3>
                <p className="text-[11px] text-text-muted">
                  Allowed operations based on state machine and plan capabilities.
                </p>
              </div>

              <div className="flex flex-col gap-2">
                {/* Send Quotation (draft -> quotation) */}
                {renderActionButton(
                  "send_quotation",
                  "Send Quotation",
                  <Send className="h-3.5 w-3.5" />,
                  () => setSendQuoteOpen(true),
                  "default",
                  canConfirm
                )}

                {/* Extend Validity */}
                {renderActionButton(
                  "extend_validity",
                  "Extend Validity",
                  <CalendarClock className="h-3.5 w-3.5" />,
                  () => {
                    setNewValidUntil(sub.valid_until || "");
                    setExtendValidityOpen(true);
                  },
                  "outline",
                  canWrite
                )}

                {/* Confirm (quotation -> confirmed) */}
                {renderActionButton(
                  "confirm",
                  "Confirm Acceptance",
                  <CheckCircle2 className="h-3.5 w-3.5" />,
                  () => executeAction(() => confirmSubscription(sub.id), "Subscription confirmed."),
                  "default",
                  canConfirm
                )}

                {/* Activate Now (confirmed -> active) */}
                {renderActionButton(
                  "activate",
                  "Activate Now",
                  <Play className="h-3.5 w-3.5 text-[var(--success)]" />,
                  () => executeAction(() => activateSubscription(sub.id), "Subscription activated."),
                  "outline",
                  canConfirm
                )}

                {/* Pause (active -> paused) */}
                {renderActionButton(
                  "pause",
                  "Pause Subscription",
                  <Pause className="h-3.5 w-3.5 text-[var(--warning)]" />,
                  () => {
                    setPauseReason("");
                    setPauseOpen(true);
                  },
                  "outline",
                  canWrite
                )}

                {/* Resume (paused -> active) */}
                {renderActionButton(
                  "resume",
                  "Resume Subscription",
                  <Play className="h-3.5 w-3.5 text-[var(--success)]" />,
                  () => executeAction(() => resumeSubscription(sub.id), "Subscription resumed."),
                  "outline",
                  canWrite
                )}

                {/* Renew */}
                {renderActionButton(
                  "renew",
                  "Renew Subscription",
                  <RotateCw className="h-3.5 w-3.5 text-primary" />,
                  async () => {
                    try {
                      const res = await renewSubscription(sub.id);
                      toast.success(`Renewal draft created (${res.number}).`);
                      router.push(`/subscriptions/${res.id}`);
                    } catch (err) {
                      toast.error(err instanceof Error ? err.message : "Renewal failed.");
                    }
                  },
                  "outline",
                  canWrite
                )}

                {/* Close (active -> closed) */}
                {renderActionButton(
                  "close",
                  "Close Subscription",
                  <XCircle className="h-3.5 w-3.5 text-[var(--danger)]" />,
                  () => {
                    setCloseReason("completed");
                    setCloseNote("");
                    setCloseOpen(true);
                  },
                  "destructive",
                  canClose
                )}

                {/* Cancel (draft/quotation/confirmed -> closed) */}
                {renderActionButton(
                  "cancel",
                  "Cancel Subscription",
                  <XCircle className="h-3.5 w-3.5 text-[var(--danger)]" />,
                  () => {
                    setCancelReason("");
                    setCancelOpen(true);
                  },
                  "destructive",
                  canClose
                )}

                {/* Delete (draft only) */}
                {sub.status === "draft" &&
                  renderActionButton(
                    "delete",
                    "Delete Draft",
                    <Trash2 className="h-3.5 w-3.5 text-[var(--danger)]" />,
                    () => setDeleteOpen(true),
                    "destructive",
                    canWrite
                  )}
              </div>
            </div>

            {/* Fresh Engine Live Pricing Panel */}
            <PricingPanel pricingPreview={sub.pricing_breakdown} />
          </div>
        </div>

        {/* Action Dialog: Send Quotation */}
        <Dialog open={sendQuoteOpen} onOpenChange={setSendQuoteOpen}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle className="text-base font-bold text-text">
                Send Quotation to Customer
              </DialogTitle>
              <DialogDescription className="text-xs text-text-muted">
                Transitions state to Quotation and calculates validity window.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-2 text-xs">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={sendQuoteEmail}
                  onChange={(e) => setSendQuoteEmail(e.target.checked)}
                  className="rounded border-border text-primary focus:ring-primary"
                />
                <span className="font-medium text-text">
                  Email quotation document to customer ({sub.customer.email})
                </span>
              </label>
              <p className="text-[10px] text-text-muted">
                If checked, queues an email outbox job with quotation details and acceptance link.
              </p>
            </div>
            <DialogFooter>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setSendQuoteOpen(false)}
                className="text-xs h-8"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={() => {
                  setSendQuoteOpen(false);
                  executeAction(
                    () => sendQuotation(sub.id, sendQuoteEmail),
                    "Quotation sent successfully."
                  );
                }}
                className="text-xs h-8 bg-primary text-primary-foreground hover:bg-primary-hover shadow-xs"
              >
                Send Quotation
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Action Dialog: Extend Validity */}
        <Dialog open={extendValidityOpen} onOpenChange={setExtendValidityOpen}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle className="text-base font-bold text-text">
                Extend Quotation Validity
              </DialogTitle>
              <DialogDescription className="text-xs text-text-muted">
                Update the expiration date for this quotation offer.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-3 py-2 text-xs">
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">New Valid Until Date</Label>
                <Input
                  type="date"
                  value={newValidUntil}
                  onChange={(e) => setNewValidUntil(e.target.value)}
                  className="text-xs h-8 font-mono"
                  required
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setExtendValidityOpen(false)}
                className="text-xs h-8"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                disabled={!newValidUntil}
                onClick={() => {
                  setExtendValidityOpen(false);
                  executeAction(
                    () => extendValidity(sub.id, newValidUntil),
                    "Quotation validity extended."
                  );
                }}
                className="text-xs h-8 bg-primary text-primary-foreground hover:bg-primary-hover shadow-xs"
              >
                Save Extension
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Action Dialog: Pause */}
        <Dialog open={pauseOpen} onOpenChange={setPauseOpen}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle className="text-base font-bold text-text">
                Pause Active Subscription
              </DialogTitle>
              <DialogDescription className="text-xs text-text-muted">
                Pauses recurring billing runs until resumed. Expiry date remains unchanged.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-3 py-2 text-xs">
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">Reason for Pause</Label>
                <Textarea
                  value={pauseReason}
                  onChange={(e) => setPauseReason(e.target.value)}
                  placeholder="e.g. Customer temporary seasonal suspension..."
                  rows={2}
                  className="text-xs"
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPauseOpen(false)}
                className="text-xs h-8"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={() => {
                  setPauseOpen(false);
                  executeAction(
                    () => pauseSubscription(sub.id, pauseReason),
                    "Subscription paused."
                  );
                }}
                className="text-xs h-8 bg-[var(--warning)] text-white hover:opacity-90"
              >
                Pause Subscription
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Action Dialog: Close */}
        <Dialog open={closeOpen} onOpenChange={setCloseOpen}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle className="text-base font-bold text-text">
                Close Active Subscription
              </DialogTitle>
              <DialogDescription className="text-xs text-text-muted">
                Permanently terminates this contract. Future billing runs will skip it.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-3 py-2 text-xs">
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">Close Reason</Label>
                <select
                  value={closeReason}
                  onChange={(e) => setCloseReason(e.target.value)}
                  className="w-full h-8 rounded border border-border bg-surface px-2.5 text-xs text-text focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  <option value="completed">Completed (Natural contract end)</option>
                  <option value="cancelled">Cancelled (Pre-service or mutually agreed)</option>
                  <option value="customer_request">Customer Request (Churn)</option>
                  <option value="non_payment">Non-payment</option>
                  <option value="other">Other</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">Notes / Details</Label>
                <Textarea
                  value={closeNote}
                  onChange={(e) => setCloseNote(e.target.value)}
                  placeholder="Additional context on closure..."
                  rows={2}
                  className="text-xs"
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setCloseOpen(false)}
                className="text-xs h-8"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={() => {
                  setCloseOpen(false);
                  executeAction(
                    () => closeSubscription(sub.id, closeReason, closeNote),
                    "Subscription closed."
                  );
                }}
                className="text-xs h-8 bg-[var(--danger)] text-white hover:opacity-90"
              >
                Confirm Close
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Action Dialog: Cancel */}
        <Dialog open={cancelOpen} onOpenChange={setCancelOpen}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle className="text-base font-bold text-text">
                Cancel Subscription
              </DialogTitle>
              <DialogDescription className="text-xs text-text-muted">
                Cancel pre-service subscription ({sub.status} state).
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-3 py-2 text-xs">
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Reason for Cancellation <span className="text-[var(--danger)]">*</span>
                </Label>
                <Textarea
                  value={cancelReason}
                  onChange={(e) => setCancelReason(e.target.value)}
                  placeholder="Required cancellation reason..."
                  rows={2}
                  className="text-xs"
                  required
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setCancelOpen(false)}
                className="text-xs h-8"
              >
                Back
              </Button>
              <Button
                size="sm"
                disabled={!cancelReason.trim()}
                onClick={() => {
                  setCancelOpen(false);
                  executeAction(
                    () => cancelSubscription(sub.id, cancelReason),
                    "Subscription cancelled."
                  );
                }}
                className="text-xs h-8 bg-[var(--danger)] text-white hover:opacity-90"
              >
                Confirm Cancel
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Action Dialog: Change Lines */}
        <Dialog open={changeLinesOpen} onOpenChange={setChangeLinesOpen}>
          <DialogContent className="sm:max-w-3xl max-h-[85vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle className="text-base font-bold text-text">
                Change Contract Lines
              </DialogTitle>
              <DialogDescription className="text-xs text-text-muted">
                Modifications will take effect on subsequent invoices and recalculate snapshot totals.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-2 text-xs">
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Reason for Line Changes <span className="text-[var(--danger)]">*</span>
                </Label>
                <Input
                  value={changeLinesReason}
                  onChange={(e) => setChangeLinesReason(e.target.value)}
                  placeholder="e.g. Added 5 additional user seats upon request"
                  className="text-xs h-8"
                  required
                />
              </div>

              <div className="border border-border rounded-lg p-3">
                <LinesEditor
                  lines={changeLinesState}
                  onChange={setChangeLinesState}
                  activeProducts={activeProducts}
                  minQuantity={sub.plan.min_quantity}
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setChangeLinesOpen(false)}
                className="text-xs h-8"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                disabled={!changeLinesReason.trim() || changeLinesState.length === 0}
                onClick={() => {
                  setChangeLinesOpen(false);
                  executeAction(
                    () =>
                      changeSubscriptionLines(
                        sub.id,
                        changeLinesState.map((l, i) => ({
                          product_id: l.product_id,
                          quantity: l.quantity,
                          unit_price_override: l.unit_price_override || undefined,
                          variant_ids: l.selected_variant_ids,
                          sort_order: i,
                        })),
                        changeLinesReason
                      ),
                    "Contract lines updated."
                  );
                }}
                className="text-xs h-8 bg-primary text-primary-foreground hover:bg-primary-hover shadow-xs"
              >
                Save Line Changes
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Action Dialog: Delete Draft */}
        <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle className="text-base font-bold text-[var(--danger)]">
                Delete Draft Subscription
              </DialogTitle>
              <DialogDescription className="text-xs text-text-muted">
                This will permanently delete this draft subscription. This action cannot be undone.
              </DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setDeleteOpen(false)}
                className="text-xs h-8"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={async () => {
                  setDeleteOpen(false);
                  try {
                    await deleteDraftSubscription(sub.id);
                    toast.success("Draft subscription deleted.");
                    router.push("/subscriptions");
                  } catch (err) {
                    toast.error(err instanceof Error ? err.message : "Failed to delete draft.");
                  }
                }}
                className="text-xs h-8 bg-[var(--danger)] text-white hover:opacity-90"
              >
                Permanently Delete
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </TooltipProvider>
  );
}
