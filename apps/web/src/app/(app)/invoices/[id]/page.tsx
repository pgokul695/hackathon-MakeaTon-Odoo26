"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CheckCircle,
  XCircle,
  Download,
  Mail,
  CreditCard,
  Link as LinkIcon,
  Copy,
  Clock,
  Ban,
  AlertCircle,
  FileCheck,
  Send,
  Building,
  User,
  Calendar,
} from "lucide-react";
import { toast } from "sonner";

import { fetchApi } from "@/lib/api";
import { useAuth } from "@/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface InvoiceLineItem {
  id: string;
  product_name: string;
  description?: string | null;
  quantity: number;
  unit_price: string;
  subtotal: string;
  tax_total: string;
  total: string;
}

interface InvoiceEventItem {
  id: string;
  event_type: string;
  actor_type: string;
  from_status?: string | null;
  to_status?: string | null;
  details?: Record<string, any>;
  created_at: string;
}

interface InvoicePaymentItem {
  id: string;
  method: string;
  amount: string;
  payment_date: string;
  reference?: string | null;
  note?: string | null;
  status: string;
  void_reason?: string | null;
  created_at: string;
}

interface InvoiceDetail {
  id: string;
  number: string | null;
  status: string;
  issue_date: string;
  due_date: string;
  period_start?: string | null;
  period_end?: string | null;
  subtotal: string;
  discount_total: string;
  tax_total: string;
  grand_total: string;
  amount_paid: string;
  amount_due: string;
  currency: string;
  payment_link_url?: string | null;
  customer_name?: string | null;
  customer_email?: string | null;
  customer_tax_id?: string | null;
  customer_billing_address?: Record<string, any> | null;
  lines: InvoiceLineItem[];
  events: InvoiceEventItem[];
  is_overdue?: boolean;
}

export default function InvoiceDetailPage() {
  const params = useParams();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { role } = useAuth();
  const invoiceId = params.id as string;

  // Modals state
  const [isRecordPaymentOpen, setIsRecordPaymentOpen] = React.useState(false);
  const [isVoidPaymentOpen, setIsVoidPaymentOpen] = React.useState(false);
  const [selectedPaymentId, setSelectedPaymentId] = React.useState<string | null>(null);
  const [voidReason, setVoidReason] = React.useState("");

  // Record payment form
  const [paymentMethod, setPaymentMethod] = React.useState("upi");
  const [paymentAmount, setPaymentAmount] = React.useState("");
  const [paymentDate, setPaymentDate] = React.useState(() => new Date().toISOString().split("T")[0]);
  const [paymentRef, setPaymentRef] = React.useState("");
  const [paymentNote, setPaymentNote] = React.useState("");

  // Fetch invoice details
  const { data: invoice, isLoading, isError, refetch } = useQuery<InvoiceDetail>({
    queryKey: ["invoices", invoiceId],
    queryFn: () => fetchApi<InvoiceDetail>(`/api/v1/invoices/${invoiceId}`),
  });

  // Fetch payments for this invoice
  const { data: payments = [], refetch: refetchPayments } = useQuery<InvoicePaymentItem[]>({
    queryKey: ["invoices", invoiceId, "payments"],
    queryFn: () => fetchApi<InvoicePaymentItem[]>(`/api/v1/invoices/${invoiceId}/payments`),
    enabled: !!invoiceId,
  });

  // Pre-fill payment amount when modal opens
  React.useEffect(() => {
    if (invoice && isRecordPaymentOpen) {
      setPaymentAmount(invoice.amount_due);
    }
  }, [invoice, isRecordPaymentOpen]);

  // Mutations
  const confirmMutation = useMutation({
    mutationFn: () => fetchApi(`/api/v1/invoices/${invoiceId}/confirm`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Invoice confirmed successfully");
      queryClient.invalidateQueries({ queryKey: ["invoices", invoiceId] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to confirm invoice"),
  });

  const cancelMutation = useMutation({
    mutationFn: () => fetchApi(`/api/v1/invoices/${invoiceId}/cancel`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Invoice cancelled");
      queryClient.invalidateQueries({ queryKey: ["invoices", invoiceId] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to cancel invoice"),
  });

  const generateLinkMutation = useMutation({
    mutationFn: () =>
      fetchApi<{ payment_link_url: string }>(`/api/v1/invoices/${invoiceId}/payment-link`, {
        method: "POST",
      }),
    onSuccess: (data) => {
      toast.success("Payment link generated");
      navigator.clipboard.writeText(data.payment_link_url);
      toast.info("Link copied to clipboard!");
      queryClient.invalidateQueries({ queryKey: ["invoices", invoiceId] });
    },
    onError: (err: any) => toast.error(err.message || "Failed to generate link"),
  });

  const sendEmailMutation = useMutation({
    mutationFn: () => fetchApi(`/api/v1/invoices/${invoiceId}/send`, { method: "POST" }),
    onSuccess: () => toast.success("Invoice email sent to customer"),
    onError: (err: any) => toast.error(err.message || "Failed to send invoice email"),
  });

  const sendReminderMutation = useMutation({
    mutationFn: () => fetchApi(`/api/v1/dashboard/invoices/${invoiceId}/reminder`, { method: "POST" }),
    onSuccess: () => toast.success("Payment reminder sent to customer"),
    onError: (err: any) => toast.error(err.message || "Failed to send reminder"),
  });

  const recordPaymentMutation = useMutation({
    mutationFn: (body: any) =>
      fetchApi(`/api/v1/invoices/${invoiceId}/payments`, {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => {
      toast.success("Payment recorded successfully");
      setIsRecordPaymentOpen(false);
      setPaymentRef("");
      setPaymentNote("");
      queryClient.invalidateQueries({ queryKey: ["invoices", invoiceId] });
      refetchPayments();
    },
    onError: (err: any) => toast.error(err.message || "Failed to record payment"),
  });

  const voidPaymentMutation = useMutation({
    mutationFn: ({ paymentId, reason }: { paymentId: string; reason: string }) =>
      fetchApi(`/api/v1/payments/${paymentId}/void`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      }),
    onSuccess: () => {
      toast.success("Payment marked as voided");
      setIsVoidPaymentOpen(false);
      setSelectedPaymentId(null);
      setVoidReason("");
      queryClient.invalidateQueries({ queryKey: ["invoices", invoiceId] });
      refetchPayments();
    },
    onError: (err: any) => toast.error(err.message || "Failed to void payment"),
  });

  if (isLoading) {
    return (
      <div className="space-y-4 max-w-4xl mx-auto">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-[600px] w-full rounded-xl" />
      </div>
    );
  }

  if (isError || !invoice) {
    return (
      <div className="p-8 text-center text-text-muted">
        <AlertCircle className="h-10 w-10 text-destructive mx-auto mb-2" />
        <h2 className="text-base font-semibold text-text">Invoice Not Found</h2>
        <Button asChild variant="outline" size="sm" className="mt-4">
          <Link href="/invoices">Back to Invoices</Link>
        </Button>
      </div>
    );
  }

  const numDue = parseFloat(invoice.amount_due || "0");
  const numPaid = parseFloat(invoice.amount_paid || "0");
  const enteredAmt = parseFloat(paymentAmount || "0");
  const liveRemaining = Math.max(0, numDue - enteredAmt);
  const isOverpaying = enteredAmt > numDue;

  return (
    <div className="space-y-6 max-w-4xl mx-auto pb-12">
      {/* Navigation & Action Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <Button asChild variant="ghost" size="sm" className="gap-1.5 w-fit text-text-muted hover:text-text">
          <Link href="/invoices">
            <ArrowLeft className="h-4 w-4" />
            Back to Invoices
          </Link>
        </Button>

        <div className="flex flex-wrap items-center gap-2">
          {invoice.status === "draft" && (
            <>
              <Button
                size="sm"
                className="gap-1.5 text-xs bg-emerald-600 hover:bg-emerald-700 text-white"
                onClick={() => confirmMutation.mutate()}
                disabled={confirmMutation.isPending}
              >
                <CheckCircle className="h-3.5 w-3.5" />
                Confirm Invoice
              </Button>
              <Button
                variant="outline"
                size="sm"
                className="gap-1.5 text-xs text-destructive hover:bg-destructive/10"
                onClick={() => cancelMutation.mutate()}
                disabled={cancelMutation.isPending}
              >
                <XCircle className="h-3.5 w-3.5" />
                Cancel
              </Button>
            </>
          )}

          {invoice.status === "confirmed" && (
            <>
              <Button
                size="sm"
                className="gap-1.5 text-xs"
                onClick={() => setIsRecordPaymentOpen(true)}
              >
                <CreditCard className="h-3.5 w-3.5" />
                Record Payment
              </Button>

              <Button
                variant="outline"
                size="sm"
                className="gap-1.5 text-xs"
                onClick={() => generateLinkMutation.mutate()}
                disabled={generateLinkMutation.isPending}
              >
                <LinkIcon className="h-3.5 w-3.5" />
                {invoice.payment_link_url ? "Copy Payment Link" : "Generate Link"}
              </Button>

              <Button
                variant="outline"
                size="sm"
                className="gap-1.5 text-xs"
                onClick={() => sendEmailMutation.mutate()}
                disabled={sendEmailMutation.isPending}
              >
                <Mail className="h-3.5 w-3.5" />
                Email Invoice
              </Button>

              <Button
                variant="outline"
                size="sm"
                className="gap-1.5 text-xs"
                onClick={() => sendReminderMutation.mutate()}
                disabled={sendReminderMutation.isPending}
              >
                <Send className="h-3.5 w-3.5" />
                Send Reminder
              </Button>
            </>
          )}

          <Button
            asChild
            variant="outline"
            size="sm"
            className="gap-1.5 text-xs"
          >
            <a href={`/api/v1/invoices/${invoiceId}/pdf`} target="_blank" rel="noopener noreferrer">
              <Download className="h-3.5 w-3.5" />
              Download PDF
            </a>
          </Button>
        </div>
      </div>

      {/* Paper Sheet Invoice View */}
      <div className="relative border border-border bg-surface rounded-xl p-8 sm:p-10 shadow-sm overflow-hidden">
        {/* Watermark Stamp */}
        {invoice.status === "paid" && (
          <div className="absolute right-12 top-24 pointer-events-none select-none border-4 border-emerald-500/30 text-emerald-600/30 font-black text-6xl tracking-widest px-8 py-2 rotate-[-15deg] uppercase rounded-lg">
            PAID
          </div>
        )}
        {invoice.status === "draft" && (
          <div className="absolute right-12 top-24 pointer-events-none select-none border-4 border-text-muted/20 text-text-muted/20 font-black text-6xl tracking-widest px-8 py-2 rotate-[-15deg] uppercase rounded-lg">
            DRAFT
          </div>
        )}
        {invoice.status === "cancelled" && (
          <div className="absolute right-12 top-24 pointer-events-none select-none border-4 border-destructive/20 text-destructive/20 font-black text-5xl tracking-widest px-6 py-2 rotate-[-15deg] uppercase rounded-lg">
            CANCELLED
          </div>
        )}

        {/* Invoice Header */}
        <div className="flex flex-col sm:flex-row justify-between items-start gap-6 border-b border-border pb-8">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold tracking-tight text-text">
                {invoice.number || "DRAFT INVOICE"}
              </h1>
              <Badge
                variant="outline"
                className={
                  invoice.status === "paid"
                    ? "bg-emerald-500/10 text-emerald-600 border-emerald-500/20"
                    : invoice.status === "confirmed"
                    ? "bg-primary/10 text-primary border-primary/20"
                    : "text-text-muted border-border"
                }
              >
                {invoice.status.toUpperCase()}
              </Badge>
            </div>
            <p className="text-xs text-text-muted mt-1">Brightloop Software Platform Services</p>
          </div>

          <div className="text-right space-y-1 text-xs">
            <div>
              <span className="text-text-muted">Issue Date: </span>
              <span className="font-medium text-text">{invoice.issue_date}</span>
            </div>
            <div>
              <span className="text-text-muted">Due Date: </span>
              <span className="font-semibold text-text">{invoice.due_date}</span>
            </div>
            {invoice.payment_link_url && (
              <div className="pt-2">
                <a
                  href={invoice.payment_link_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-xs text-primary hover:underline font-medium"
                >
                  <LinkIcon className="h-3 w-3" />
                  Active Payment Link
                </a>
              </div>
            )}
          </div>
        </div>

        {/* Customer Information */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 py-6 border-b border-border text-xs">
          <div>
            <span className="font-semibold text-text uppercase tracking-wider text-[10px] text-text-muted">
              Billed To
            </span>
            <div className="mt-2 space-y-0.5">
              <p className="text-sm font-semibold text-text">{invoice.customer_name || "Customer"}</p>
              {invoice.customer_email && <p className="text-text-muted">{invoice.customer_email}</p>}
              {invoice.customer_tax_id && (
                <p className="text-text-muted font-mono text-[11px]">Tax ID / GSTIN: {invoice.customer_tax_id}</p>
              )}
            </div>
          </div>

          {invoice.customer_billing_address && (
            <div>
              <span className="font-semibold text-text uppercase tracking-wider text-[10px] text-text-muted">
                Billing Address
              </span>
              <div className="mt-2 text-text-muted space-y-0.5">
                {invoice.customer_billing_address.street && <p>{invoice.customer_billing_address.street}</p>}
                <p>
                  {[
                    invoice.customer_billing_address.city,
                    invoice.customer_billing_address.state,
                    invoice.customer_billing_address.postal_code,
                  ]
                    .filter(Boolean)
                    .join(", ")}
                </p>
                {invoice.customer_billing_address.country && <p>{invoice.customer_billing_address.country}</p>}
              </div>
            </div>
          )}
        </div>

        {/* Line Items Table */}
        <div className="py-6">
          <Table>
            <TableHeader>
              <TableRow className="border-border">
                <TableHead className="text-xs font-semibold">Item & Description</TableHead>
                <TableHead className="text-xs font-semibold text-right w-20">Qty</TableHead>
                <TableHead className="text-xs font-semibold text-right w-28">Unit Price</TableHead>
                <TableHead className="text-xs font-semibold text-right w-24">Tax</TableHead>
                <TableHead className="text-xs font-semibold text-right w-28">Amount</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {invoice.lines.map((line) => (
                <TableRow key={line.id} className="border-border">
                  <TableCell>
                    <div className="font-medium text-xs text-text">{line.product_name}</div>
                    {line.description && (
                      <div className="text-[11px] text-text-muted">{line.description}</div>
                    )}
                  </TableCell>
                  <TableCell className="text-xs text-right text-text-muted">{line.quantity}</TableCell>
                  <TableCell className="text-xs text-right text-text-muted">₹{line.unit_price}</TableCell>
                  <TableCell className="text-xs text-right text-text-muted">₹{line.tax_total}</TableCell>
                  <TableCell className="text-xs font-medium text-right text-text">₹{line.total}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>

        {/* Totals Summary */}
        <div className="flex justify-end pt-4 border-t border-border">
          <div className="w-64 space-y-2 text-xs">
            <div className="flex justify-between text-text-muted">
              <span>Subtotal:</span>
              <span>₹{invoice.subtotal}</span>
            </div>
            {parseFloat(invoice.discount_total || "0") > 0 && (
              <div className="flex justify-between text-emerald-600 dark:text-emerald-400">
                <span>Discount:</span>
                <span>-₹{invoice.discount_total}</span>
              </div>
            )}
            <div className="flex justify-between text-text-muted">
              <span>Taxes (GST):</span>
              <span>₹{invoice.tax_total}</span>
            </div>
            <div className="flex justify-between font-bold text-sm text-text border-t border-border pt-2">
              <span>Grand Total:</span>
              <span>₹{invoice.grand_total}</span>
            </div>
            <div className="flex justify-between text-text-muted pt-1">
              <span>Amount Paid:</span>
              <span className="font-medium text-emerald-600 dark:text-emerald-400">₹{invoice.amount_paid}</span>
            </div>
            <div className="flex justify-between font-bold text-sm border-t border-border pt-2">
              <span>Amount Due:</span>
              <span className={numDue > 0 ? "text-amber-600 dark:text-amber-400" : "text-emerald-600 dark:text-emerald-400"}>
                ₹{invoice.amount_due}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Invoice Payments Section */}
      <Card className="border-border bg-surface">
        <CardHeader className="p-4 border-b border-border flex flex-row items-center justify-between">
          <div className="space-y-0.5">
            <CardTitle className="text-sm font-semibold text-text">Payments</CardTitle>
            <p className="text-xs text-text-muted">Transaction entries recorded against this invoice.</p>
          </div>
          {invoice.status === "confirmed" && (
            <Button size="sm" variant="outline" className="h-8 text-xs gap-1.5" onClick={() => setIsRecordPaymentOpen(true)}>
              <CreditCard className="h-3.5 w-3.5" />
              Record Payment
            </Button>
          )}
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow className="border-border">
                <TableHead className="text-xs font-semibold">Date</TableHead>
                <TableHead className="text-xs font-semibold">Method</TableHead>
                <TableHead className="text-xs font-semibold">Amount</TableHead>
                <TableHead className="text-xs font-semibold">Reference</TableHead>
                <TableHead className="text-xs font-semibold">Status</TableHead>
                <TableHead className="text-right text-xs font-semibold w-20"></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {payments.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={6} className="h-20 text-center text-xs text-text-muted">
                    No payments recorded yet.
                  </TableCell>
                </TableRow>
              ) : (
                payments.map((pmt) => (
                  <TableRow key={pmt.id} className="border-border text-xs">
                    <TableCell className="text-text-muted">{pmt.payment_date}</TableCell>
                    <TableCell className="uppercase font-medium text-text">{pmt.method}</TableCell>
                    <TableCell className="font-semibold text-text">₹{pmt.amount}</TableCell>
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
                            setSelectedPaymentId(pmt.id);
                            setIsVoidPaymentOpen(true);
                          }}
                        >
                          <Ban className="h-3.5 w-3.5 mr-1" />
                          Void
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Invoice Event Timeline */}
      {invoice.events && invoice.events.length > 0 && (
        <Card className="border-border bg-surface">
          <CardHeader className="p-4 border-b border-border">
            <CardTitle className="text-sm font-semibold text-text">Invoice Timeline</CardTitle>
          </CardHeader>
          <CardContent className="p-4">
            <div className="space-y-4">
              {invoice.events.map((ev, i) => (
                <div key={ev.id || i} className="flex items-start gap-3 text-xs">
                  <div className="mt-0.5 h-2 w-2 rounded-full bg-primary shrink-0" />
                  <div className="flex-1 space-y-0.5">
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-text capitalize">
                        {ev.event_type.replace(/_/g, " ")}
                      </span>
                      <span className="text-[11px] text-text-muted">
                        {new Date(ev.created_at).toLocaleString()}
                      </span>
                    </div>
                    <div className="text-[11px] text-text-muted">
                      Actor: <span className="capitalize">{ev.actor_type}</span>
                      {ev.from_status && ev.to_status && (
                        <span> ({ev.from_status} → {ev.to_status})</span>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Record Payment Dialog */}
      <Dialog open={isRecordPaymentOpen} onOpenChange={setIsRecordPaymentOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Record Payment</DialogTitle>
            <DialogDescription className="text-xs text-text-muted">
              Record a payment received for invoice {invoice.number}.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4 py-2 text-xs">
            <div className="space-y-1.5">
              <Label>Payment Method</Label>
              <Select value={paymentMethod} onValueChange={setPaymentMethod}>
                <SelectTrigger className="h-9 text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="upi">UPI (Instant)</SelectItem>
                  <SelectItem value="card">Credit / Debit Card</SelectItem>
                  <SelectItem value="bank_transfer">Bank Transfer (NEFT/RTGS)</SelectItem>
                  <SelectItem value="cash">Cash</SelectItem>
                  <SelectItem value="cheque">Cheque</SelectItem>
                  <SelectItem value="stripe">Stripe</SelectItem>
                  <SelectItem value="other">Other</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <div className="flex justify-between items-center">
                <Label>Amount (INR)</Label>
                <span className="text-[11px] text-text-muted">
                  Max Due: ₹{invoice.amount_due}
                </span>
              </div>
              <Input
                type="number"
                step="0.01"
                min="0.01"
                max={invoice.amount_due}
                value={paymentAmount}
                onChange={(e) => setPaymentAmount(e.target.value)}
                className={`h-9 text-xs font-medium ${isOverpaying ? "border-destructive focus-visible:ring-destructive" : ""}`}
              />
              <div className="flex justify-between text-[11px]">
                <span className={isOverpaying ? "text-destructive font-medium" : "text-text-muted"}>
                  {isOverpaying
                    ? `Overpayment rejected! Exceeds balance by ₹${(enteredAmt - numDue).toFixed(2)}`
                    : `Remaining balance after payment: ₹${liveRemaining.toFixed(2)}`}
                </span>
              </div>
            </div>

            <div className="space-y-1.5">
              <Label>Payment Date</Label>
              <Input
                type="date"
                value={paymentDate}
                onChange={(e) => setPaymentDate(e.target.value)}
                className="h-9 text-xs"
              />
            </div>

            <div className="space-y-1.5">
              <Label>Reference # (UTR / Cheque #)</Label>
              <Input
                placeholder="e.g. UTR12345678 or CHQ-9900"
                value={paymentRef}
                onChange={(e) => setPaymentRef(e.target.value)}
                className="h-9 text-xs"
              />
            </div>

            <div className="space-y-1.5">
              <Label>Internal Note (Optional)</Label>
              <Textarea
                placeholder="Notes for accounting..."
                value={paymentNote}
                onChange={(e) => setPaymentNote(e.target.value)}
                className="text-xs resize-none h-16"
              />
            </div>
          </div>

          <DialogFooter className="gap-2 sm:gap-0">
            <Button variant="outline" size="sm" onClick={() => setIsRecordPaymentOpen(false)}>
              Cancel
            </Button>
            <Button
              size="sm"
              disabled={isOverpaying || enteredAmt <= 0 || recordPaymentMutation.isPending}
              onClick={() =>
                recordPaymentMutation.mutate({
                  amount: paymentAmount,
                  method: paymentMethod,
                  payment_date: paymentDate,
                  reference: paymentRef || null,
                  note: paymentNote || null,
                })
              }
            >
              {recordPaymentMutation.isPending ? "Recording..." : "Save Payment"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Admin Void Payment Dialog */}
      <Dialog open={isVoidPaymentOpen} onOpenChange={setIsVoidPaymentOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-destructive flex items-center gap-2">
              <Ban className="h-5 w-5" />
              Void Payment
            </DialogTitle>
            <DialogDescription className="text-xs text-text-muted">
              Voiding marks this payment void, restores the invoice balance due, and logs an audit trail. A reason is required.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-3 py-2 text-xs">
            <Label>Reason for Voiding</Label>
            <Textarea
              placeholder="e.g. Bounced cheque, payment reversed by bank, or duplicate manual entry."
              value={voidReason}
              onChange={(e) => setVoidReason(e.target.value)}
              className="text-xs resize-none h-24"
            />
          </div>

          <DialogFooter className="gap-2 sm:gap-0">
            <Button variant="outline" size="sm" onClick={() => setIsVoidPaymentOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              disabled={!voidReason.trim() || voidPaymentMutation.isPending}
              onClick={() => {
                if (selectedPaymentId) {
                  voidPaymentMutation.mutate({
                    paymentId: selectedPaymentId,
                    reason: voidReason.trim(),
                  });
                }
              }}
            >
              {voidPaymentMutation.isPending ? "Voiding..." : "Confirm Void"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
