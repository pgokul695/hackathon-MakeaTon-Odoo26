"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  FileText,
  Search,
  CheckCircle,
  AlertCircle,
  ArrowUpDown,
  Filter,
  RefreshCw,
  Plus,
  ExternalLink,
} from "lucide-react";
import { toast } from "sonner";

import { fetchApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface InvoiceItem {
  id: string;
  number: string | null;
  customer_id: string;
  customer_name: string | null;
  customer_email: string | null;
  subscription_id: string | null;
  status: string;
  issue_date: string;
  due_date: string;
  grand_total: string;
  amount_paid: string;
  amount_due: string;
  currency: string;
  payment_link_url?: string | null;
  is_overdue?: boolean;
}

interface InvoiceListResponse {
  items: InvoiceItem[];
  next_cursor?: string | null;
  has_more: boolean;
}

interface InvoiceSummary {
  draft_count: number;
  draft_amount: string;
  confirmed_count: number;
  confirmed_amount: string;
  paid_count: number;
  paid_amount: string;
  cancelled_count: number;
  cancelled_amount: string;
}

export default function InvoicesPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = React.useState<string>("all");
  const [searchQuery, setSearchQuery] = React.useState<string>("");
  const [selectedInvoices, setSelectedInvoices] = React.useState<string[]>([]);

  // Fetch summary counts
  const { data: summary } = useQuery<InvoiceSummary>({
    queryKey: ["invoices", "summary"],
    queryFn: () => fetchApi<InvoiceSummary>("/api/v1/invoices/summary"),
  });

  // Fetch invoices list
  const {
    data: invoicesData,
    isLoading,
    isError,
    refetch,
  } = useQuery<InvoiceListResponse>({
    queryKey: ["invoices", "list", statusFilter, searchQuery],
    queryFn: () => {
      const params = new URLSearchParams();
      if (statusFilter && statusFilter !== "all") {
        params.set("status", statusFilter);
      }
      if (searchQuery.trim()) {
        params.set("q", searchQuery.trim());
      }
      return fetchApi<InvoiceListResponse>(`/api/v1/invoices?${params.toString()}`);
    },
  });

  // Bulk confirm mutation
  const bulkConfirmMutation = useMutation({
    mutationFn: (invoiceIds: string[]) =>
      fetchApi<{ confirmed_count: number }>("/api/v1/invoices/bulk-confirm", {
        method: "POST",
        body: JSON.stringify({ invoice_ids: invoiceIds }),
      }),
    onSuccess: (data) => {
      toast.success(`Successfully confirmed ${data.confirmed_count} invoices`);
      setSelectedInvoices([]);
      queryClient.invalidateQueries({ queryKey: ["invoices"] });
    },
    onError: (err: any) => {
      toast.error(err.message || "Failed to bulk confirm invoices");
    },
  });

  const toggleSelectInvoice = (id: string) => {
    setSelectedInvoices((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const getStatusBadge = (status: string, isOverdue?: boolean) => {
    if (status === "paid") {
      return (
        <Badge variant="outline" className="bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20">
          Paid
        </Badge>
      );
    }
    if (status === "cancelled") {
      return (
        <Badge variant="outline" className="bg-destructive/10 text-destructive border-destructive/20">
          Cancelled
        </Badge>
      );
    }
    if (status === "confirmed") {
      if (isOverdue) {
        return (
          <Badge variant="outline" className="bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20">
            Overdue
          </Badge>
        );
      }
      return (
        <Badge variant="outline" className="bg-primary/10 text-primary border-primary/20">
          Confirmed
        </Badge>
      );
    }
    return (
      <Badge variant="outline" className="text-text-muted border-border">
        Draft
      </Badge>
    );
  };

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-text">Invoices</h1>
          <p className="text-xs text-text-muted mt-1">
            Automated billing runs, customer invoices, payment status, and PDF sheets.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => refetch()}
            className="h-8 text-xs gap-1.5"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>
      </div>

      {/* Summary KPI Cards Strip */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Card
            className={`cursor-pointer transition-colors ${statusFilter === "all" ? "border-primary" : "border-border"}`}
            onClick={() => setStatusFilter("all")}
          >
            <CardHeader className="p-3 pb-1">
              <CardTitle className="text-xs font-medium text-text-muted">Total Invoices</CardTitle>
            </CardHeader>
            <CardContent className="p-3 pt-0">
              <div className="text-lg font-bold text-text">
                {summary.draft_count + summary.confirmed_count + summary.paid_count + summary.cancelled_count}
              </div>
            </CardContent>
          </Card>

          <Card
            className={`cursor-pointer transition-colors ${statusFilter === "confirmed" ? "border-primary" : "border-border"}`}
            onClick={() => setStatusFilter("confirmed")}
          >
            <CardHeader className="p-3 pb-1">
              <CardTitle className="text-xs font-medium text-primary">Outstanding</CardTitle>
            </CardHeader>
            <CardContent className="p-3 pt-0">
              <div className="text-lg font-bold text-text">₹{summary.confirmed_amount}</div>
              <div className="text-[11px] text-text-muted">{summary.confirmed_count} confirmed</div>
            </CardContent>
          </Card>

          <Card
            className={`cursor-pointer transition-colors ${statusFilter === "paid" ? "border-primary" : "border-border"}`}
            onClick={() => setStatusFilter("paid")}
          >
            <CardHeader className="p-3 pb-1">
              <CardTitle className="text-xs font-medium text-emerald-600 dark:text-emerald-400">Paid Revenue</CardTitle>
            </CardHeader>
            <CardContent className="p-3 pt-0">
              <div className="text-lg font-bold text-text">₹{summary.paid_amount}</div>
              <div className="text-[11px] text-text-muted">{summary.paid_count} invoices</div>
            </CardContent>
          </Card>

          <Card
            className={`cursor-pointer transition-colors ${statusFilter === "draft" ? "border-primary" : "border-border"}`}
            onClick={() => setStatusFilter("draft")}
          >
            <CardHeader className="p-3 pb-1">
              <CardTitle className="text-xs font-medium text-text-muted">Drafts Pending</CardTitle>
            </CardHeader>
            <CardContent className="p-3 pt-0">
              <div className="text-lg font-bold text-text">₹{summary.draft_amount}</div>
              <div className="text-[11px] text-text-muted">{summary.draft_count} draft runs</div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Filter Bar & Bulk Actions */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 bg-surface p-3 rounded-lg border border-border">
        <div className="flex items-center gap-2 flex-1 max-w-sm">
          <div className="relative w-full">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-text-muted" />
            <Input
              placeholder="Search by invoice # or customer..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-9 h-9 text-xs bg-background"
            />
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex rounded-md border border-border p-0.5 bg-background text-xs">
            {["all", "draft", "confirmed", "paid", "cancelled"].map((st) => (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                className={`px-2.5 py-1 rounded capitalize font-medium transition-colors ${
                  statusFilter === st
                    ? "bg-primary text-primary-foreground"
                    : "text-text-muted hover:text-text"
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          {selectedInvoices.length > 0 && (
            <Button
              size="sm"
              className="h-8 text-xs gap-1.5"
              onClick={() => bulkConfirmMutation.mutate(selectedInvoices)}
              disabled={bulkConfirmMutation.isPending}
            >
              <CheckCircle className="h-3.5 w-3.5" />
              Confirm Selected ({selectedInvoices.length})
            </Button>
          )}
        </div>
      </div>

      {/* Invoices Table */}
      <div className="rounded-lg border border-border bg-surface overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="w-10">
                <Checkbox
                  checked={
                    invoicesData?.items &&
                    invoicesData.items.length > 0 &&
                    selectedInvoices.length === invoicesData.items.length
                  }
                  onCheckedChange={(checked) => {
                    if (checked && invoicesData?.items) {
                      setSelectedInvoices(invoicesData.items.map((i) => i.id));
                    } else {
                      setSelectedInvoices([]);
                    }
                  }}
                />
              </TableHead>
              <TableHead className="text-xs font-semibold">Number</TableHead>
              <TableHead className="text-xs font-semibold">Customer</TableHead>
              <TableHead className="text-xs font-semibold">Status</TableHead>
              <TableHead className="text-xs font-semibold">Issue Date</TableHead>
              <TableHead className="text-xs font-semibold">Due Date</TableHead>
              <TableHead className="text-xs font-semibold text-right">Grand Total</TableHead>
              <TableHead className="text-xs font-semibold text-right">Amount Due</TableHead>
              <TableHead className="w-12"></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading ? (
              Array.from({ length: 5 }).map((_, i) => (
                <TableRow key={i} className="border-border">
                  <TableCell><Skeleton className="h-4 w-4" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-24" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-32" /></TableCell>
                  <TableCell><Skeleton className="h-5 w-16 rounded-full" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-20" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-20" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-16 ml-auto" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-16 ml-auto" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-6" /></TableCell>
                </TableRow>
              ))
            ) : isError ? (
              <TableRow>
                <TableCell colSpan={9} className="h-32 text-center">
                  <div className="flex flex-col items-center justify-center text-destructive">
                    <AlertCircle className="h-6 w-6 mb-2" />
                    <p className="text-xs font-medium">Failed to load invoices.</p>
                    <Button variant="outline" size="sm" onClick={() => refetch()} className="mt-2 text-xs">
                      Try Again
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            ) : !invoicesData?.items?.length ? (
              <TableRow>
                <TableCell colSpan={9} className="h-36 text-center">
                  <div className="flex flex-col items-center justify-center text-text-muted">
                    <FileText className="h-8 w-8 mb-2 stroke-[1.5]" />
                    <p className="text-sm font-medium text-text">No invoices found</p>
                    <p className="text-xs text-text-muted mt-0.5">
                      {statusFilter !== "all"
                        ? `No invoices match the "${statusFilter}" filter.`
                        : "Invoices will be automatically generated by subscription billing runs."}
                    </p>
                  </div>
                </TableCell>
              </TableRow>
            ) : (
              invoicesData.items.map((inv) => (
                <TableRow
                  key={inv.id}
                  className="border-border hover:bg-surface-elevated/50 transition-colors group"
                >
                  <TableCell onClick={(e) => e.stopPropagation()}>
                    <Checkbox
                      checked={selectedInvoices.includes(inv.id)}
                      onCheckedChange={() => toggleSelectInvoice(inv.id)}
                    />
                  </TableCell>
                  <TableCell className="font-mono text-xs font-medium text-text">
                    <Link
                      href={`/invoices/${inv.id}`}
                      className="hover:text-primary hover:underline"
                    >
                      {inv.number || "Draft (Pending Confirmation)"}
                    </Link>
                  </TableCell>
                  <TableCell>
                    <div className="text-xs font-medium text-text">
                      {inv.customer_name || "Unknown Customer"}
                    </div>
                    {inv.customer_email && (
                      <div className="text-[11px] text-text-muted">{inv.customer_email}</div>
                    )}
                  </TableCell>
                  <TableCell>{getStatusBadge(inv.status, inv.is_overdue)}</TableCell>
                  <TableCell className="text-xs text-text-muted">{inv.issue_date}</TableCell>
                  <TableCell className="text-xs text-text-muted">{inv.due_date}</TableCell>
                  <TableCell className="text-xs font-medium text-right text-text">
                    ₹{inv.grand_total}
                  </TableCell>
                  <TableCell className="text-xs font-semibold text-right">
                    <span className={Decimal(inv.amount_due) > 0 ? "text-amber-600 dark:text-amber-400" : "text-emerald-600 dark:text-emerald-400"}>
                      ₹{inv.amount_due}
                    </span>
                  </TableCell>
                  <TableCell className="text-right">
                    <Button asChild variant="ghost" size="sm" className="h-7 w-7 p-0 opacity-0 group-hover:opacity-100 transition-opacity">
                      <Link href={`/invoices/${inv.id}`}>
                        <ExternalLink className="h-3.5 w-3.5 text-text-muted" />
                      </Link>
                    </Button>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}

function Decimal(val: string | number): number {
  return parseFloat(String(val) || "0");
}
