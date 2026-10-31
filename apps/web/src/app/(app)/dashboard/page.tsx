"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowRight,
  ArrowUpRight,
  Bell,
  Calendar,
  CheckCircle2,
  Clock,
  CreditCard,
  DollarSign,
  Download,
  ExternalLink,
  Layers,
  Loader2,
  PieChart as PieIcon,
  RefreshCw,
  Repeat,
  TrendingDown,
  TrendingUp,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";

import { fetchApi } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageHeader } from "@/components/app/page-header";
import { StatCard } from "@/components/app/stat-card";
import { Money } from "@/components/app/money";
import { ChartCard } from "@/components/charts/chart-card";

interface DashboardOverview {
  billed_amount: string;
  collected_amount: string;
  net_collected: string;
  outstanding_amount: string;
  overdue_amount: string;
  mrr: string;
  active_subscriptions: number;
  collection_rate_pct: number;
  billed_delta_pct?: number | null;
  collected_delta_pct?: number | null;
  mrr_delta_pct?: number | null;
  active_subs_delta_pct?: number | null;
}

interface TimeseriesPoint {
  date: string;
  billed: number;
  collected: number;
  mrr: number;
}

interface AgeingBucket {
  bucket: string;
  count: number;
  amount: string;
}

interface PlanMixItem {
  plan_name: string;
  count: number;
  mrr_contribution: string;
}

interface UpcomingRenewal {
  subscription_id: string;
  customer_name: string;
  plan_name: string;
  next_billing_date: string;
  amount: string;
}

interface OverdueInvoice {
  id: string;
  number: string;
  customer_id: string;
  customer_name?: string;
  issue_date: string;
  due_date: string;
  status: string;
  currency: string;
  total: string;
  amount_paid: string;
  amount_due: string;
}

const PRESET_OPTIONS = [
  { label: "Today", value: "today" },
  { label: "7 Days", value: "7d" },
  { label: "30 Days", value: "30d" },
  { label: "This Month", value: "this_month" },
  { label: "Last Month", value: "last_month" },
  { label: "This Quarter", value: "this_quarter" },
  { label: "This Year", value: "this_year" },
];

const METHOD_COLORS = [
  "var(--color-primary, #6366f1)",
  "var(--color-success, #10b981)",
  "#3b82f6",
  "#f59e0b",
  "#ec4899",
  "#8b5cf6",
];

export default function DashboardPage() {
  const queryClient = useQueryClient();
  const [preset, setPreset] = useState<string>("this_month");
  const [sendingReminderId, setSendingReminderId] = useState<string | null>(null);

  // 1. Overview metrics
  const {
    data: overview,
    isLoading: overviewLoading,
    refetch: refetchOverview,
  } = useQuery<DashboardOverview>({
    queryKey: ["dashboard-overview", preset],
    queryFn: () => fetchApi<DashboardOverview>(`/api/v1/dashboard/overview?preset=${preset}`),
  });

  // 2. Revenue & Collections timeseries
  const { data: timeseries = [] } = useQuery<TimeseriesPoint[]>({
    queryKey: ["dashboard-revenue-timeseries", preset],
    queryFn: () =>
      fetchApi<TimeseriesPoint[]>(
        `/api/v1/dashboard/revenue-timeseries?preset=${preset}&granularity=day`
      ),
  });

  // 3. Payment methods distribution
  const { data: methodsSummary } = useQuery<any>({
    queryKey: ["dashboard-payments-by-method", preset],
    queryFn: () =>
      fetchApi<any>(`/api/v1/dashboard/payments-by-method?preset=${preset}`),
  });

  // 4. Receivables ageing
  const { data: ageing = [] } = useQuery<AgeingBucket[]>({
    queryKey: ["dashboard-ageing"],
    queryFn: () => fetchApi<AgeingBucket[]>("/api/v1/dashboard/ageing"),
  });

  // 5. Plan mix
  const { data: planMix = [] } = useQuery<PlanMixItem[]>({
    queryKey: ["dashboard-plan-mix"],
    queryFn: () => fetchApi<PlanMixItem[]>("/api/v1/dashboard/plan-mix"),
  });

  // 6. Upcoming renewals
  const { data: renewals = [] } = useQuery<UpcomingRenewal[]>({
    queryKey: ["dashboard-upcoming-renewals"],
    queryFn: () =>
      fetchApi<UpcomingRenewal[]>("/api/v1/dashboard/upcoming-renewals?days=30&limit=8"),
  });

  // 7. Overdue invoices
  const { data: overdueData } = useQuery<{ items: OverdueInvoice[] }>({
    queryKey: ["dashboard-overdue-invoices"],
    queryFn: () =>
      fetchApi<{ items: OverdueInvoice[] }>("/api/v1/dashboard/overdue-invoices?limit=10"),
  });

  // Send reminder mutation
  const handleSendReminder = async (invoiceId: string) => {
    try {
      setSendingReminderId(invoiceId);
      await fetchApi(`/api/v1/dashboard/invoices/${invoiceId}/reminder`, {
        method: "POST",
      });
      toast.success("Payment reminder dispatched to customer");
      queryClient.invalidateQueries({ queryKey: ["dashboard-overdue-invoices"] });
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Failed to send reminder");
    } finally {
      setSendingReminderId(null);
    }
  };

  const overdueInvoices = overdueData?.items || [];

  // Parse payment methods for Donut
  const methodData = React.useMemo(() => {
    if (!methodsSummary?.by_method) return [];
    return Object.entries(methodsSummary.by_method).map(([name, stat]: [string, any]) => ({
      name: name.replace("_", " ").toUpperCase(),
      value: parseFloat(stat.amount || stat.total || "0"),
      count: stat.count || 0,
    })).filter((d) => d.value > 0);
  }, [methodsSummary]);

  const billedDelta = overview?.billed_delta_pct;
  const collectedDelta = overview?.collected_delta_pct;
  const mrrDelta = overview?.mrr_delta_pct;

  return (
    <div className="space-y-6">
      {/* Header with Preset Selector */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <PageHeader
          title="Finance & Revenue Dashboard"
          description="Real-time recurring revenue analytics, collection efficiency, and accounts receivable pipeline."
          badge={
            <Badge variant="outline" className="text-xs font-medium">
              Live INR (₹)
            </Badge>
          }
        />

        <div className="flex flex-wrap items-center gap-1.5 bg-surface-muted p-1 rounded-xl border border-border">
          {PRESET_OPTIONS.map((opt) => (
            <Button
              key={opt.value}
              size="sm"
              variant={preset === opt.value ? "default" : "ghost"}
              onClick={() => setPreset(opt.value)}
              className="h-7 text-xs font-medium px-2.5"
            >
              {opt.label}
            </Button>
          ))}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => refetchOverview()}
            className="h-7 w-7 p-0 text-text-muted hover:text-text ml-1"
            title="Refresh metrics"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* 6 Top KPI StatCards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <StatCard
          label="MRR"
          value={<Money amount={parseFloat(overview?.mrr || "0")} currency="INR" />}
          delta={
            mrrDelta !== undefined && mrrDelta !== null
              ? {
                  value: `${mrrDelta >= 0 ? "+" : ""}${mrrDelta.toFixed(1)}%`,
                  trend: mrrDelta >= 0 ? "up" : "down",
                  period: "vs prior period",
                }
              : undefined
          }
          icon={<DollarSign className="h-4 w-4" />}
        />

        <StatCard
          label="Billed Revenue"
          value={<Money amount={parseFloat(overview?.billed_amount || "0")} currency="INR" />}
          delta={
            billedDelta !== undefined && billedDelta !== null
              ? {
                  value: `${billedDelta >= 0 ? "+" : ""}${billedDelta.toFixed(1)}%`,
                  trend: billedDelta >= 0 ? "up" : "down",
                  period: "vs prior period",
                }
              : undefined
          }
          icon={<CreditCard className="h-4 w-4" />}
        />

        <StatCard
          label="Cash Collected"
          value={<Money amount={parseFloat(overview?.collected_amount || "0")} currency="INR" />}
          delta={
            collectedDelta !== undefined && collectedDelta !== null
              ? {
                  value: `${collectedDelta >= 0 ? "+" : ""}${collectedDelta.toFixed(1)}%`,
                  trend: collectedDelta >= 0 ? "up" : "down",
                  period: "vs prior period",
                }
              : undefined
          }
          icon={<CreditCard className="h-4 w-4 text-success" />}
        />

        <StatCard
          label="Collection Rate"
          value={`${(overview?.collection_rate_pct || 0).toFixed(1)}%`}
          delta={{
            value: (overview?.collection_rate_pct || 0) >= 80 ? "Healthy" : "Attention",
            trend: (overview?.collection_rate_pct || 0) >= 80 ? "up" : "down",
            period: "efficiency",
          }}
          icon={<TrendingUp className="h-4 w-4 text-primary" />}
        />

        <StatCard
          label="Overdue Balance"
          value={<Money amount={parseFloat(overview?.overdue_amount || "0")} currency="INR" />}
          delta={{
            value: "Receivables",
            trend: parseFloat(overview?.overdue_amount || "0") > 0 ? "down" : "neutral",
            period: "unsettled",
          }}
          icon={<Clock className="h-4 w-4 text-amber-500" />}
        />

        <StatCard
          label="Active Subscriptions"
          value={overview?.active_subscriptions?.toLocaleString() || "0"}
          delta={{
            value: "Active",
            trend: "up",
            period: "paying accounts",
          }}
          icon={<Repeat className="h-4 w-4" />}
        />
      </div>

      {/* Primary Charts Section */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Billed vs Collected Timeseries */}
        <ChartCard
          title="Billed vs. Collected Revenue"
          description="Invoiced billings versus cash collected over the selected period"
        >
          {timeseries.length > 0 ? (
            <ResponsiveContainer width="100%" height={280}>
              <AreaChart data={timeseries}>
                <defs>
                  <linearGradient id="billedGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--color-primary, #6366f1)" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="var(--color-primary, #6366f1)" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="collectedGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--color-success, #10b981)" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="var(--color-success, #10b981)" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <XAxis dataKey="date" stroke="var(--color-text-muted, #888)" fontSize={11} />
                <YAxis stroke="var(--color-text-muted, #888)" fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <Tooltip
                  formatter={(val: any) => [`₹${Number(val).toLocaleString()}`, ""]}
                  contentStyle={{
                    backgroundColor: "var(--color-surface, #fff)",
                    borderColor: "var(--color-border, #ccc)",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
                <Area
                  type="monotone"
                  dataKey="billed"
                  name="Invoiced"
                  stroke="var(--color-primary, #6366f1)"
                  strokeWidth={2}
                  fillOpacity={1}
                  fill="url(#billedGrad)"
                />
                <Area
                  type="monotone"
                  dataKey="collected"
                  name="Collected"
                  stroke="var(--color-success, #10b981)"
                  strokeWidth={2}
                  fillOpacity={1}
                  fill="url(#collectedGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-text-muted">
              No revenue activity in this period.
            </div>
          )}
        </ChartCard>

        {/* Receivables Ageing Buckets */}
        <ChartCard
          title="Receivables Ageing Breakdown"
          description="Distribution of unpaid balances by days overdue"
        >
          {ageing.length > 0 ? (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={ageing}>
                <XAxis dataKey="bucket" stroke="var(--color-text-muted, #888)" fontSize={11} />
                <YAxis stroke="var(--color-text-muted, #888)" fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <Tooltip
                  formatter={(val: any) => [`₹${Number(val).toLocaleString()}`, "Outstanding"]}
                  contentStyle={{
                    backgroundColor: "var(--color-surface, #fff)",
                    borderColor: "var(--color-border, #ccc)",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                />
                <Bar
                  dataKey="amount"
                  name="Overdue Amount"
                  fill="var(--color-primary, #6366f1)"
                  radius={[4, 4, 0, 0]}
                >
                  {ageing.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={
                        entry.bucket.includes("90+")
                          ? "#ef4444"
                          : entry.bucket.includes("61-90")
                          ? "#f97316"
                          : entry.bucket.includes("31-60")
                          ? "#f59e0b"
                          : "var(--color-primary, #6366f1)"
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-text-muted">
              No receivables data recorded.
            </div>
          )}
        </ChartCard>
      </div>

      {/* Secondary Charts: Payment Methods & Plan Mix */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Payment Methods Donut */}
        <ChartCard
          title="Collections by Payment Channel"
          description="Total realized receipts split by payment instrument (Stripe, Bank Transfer, etc.)"
        >
          {methodData.length > 0 ? (
            <ResponsiveContainer width="100%" height={280}>
              <PieChart>
                <Pie
                  data={methodData}
                  cx="50%"
                  cy="50%"
                  innerRadius={65}
                  outerRadius={95}
                  paddingAngle={4}
                  dataKey="value"
                >
                  {methodData.map((_, index) => (
                    <Cell
                      key={`method-cell-${index}`}
                      fill={METHOD_COLORS[index % METHOD_COLORS.length]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(val: any) => [`₹${Number(val).toLocaleString()}`, "Amount"]}
                  contentStyle={{
                    backgroundColor: "var(--color-surface, #fff)",
                    borderColor: "var(--color-border, #ccc)",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-text-muted">
              No payment transactions captured in this window.
            </div>
          )}
        </ChartCard>

        {/* Plan Mix */}
        <ChartCard
          title="Subscription Plan Revenue Mix"
          description="Active customer subscriptions and monthly recurring revenue contribution"
        >
          {planMix.length > 0 ? (
            <div className="space-y-4 pt-2">
              {planMix.map((plan, idx) => (
                <div key={idx} className="space-y-1.5">
                  <div className="flex justify-between text-xs">
                    <span className="font-semibold text-text">{plan.plan_name}</span>
                    <span className="text-text-muted">
                      {plan.count} subscribers · ₹{plan.mrr_contribution} MRR
                    </span>
                  </div>
                  <div className="h-2 w-full bg-surface-muted rounded-full overflow-hidden">
                    <div
                      className="h-full bg-primary rounded-full transition-all"
                      style={{
                        width: `${Math.min(
                          100,
                          (parseFloat(plan.mrr_contribution) /
                            Math.max(1, parseFloat(overview?.mrr || "1"))) *
                            100
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-text-muted">
              No active subscription plans found.
            </div>
          )}
        </ChartCard>
      </div>

      {/* Operational Drilldown Tables */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Overdue Invoices with Actionable Reminders */}
        <Card className="border border-border shadow-sm">
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <div className="space-y-0.5">
              <CardTitle className="text-sm font-semibold flex items-center gap-2">
                <Clock className="h-4 w-4 text-amber-500" />
                Overdue Receivables
              </CardTitle>
              <CardDescription className="text-xs">
                Invoices requiring customer follow-up and reminder notifications
              </CardDescription>
            </div>
            <Button asChild variant="ghost" size="sm" className="h-7 text-xs">
              <Link href="/invoices">
                View all <ArrowRight className="ml-1 h-3 w-3" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent className="p-0">
            {overdueInvoices.length === 0 ? (
              <div className="p-8 text-center text-xs text-text-muted">
                🎉 No overdue invoices! All payments are currently up to date.
              </div>
            ) : (
              <div className="divide-y divide-border text-xs">
                {overdueInvoices.map((inv) => (
                  <div
                    key={inv.id}
                    className="flex items-center justify-between p-3.5 hover:bg-surface-muted/30 transition-colors"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <Link
                          href={`/invoices/${inv.id}`}
                          className="font-semibold text-text hover:text-primary transition-colors"
                        >
                          {inv.number}
                        </Link>
                        <Badge
                          variant="outline"
                          className="text-[10px] bg-amber-500/10 text-amber-600 border-amber-500/30"
                        >
                          Due: {new Date(inv.due_date).toLocaleDateString()}
                        </Badge>
                      </div>
                      <div className="text-[11px] text-text-muted mt-0.5">
                        {inv.customer_name || "Customer"} · ₹{inv.amount_due} remaining
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        className="h-7 text-xs gap-1"
                        disabled={sendingReminderId === inv.id}
                        onClick={() => handleSendReminder(inv.id)}
                      >
                        {sendingReminderId === inv.id ? (
                          <Loader2 className="h-3 w-3 animate-spin" />
                        ) : (
                          <Bell className="h-3 w-3 text-primary" />
                        )}
                        Send Reminder
                      </Button>
                      <Button asChild size="sm" variant="ghost" className="h-7 w-7 p-0">
                        <Link href={`/invoices/${inv.id}`}>
                          <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Upcoming Renewals Pipeline */}
        <Card className="border border-border shadow-sm">
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <div className="space-y-0.5">
              <CardTitle className="text-sm font-semibold flex items-center gap-2">
                <Calendar className="h-4 w-4 text-primary" />
                Upcoming Renewals (30 Days)
              </CardTitle>
              <CardDescription className="text-xs">
                Subscriptions scheduled for auto-billing and invoice creation
              </CardDescription>
            </div>
            <Button asChild variant="ghost" size="sm" className="h-7 text-xs">
              <Link href="/subscriptions">
                View all <ArrowRight className="ml-1 h-3 w-3" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent className="p-0">
            {renewals.length === 0 ? (
              <div className="p-8 text-center text-xs text-text-muted">
                No subscription renewals scheduled within the next 30 days.
              </div>
            ) : (
              <div className="divide-y divide-border text-xs">
                {renewals.map((r, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between p-3.5 hover:bg-surface-muted/30 transition-colors"
                  >
                    <div>
                      <div className="font-semibold text-text">{r.customer_name}</div>
                      <div className="text-[11px] text-text-muted mt-0.5">
                        {r.plan_name} · Renews on{" "}
                        {new Date(r.next_billing_date).toLocaleDateString()}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="font-bold text-text">₹{r.amount}</div>
                      <Link
                        href={`/subscriptions/${r.subscription_id}`}
                        className="text-[10px] text-primary hover:underline"
                      >
                        Details
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
