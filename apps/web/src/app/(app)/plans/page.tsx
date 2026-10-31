"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/providers/auth-provider";
import {
  PlanItem,
  fetchPlans,
  createPlan,
  updatePlan,
  archivePlan,
  restorePlan,
} from "@/lib/catalog-api";
import { DataTable, DataTableColumn } from "@/components/catalog/data-table";
import { StateBadge } from "@/components/catalog/state-badge";
import { Money } from "@/components/app/money";
import { MoneyInput } from "@/components/catalog/money-input";
import { ArchiveConfirmDialog } from "@/components/catalog/archive-confirm-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Plus, MoreHorizontal, Layers, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";

export default function PlansPage() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("plan:write");

  // Filters & Search
  const [searchQuery, setSearchQuery] = React.useState("");
  const [availabilityFilter, setAvailabilityFilter] = React.useState<string | undefined>(undefined);
  const [activeFilter, setActiveFilter] = React.useState<string | undefined>(undefined);

  // Pagination
  const [cursor, setCursor] = React.useState<string | null>(null);
  const [cursorStack, setCursorStack] = React.useState<string[]>([]);

  // Keyset query with TanStack Query
  const {
    data: plansData,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: ["plans", cursor, searchQuery, availabilityFilter, activeFilter],
    queryFn: () =>
      fetchPlans({
        cursor,
        limit: 25,
        q: searchQuery || undefined,
        availability: availabilityFilter,
        is_active:
          activeFilter === undefined ? undefined : activeFilter === "true",
      }),
  });

  const plans = plansData?.items ?? [];
  const nextCursor = plansData?.next_cursor ?? null;
  const hasMore = plansData?.has_more ?? false;

  // Sheet Create / Edit
  const [sheetOpen, setSheetOpen] = React.useState(false);
  const [editingPlan, setEditingPlan] = React.useState<PlanItem | null>(null);
  const [formSubmitting, setFormSubmitting] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  // Form Fields
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [price, setPrice] = React.useState("0.00");
  const [billingPeriod, setBillingPeriod] = React.useState<"daily" | "weekly" | "monthly" | "yearly">("monthly");
  const [minQuantity, setMinQuantity] = React.useState("1");
  const [availableFrom, setAvailableFrom] = React.useState("");
  const [availableTo, setAvailableTo] = React.useState("");
  const [autoClose, setAutoClose] = React.useState(false);
  const [closable, setClosable] = React.useState(true);
  const [pausable, setPausable] = React.useState(true);
  const [renewable, setRenewable] = React.useState(true);

  // Archive Confirm
  const [confirmItem, setConfirmItem] = React.useState<{ plan: PlanItem; isRestore: boolean } | null>(null);
  const [confirmLoading, setConfirmLoading] = React.useState(false);

  const handleNextPage = () => {
    if (nextCursor) {
      setCursorStack((prev) => [...prev, cursor || ""]);
      setCursor(nextCursor);
    }
  };

  const handlePrevPage = () => {
    if (cursorStack.length > 0) {
      const prev = cursorStack[cursorStack.length - 1];
      setCursorStack((p) => p.slice(0, -1));
      setCursor(prev || null);
    }
  };

  const handleOpenCreate = () => {
    setEditingPlan(null);
    setName("");
    setDescription("");
    setPrice("0.00");
    setBillingPeriod("monthly");
    setMinQuantity("1");
    setAvailableFrom("");
    setAvailableTo("");
    setAutoClose(false);
    setClosable(true);
    setPausable(true);
    setRenewable(true);
    setFormError(null);
    setSheetOpen(true);
  };

  const handleOpenEdit = (p: PlanItem) => {
    setEditingPlan(p);
    setName(p.name);
    setDescription(p.description || "");
    setPrice(p.price);
    setBillingPeriod(p.billing_period);
    setMinQuantity(String(p.min_quantity));
    setAvailableFrom(p.available_from || "");
    setAvailableTo(p.available_to || "");
    setAutoClose(p.auto_close);
    setClosable(p.closable);
    setPausable(p.pausable);
    setRenewable(p.renewable);
    setFormError(null);
    setSheetOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setFormError("Plan name is required.");
      return;
    }
    const minQ = parseInt(minQuantity, 10);
    if (isNaN(minQ) || minQ < 1) {
      setFormError("Minimum quantity must be at least 1.");
      return;
    }
    if (availableFrom && availableTo && availableTo < availableFrom) {
      setFormError(
        "Available-to date must be on or after available-from date.",
      );
      return;
    }

    setFormSubmitting(true);
    setFormError(null);

    try {
      const payload = {
        name: name.trim(),
        description: description.trim() || null,
        price: price || "0.00",
        billing_period: billingPeriod,
        min_quantity: minQ,
        available_from: availableFrom || null,
        available_to: availableTo || null,
        auto_close: autoClose,
        closable,
        pausable,
        renewable,
      };

      if (editingPlan) {
        await updatePlan(editingPlan.id, payload);
        toast.success("Plan updated successfully.");
      } else {
        await createPlan(payload);
        toast.success("Plan created successfully.");
      }

      setSheetOpen(false);
      refetch();
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError("An unexpected error occurred.");
      }
    } finally {
      setFormSubmitting(false);
    }
  };

  const handleConfirmAction = async () => {
    if (!confirmItem) return;
    setConfirmLoading(true);
    try {
      if (confirmItem.isRestore) {
        await restorePlan(confirmItem.plan.id);
        toast.success(`Plan "${confirmItem.plan.name}" restored.`);
      } else {
        await archivePlan(confirmItem.plan.id);
        toast.success(`Plan "${confirmItem.plan.name}" archived.`);
      }
      setConfirmItem(null);
      refetch();
    } finally {
      setConfirmLoading(false);
    }
  };

  const columns: DataTableColumn<PlanItem>[] = [
    {
      id: "name",
      header: "Plan Name",
      cell: (p) => (
        <div>
          <div className="font-semibold text-text">{p.name}</div>
          {p.description && (
            <div className="text-[11px] text-text-muted line-clamp-1">
              {p.description}
            </div>
          )}
        </div>
      ),
    },
    {
      id: "period",
      header: "Billing Period",
      cell: (p) => (
        <Badge
          variant="outline"
          className="text-[11px] font-medium capitalize bg-surface"
        >
          {p.billing_period}
        </Badge>
      ),
    },
    {
      id: "price",
      header: "Recurring Fee",
      cell: (p) => (
        <div>
          <Money amount={p.price} className="font-bold text-text" />
          <span className="text-[11px] text-text-muted ml-1">
            / {p.billing_period}
          </span>
        </div>
      ),
    },
    {
      id: "min_qty",
      header: "Min Quantity",
      cell: (p) => (
        <span className="font-mono text-text font-medium">
          {p.min_quantity} unit(s)
        </span>
      ),
    },
    {
      id: "lifecycle",
      header: "Lifecycle Policies",
      cell: (p) => (
        <div className="flex items-center gap-1">
          {p.auto_close && (
            <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
              Auto-close
            </Badge>
          )}
          {p.closable && (
            <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
              Closable
            </Badge>
          )}
          {p.pausable && (
            <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
              Pausable
            </Badge>
          )}
          {p.renewable && (
            <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
              Renewable
            </Badge>
          )}
        </div>
      ),
    },
    {
      id: "status",
      header: "Availability",
      cell: (p) => <StateBadge state={p.derived_availability} />,
    },
    {
      id: "actions",
      header: "",
      className: "w-10 text-right",
      cell: (p) => (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8 text-text-muted hover:text-text"
            >
              <MoreHorizontal className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onClick={() => handleOpenEdit(p)}>
              {canWrite ? "Edit plan" : "View details"}
            </DropdownMenuItem>
            {canWrite && (
              <>
                {p.is_active ? (
                  <DropdownMenuItem
                    onClick={() =>
                      setConfirmItem({ plan: p, isRestore: false })
                    }
                    className="text-[var(--danger)] focus:text-[var(--danger)]"
                  >
                    Archive plan
                  </DropdownMenuItem>
                ) : (
                  <DropdownMenuItem
                    onClick={() => setConfirmItem({ plan: p, isRestore: true })}
                    className="text-[var(--success)] focus:text-[var(--success)]"
                  >
                    Restore plan
                  </DropdownMenuItem>
                )}
              </>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      ),
    },
  ];

  return (
    <div className="space-y-6 p-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text flex items-center gap-2">
            <Layers className="h-5 w-5 text-primary" /> Subscription Plans
          </h1>
          <p className="text-xs text-text-muted mt-0.5">
            Configure recurring plan fees, minimum order quantities, and
            lifecycle rules.
          </p>
        </div>

        {canWrite && (
          <Button
            onClick={handleOpenCreate}
            size="sm"
            className="gap-1.5 shadow-sm"
          >
            <Plus className="h-4 w-4" /> Create Plan
          </Button>
        )}
      </div>

      <DataTable
        columns={columns}
        data={plans}
        isLoading={isLoading}
        searchQuery={searchQuery}
        onSearchChange={(q) => {
          setSearchQuery(q);
          setCursor(null);
          setCursorStack([]);
        }}
        searchPlaceholder="Search plans by name..."
        filters={[
          {
            id: "availability",
            label: "Availability",
            options: [
              { label: "Available", value: "available" },
              { label: "Scheduled", value: "scheduled" },
              { label: "Expired", value: "expired" },
              { label: "Archived", value: "archived" },
            ],
            selectedValue: availabilityFilter,
            onSelect: (val) => {
              setAvailabilityFilter(val);
              setCursor(null);
              setCursorStack([]);
            },
          },
          {
            id: "status",
            label: "Active Flag",
            options: [
              { label: "Active", value: "true" },
              { label: "Archived", value: "false" },
            ],
            selectedValue: activeFilter,
            onSelect: (val) => {
              setActiveFilter(val);
              setCursor(null);
              setCursorStack([]);
            },
          },
        ]}
        nextCursor={nextCursor}
        hasMore={hasMore}
        onNextPage={handleNextPage}
        onPrevPage={handlePrevPage}
        canPrevPage={cursorStack.length > 0}
        pageNumber={cursorStack.length + 1}
        emptyTitle="No plans found"
        emptyDescription="Create recurring plans such as Monthly, Yearly, or Flexible subscriptions."
        emptyAction={
          canWrite ? (
            <Button
              onClick={handleOpenCreate}
              size="sm"
              className="gap-1.5 mt-2"
            >
              <Plus className="h-4 w-4" /> Add Plan
            </Button>
          ) : null
        }
      />

      {/* Plan Create / Edit Side Sheet */}
      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent className="w-full sm:max-w-xl overflow-y-auto">
          <SheetHeader>
            <SheetTitle className="text-base font-semibold">
              {editingPlan
                ? canWrite
                  ? "Edit Plan"
                  : "Plan Details"
                : "Create New Subscription Plan"}
            </SheetTitle>
            <SheetDescription className="text-xs text-text-muted">
              Configure billing cadence, recurring fee, and subscription
              lifecycle rules.
            </SheetDescription>
          </SheetHeader>

          <form onSubmit={handleSubmit} className="space-y-5 mt-6">
            {formError && (
              <div className="rounded-md border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-3 text-xs text-[var(--danger)]">
                {formError}
              </div>
            )}

            <div className="space-y-4">
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Plan Name <span className="text-[var(--danger)]">*</span>
                </Label>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Enterprise Monthly Plan"
                  disabled={!canWrite}
                  className="text-xs"
                />
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Description
                </Label>
                <Textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Optional plan description..."
                  disabled={!canWrite}
                  className="text-xs min-h-[60px]"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Billing Cadence
                  </Label>
                  <select
                    value={billingPeriod}
                    onChange={(e) =>
                      setBillingPeriod(
                        e.target.value as
                          "daily" | "weekly" | "monthly" | "yearly",
                      )
                    }
                    disabled={!canWrite}
                    className="w-full h-9 rounded-md border border-border bg-surface px-3 text-xs font-medium text-text focus:outline-none focus:ring-1 focus:ring-primary"
                  >
                    <option value="daily">Daily</option>
                    <option value="weekly">Weekly</option>
                    <option value="monthly">Monthly</option>
                    <option value="yearly">Yearly</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Recurring Plan Fee{" "}
                    <span className="text-[var(--danger)]">*</span>
                  </Label>
                  <MoneyInput
                    value={price}
                    onChange={setPrice}
                    disabled={!canWrite}
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Minimum Quantity per Line{" "}
                  <span className="text-[var(--danger)]">*</span>
                </Label>
                <Input
                  type="number"
                  min="1"
                  value={minQuantity}
                  onChange={(e) => setMinQuantity(e.target.value)}
                  disabled={!canWrite}
                  className="text-xs font-mono"
                />
                <p className="text-[11px] text-text-muted">
                  Every product line in quotation templates or subscriptions
                  using this plan must have at least this quantity.
                </p>
              </div>

              {/* Availability Window */}
              <div className="space-y-2 pt-2 border-t border-border">
                <Label className="text-xs font-semibold text-text">
                  Availability Window
                </Label>
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-1">
                    <Label className="text-[11px] text-text-muted">
                      Available From
                    </Label>
                    <Input
                      type="date"
                      value={availableFrom}
                      onChange={(e) => setAvailableFrom(e.target.value)}
                      disabled={!canWrite}
                      className="text-xs font-mono"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-[11px] text-text-muted">
                      Available To
                    </Label>
                    <Input
                      type="date"
                      value={availableTo}
                      min={availableFrom || undefined}
                      onChange={(e) => setAvailableTo(e.target.value)}
                      disabled={!canWrite}
                      className="text-xs font-mono"
                    />
                  </div>
                </div>
                <p className="text-[11px] text-text-muted">
                  Governs when new subscriptions may be initiated. Does not
                  affect active subscriptions.
                </p>
              </div>

              {/* Four Lifecycle Switches */}
              <div className="space-y-3 pt-2 border-t border-border">
                <Label className="text-xs font-semibold text-text">
                  Lifecycle Policies
                </Label>

                <div className="space-y-2.5">
                  <div className="flex items-center justify-between p-2.5 rounded-md border border-border bg-surface">
                    <div className="space-y-0.5">
                      <Label className="text-xs font-medium text-text">
                        Auto-close
                      </Label>
                      <p className="text-[11px] text-text-muted">
                        Subscription automatically closes on its own at its
                        expiry date.
                      </p>
                    </div>
                    <Switch
                      checked={autoClose}
                      onCheckedChange={setAutoClose}
                      disabled={!canWrite}
                    />
                  </div>

                  <div className="flex items-center justify-between p-2.5 rounded-md border border-border bg-surface">
                    <div className="space-y-0.5">
                      <Label className="text-xs font-medium text-text">
                        Closable
                      </Label>
                      <p className="text-[11px] text-text-muted">
                        Customer or staff can cancel/close this subscription
                        early.
                      </p>
                    </div>
                    <Switch
                      checked={closable}
                      onCheckedChange={setClosable}
                      disabled={!canWrite}
                    />
                  </div>

                  <div className="flex items-center justify-between p-2.5 rounded-md border border-border bg-surface">
                    <div className="space-y-0.5">
                      <Label className="text-xs font-medium text-text">
                        Pausable
                      </Label>
                      <p className="text-[11px] text-text-muted">
                        Subscription can be temporarily paused and resumed.
                      </p>
                    </div>
                    <Switch
                      checked={pausable}
                      onCheckedChange={setPausable}
                      disabled={!canWrite}
                    />
                  </div>

                  <div className="flex items-center justify-between p-2.5 rounded-md border border-border bg-surface">
                    <div className="space-y-0.5">
                      <Label className="text-xs font-medium text-text">
                        Renewable
                      </Label>
                      <p className="text-[11px] text-text-muted">
                        Subscription can be renewed for subsequent billing
                        periods.
                      </p>
                    </div>
                    <Switch
                      checked={renewable}
                      onCheckedChange={setRenewable}
                      disabled={!canWrite}
                    />
                  </div>
                </div>
              </div>

              {/* Summary Card */}
              <div className="rounded-lg border border-border bg-muted/30 p-3 text-xs space-y-1.5">
                <div className="font-semibold text-text flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-primary" /> Subscription
                  Rights Summary
                </div>
                <p className="text-text leading-relaxed">
                  A subscription on this plan will bill{" "}
                  <strong className="text-text font-mono">₹{price}</strong> per{" "}
                  <strong className="text-text capitalize">
                    {billingPeriod}
                  </strong>
                  , require at least{" "}
                  <strong className="text-text font-mono">
                    {minQuantity} unit(s)
                  </strong>{" "}
                  per line,{" "}
                  {closable
                    ? "can be closed early"
                    : "cannot be cancelled early"}
                  , {pausable ? "supports pausing" : "does not permit pausing"},{" "}
                  {renewable
                    ? "can be renewed"
                    : "will not renew automatically"}
                  , and{" "}
                  {autoClose
                    ? "auto-closes on expiry"
                    : "remains active until handled"}
                  .
                </p>
              </div>
            </div>

            {canWrite && (
              <div className="flex items-center justify-end gap-2 pt-4 border-t border-border">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setSheetOpen(false)}
                >
                  Cancel
                </Button>
                <Button type="submit" size="sm" disabled={formSubmitting}>
                  {formSubmitting
                    ? "Saving..."
                    : editingPlan
                      ? "Update Plan"
                      : "Create Plan"}
                </Button>
              </div>
            )}
          </form>
        </SheetContent>
      </Sheet>

      {/* Archive / Restore Confirmation Dialog */}
      {confirmItem && (
        <ArchiveConfirmDialog
          open={Boolean(confirmItem)}
          onOpenChange={(open) => !open && setConfirmItem(null)}
          title={
            confirmItem.isRestore
              ? `Restore Plan: ${confirmItem.plan.name}`
              : `Archive Plan: ${confirmItem.plan.name}`
          }
          description={
            confirmItem.isRestore
              ? "This plan will be reactivated and will become available for new quotation templates and subscriptions."
              : "This plan will be archived. It will not be selectable for new subscriptions, but existing subscriptions on this plan will not be affected."
          }
          confirmLabel={confirmItem.isRestore ? "Restore Plan" : "Archive Plan"}
          isRestore={confirmItem.isRestore}
          isLoading={confirmLoading}
          onConfirm={handleConfirmAction}
        />
      )}
    </div>
  );
}
