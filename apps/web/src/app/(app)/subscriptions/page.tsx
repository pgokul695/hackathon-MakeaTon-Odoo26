"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useAuth } from "@/providers/auth-provider";
import {
  fetchSubscriptions,
  fetchSubscriptionCounts,
  SubscriptionListItem,
} from "@/lib/subscriptions-api";
import { fetchCatalogLookups } from "@/lib/catalog-api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/app/status-badge";
import { Money } from "@/components/app/money";
import {
  Repeat,
  Plus,
  Search,
  Filter,
  X,
  Calendar,
  AlertTriangle,
  Clock,
  PauseCircle,
  Building,
  ExternalLink,
} from "lucide-react";

export default function SubscriptionsPage() {
  const router = useRouter();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("subscription:write");

  // Status Filter state (All or specific status)
  const [selectedStatus, setSelectedStatus] = React.useState<string | null>(null);

  // Search state
  const [search, setSearch] = React.useState("");
  const [debouncedSearch, setDebouncedSearch] = React.useState("");

  // Additional Filter states
  const [selectedPlanId, setSelectedPlanId] = React.useState<string>("");
  const [filterPaused, setFilterPaused] = React.useState<boolean | undefined>(undefined);
  const [filterExpiringSoon, setFilterExpiringSoon] = React.useState<boolean>(false);
  const [filterPastExpiry, setFilterPastExpiry] = React.useState<boolean | undefined>(undefined);
  const [filterQuotationExpired, setFilterQuotationExpired] = React.useState<boolean | undefined>(undefined);

  // Keyset Pagination state
  const [cursor, setCursor] = React.useState<string | undefined>(undefined);
  const [cursorStack, setCursorStack] = React.useState<string[]>([]);

  // Debounce search
  React.useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search);
      setCursor(undefined);
      setCursorStack([]);
    }, 300);
    return () => clearTimeout(timer);
  }, [search]);

  // Query status counts
  const { data: counts } = useQuery({
    queryKey: ["subscriptions", "counts"],
    queryFn: fetchSubscriptionCounts,
  });

  // Query catalog lookups for plans
  const { data: lookups } = useQuery({
    queryKey: ["catalog", "lookups"],
    queryFn: fetchCatalogLookups,
  });

  // Query subscriptions
  const {
    data: subData,
    isLoading,
    isFetching,
    error,
  } = useQuery({
    queryKey: [
      "subscriptions",
      selectedStatus,
      debouncedSearch,
      selectedPlanId,
      filterPaused,
      filterExpiringSoon,
      filterPastExpiry,
      filterQuotationExpired,
      cursor,
    ],
    queryFn: () =>
      fetchSubscriptions({
        status: selectedStatus || undefined,
        q: debouncedSearch || undefined,
        plan_id: selectedPlanId || undefined,
        is_paused: filterPaused,
        expiring_within_days: filterExpiringSoon ? 30 : undefined,
        past_expiry: filterPastExpiry,
        quotation_expired: filterQuotationExpired,
        cursor,
        limit: 25,
      }),
  });

  const subscriptions = subData?.items ?? [];
  const nextCursor = subData?.next_cursor;
  const hasMore = subData?.has_more ?? false;

  const totalAllCounts = counts
    ? counts.draft + counts.quotation + counts.confirmed + counts.active + counts.closed
    : 0;

  // Keyset pagination navigation
  const handleNext = () => {
    if (nextCursor) {
      setCursorStack((prev) => [...prev, cursor || ""]);
      setCursor(nextCursor);
    }
  };

  const handlePrev = () => {
    if (cursorStack.length > 0) {
      const prev = cursorStack[cursorStack.length - 1];
      setCursorStack((p) => p.slice(0, -1));
      setCursor(prev || undefined);
    }
  };

  const resetFilters = () => {
    setSelectedStatus(null);
    setSearch("");
    setDebouncedSearch("");
    setSelectedPlanId("");
    setFilterPaused(undefined);
    setFilterExpiringSoon(false);
    setFilterPastExpiry(undefined);
    setFilterQuotationExpired(undefined);
    setCursor(undefined);
    setCursorStack([]);
  };

  const hasActiveFilters =
    Boolean(selectedStatus) ||
    Boolean(debouncedSearch) ||
    Boolean(selectedPlanId) ||
    filterPaused !== undefined ||
    filterExpiringSoon ||
    filterPastExpiry !== undefined ||
    filterQuotationExpired !== undefined;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text flex items-center gap-2">
            <Repeat className="h-5 w-5 text-primary" /> Subscriptions
          </h1>
          <p className="text-xs text-text-muted">
            Manage recurring customer contracts, quotation lifecycles, and automated renewals.
          </p>
        </div>
        {canWrite && (
          <Button
            onClick={() => router.push("/subscriptions/new")}
            className="gap-1.5 text-xs h-9 bg-primary text-primary-foreground hover:bg-primary-hover shadow-xs"
          >
            <Plus className="h-4 w-4" /> New Subscription
          </Button>
        )}
      </div>

      {/* Status Chips Header (Count Filters) */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={() => {
            setSelectedStatus(null);
            setCursor(undefined);
            setCursorStack([]);
          }}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-colors border ${
            selectedStatus === null
              ? "bg-primary text-primary-foreground border-primary shadow-xs"
              : "bg-surface border-border text-text hover:bg-surface-raised"
          }`}
        >
          <span>All</span>
          <span className="text-[11px] font-mono opacity-80">
            {totalAllCounts}
          </span>
        </button>

        <button
          onClick={() => {
            setSelectedStatus("draft");
            setCursor(undefined);
            setCursorStack([]);
          }}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-colors border ${
            selectedStatus === "draft"
              ? "bg-primary text-primary-foreground border-primary shadow-xs"
              : "bg-surface border-border text-text hover:bg-surface-raised"
          }`}
        >
          <span>Draft</span>
          <span className="text-[11px] font-mono opacity-80">
            {counts?.draft ?? 0}
          </span>
        </button>

        <button
          onClick={() => {
            setSelectedStatus("quotation");
            setCursor(undefined);
            setCursorStack([]);
          }}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-colors border ${
            selectedStatus === "quotation"
              ? "bg-primary text-primary-foreground border-primary shadow-xs"
              : "bg-surface border-border text-text hover:bg-surface-raised"
          }`}
        >
          <span>Quotation</span>
          <span className="text-[11px] font-mono opacity-80">
            {counts?.quotation ?? 0}
          </span>
        </button>

        <button
          onClick={() => {
            setSelectedStatus("confirmed");
            setCursor(undefined);
            setCursorStack([]);
          }}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-colors border ${
            selectedStatus === "confirmed"
              ? "bg-primary text-primary-foreground border-primary shadow-xs"
              : "bg-surface border-border text-text hover:bg-surface-raised"
          }`}
        >
          <span>Confirmed</span>
          <span className="text-[11px] font-mono opacity-80">
            {counts?.confirmed ?? 0}
          </span>
        </button>

        <button
          onClick={() => {
            setSelectedStatus("active");
            setCursor(undefined);
            setCursorStack([]);
          }}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-colors border ${
            selectedStatus === "active"
              ? "bg-primary text-primary-foreground border-primary shadow-xs"
              : "bg-surface border-border text-text hover:bg-surface-raised"
          }`}
        >
          <span>Active</span>
          <span className="text-[11px] font-mono opacity-80">
            {counts?.active ?? 0}
          </span>
        </button>

        <button
          onClick={() => {
            setSelectedStatus("closed");
            setCursor(undefined);
            setCursorStack([]);
          }}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-colors border ${
            selectedStatus === "closed"
              ? "bg-primary text-primary-foreground border-primary shadow-xs"
              : "bg-surface border-border text-text hover:bg-surface-raised"
          }`}
        >
          <span>Closed</span>
          <span className="text-[11px] font-mono opacity-80">
            {counts?.closed ?? 0}
          </span>
        </button>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-3 p-3 rounded-xl border border-border bg-surface shadow-xs">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-text-muted" />
          <Input
            placeholder="Search by number (e.g. SUB-000123) or customer..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9 text-xs h-9 bg-surface-raised"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Plan Filter */}
          <select
            value={selectedPlanId}
            onChange={(e) => {
              setSelectedPlanId(e.target.value);
              setCursor(undefined);
              setCursorStack([]);
            }}
            className="h-9 rounded-md border border-border bg-surface px-2.5 text-xs text-text focus:outline-none focus:ring-1 focus:ring-primary"
          >
            <option value="">All Plans</option>
            {lookups?.active_plans.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.billing_period})
              </option>
            ))}
          </select>

          {/* Paused toggle chip */}
          <button
            onClick={() => {
              setFilterPaused((prev) => (prev === true ? undefined : true));
              setCursor(undefined);
              setCursorStack([]);
            }}
            className={`flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-medium border transition-colors ${
              filterPaused === true
                ? "bg-[var(--warning-subtle)] border-[var(--warning-border)] text-[var(--warning)]"
                : "bg-surface border-border text-text-muted hover:text-text"
            }`}
          >
            <PauseCircle className="h-3.5 w-3.5" /> Paused
          </button>

          {/* Expiring Soon (30d) chip */}
          <button
            onClick={() => {
              setFilterExpiringSoon((prev) => !prev);
              setCursor(undefined);
              setCursorStack([]);
            }}
            className={`flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-medium border transition-colors ${
              filterExpiringSoon
                ? "bg-[var(--warning-subtle)] border-[var(--warning-border)] text-[var(--warning)]"
                : "bg-surface border-border text-text-muted hover:text-text"
            }`}
          >
            <Clock className="h-3.5 w-3.5" /> Expiring Soon
          </button>

          {/* Past Expiry toggle */}
          <button
            onClick={() => {
              setFilterPastExpiry((prev) => (prev === true ? undefined : true));
              setCursor(undefined);
              setCursorStack([]);
            }}
            className={`flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-medium border transition-colors ${
              filterPastExpiry === true
                ? "bg-[var(--danger-subtle)] border-[var(--danger-border)] text-[var(--danger)]"
                : "bg-surface border-border text-text-muted hover:text-text"
            }`}
          >
            <AlertTriangle className="h-3.5 w-3.5" /> Past Expiry
          </button>

          {hasActiveFilters && (
            <Button
              variant="ghost"
              size="sm"
              onClick={resetFilters}
              className="gap-1 text-xs text-text-muted hover:text-text h-8 px-2"
            >
              <X className="h-3.5 w-3.5" /> Reset
            </Button>
          )}
        </div>
      </div>

      {/* Subscriptions Table */}
      <div className="rounded-xl border border-border bg-surface overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 font-medium text-text-muted">
                <th className="py-3 px-4">Subscription #</th>
                <th className="py-3 px-4">Customer</th>
                <th className="py-3 px-4">Plan & Period</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Start Date</th>
                <th className="py-3 px-4">Expiry Date</th>
                <th className="py-3 px-4">Next Billing</th>
                <th className="py-3 px-4 text-right">Total / Period</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/60">
              {isLoading ? (
                Array.from({ length: 6 }).map((_, i) => (
                  <tr key={`sub-skel-${i}`} className="animate-pulse">
                    <td className="py-3.5 px-4"><div className="h-4 w-24 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4"><div className="h-4 w-32 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4"><div className="h-4 w-28 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4"><div className="h-4 w-16 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4"><div className="h-4 w-20 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4"><div className="h-4 w-20 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4"><div className="h-4 w-20 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4 text-right"><div className="h-4 w-16 bg-muted rounded ml-auto" /></td>
                  </tr>
                ))
              ) : error ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-xs text-[var(--danger)]">
                    {error instanceof Error ? error.message : "Failed to load subscriptions."}
                  </td>
                </tr>
              ) : subscriptions.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-xs text-text-muted">
                    No subscriptions found matching your criteria.
                  </td>
                </tr>
              ) : (
                subscriptions.map((s) => (
                  <tr
                    key={s.id}
                    onClick={() => router.push(`/subscriptions/${s.id}`)}
                    className="hover:bg-surface-raised cursor-pointer transition-colors"
                  >
                    <td className="py-3.5 px-4 font-mono font-semibold text-text flex items-center gap-1.5">
                      {s.number}
                      <ExternalLink className="h-3 w-3 text-text-muted" />
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="font-semibold text-text">{s.customer_name}</div>
                      {s.customer_company && (
                        <div className="text-[11px] text-text-muted flex items-center gap-1">
                          <Building className="h-3 w-3" /> {s.customer_company}
                        </div>
                      )}
                    </td>
                    <td className="py-3.5 px-4 text-text">
                      <span className="font-medium">{s.plan_name}</span>{" "}
                      <span className="text-text-muted capitalize text-[11px]">
                        ({s.billing_period})
                      </span>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex flex-wrap items-center gap-1">
                        <StatusBadge status={s.status} />
                        {s.is_paused && (
                          <Badge
                            variant="outline"
                            className="text-[10px] border-[var(--warning-border)] text-[var(--warning)] bg-[var(--warning-subtle)]"
                          >
                            Paused
                          </Badge>
                        )}
                        {s.quotation_expired && s.status === "quotation" && (
                          <Badge
                            variant="outline"
                            className="text-[10px] border-[var(--danger-border)] text-[var(--danger)] bg-[var(--danger-subtle)]"
                          >
                            Expired
                          </Badge>
                        )}
                        {s.past_expiry && s.status === "active" && (
                          <Badge
                            variant="outline"
                            className="text-[10px] border-[var(--danger-border)] text-[var(--danger)] bg-[var(--danger-subtle)]"
                          >
                            Past Expiry
                          </Badge>
                        )}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 font-mono text-[11px] text-text-muted">
                      {s.start_date}
                    </td>
                    <td className="py-3.5 px-4 font-mono text-[11px] text-text-muted">
                      {s.expiry_date}
                    </td>
                    <td className="py-3.5 px-4 font-mono text-[11px] text-text-muted">
                      {s.next_billing_date || "—"}
                    </td>
                    <td className="py-3.5 px-4 text-right font-medium text-text">
                      <Money amount={s.grand_total} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Keyset Pagination Bar */}
        <div className="flex items-center justify-between px-4 py-3 border-t border-border bg-surface text-xs text-text-muted">
          <span>
            {subscriptions.length > 0
              ? `Showing ${subscriptions.length} subscription${subscriptions.length === 1 ? "" : "s"}`
              : "No records"}
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={cursorStack.length === 0 || isFetching}
              onClick={handlePrev}
              className="h-7 text-xs px-2.5"
            >
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!hasMore || isFetching}
              onClick={handleNext}
              className="h-7 text-xs px-2.5"
            >
              Next
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
