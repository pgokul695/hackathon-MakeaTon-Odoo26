"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/providers/auth-provider";
import {
  DiscountItem,
  fetchDiscounts,
  createDiscount,
  updateDiscount,
  archiveDiscount,
  restoreDiscount,
  fetchCatalogLookups,
  previewPricing,
  PricingPreviewResponse,
} from "@/lib/catalog-api";
import { DataTable, DataTableColumn } from "@/components/catalog/data-table";
import { StateBadge } from "@/components/catalog/state-badge";
import { Money } from "@/components/app/money";
import { MoneyInput } from "@/components/catalog/money-input";
import { PercentInput } from "@/components/catalog/percent-input";
import { DateRangeFields } from "@/components/catalog/date-range-fields";
import { ArchiveConfirmDialog } from "@/components/catalog/archive-confirm-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Plus, MoreHorizontal, Tag, Sparkles, CheckCircle2 } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";

export default function DiscountsPage() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("discount:write");

  // Filters & Search
  const [searchQuery, setSearchQuery] = React.useState("");
  const [stateFilter, setStateFilter] = React.useState<string | undefined>(undefined);
  const [activeFilter, setActiveFilter] = React.useState<string | undefined>(undefined);

  // Pagination
  const [cursor, setCursor] = React.useState<string | null>(null);
  const [cursorStack, setCursorStack] = React.useState<string[]>([]);

  // Keyset query with TanStack Query
  const {
    data: discountsData,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: ["discounts", cursor, searchQuery, stateFilter, activeFilter],
    queryFn: () =>
      fetchDiscounts({
        cursor,
        limit: 25,
        q: searchQuery || undefined,
        state: stateFilter,
        is_active:
          activeFilter === undefined ? undefined : activeFilter === "true",
      }),
  });

  const discounts = discountsData?.items ?? [];
  const nextCursor = discountsData?.next_cursor ?? null;
  const hasMore = discountsData?.has_more ?? false;

  // Lookups
  const { data: lookups } = useQuery({
    queryKey: ["catalog", "lookups"],
    queryFn: fetchCatalogLookups,
  });

  // Sheet Create / Edit
  const [sheetOpen, setSheetOpen] = React.useState(false);
  const [editingDiscount, setEditingDiscount] = React.useState<DiscountItem | null>(null);
  const [formSubmitting, setFormSubmitting] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  // Form Fields
  const [name, setName] = React.useState("");
  const [type, setType] = React.useState<"fixed" | "percentage">("percentage");
  const [value, setValue] = React.useState("10.00");
  const [appliesTo, setAppliesTo] = React.useState<"products" | "subscription">("products");
  const [selectedProductIds, setSelectedProductIds] = React.useState<string[]>([]);
  const [minPurchaseAmount, setMinPurchaseAmount] = React.useState("");
  const [minQuantity, setMinQuantity] = React.useState("");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [usageLimit, setUsageLimit] = React.useState("");

  // Archive Confirm
  const [confirmItem, setConfirmItem] = React.useState<{ discount: DiscountItem; isRestore: boolean } | null>(null);
  const [confirmLoading, setConfirmLoading] = React.useState(false);

  // "Test this discount" Dialog
  const [testDialogOpen, setTestDialogOpen] = React.useState(false);
  const [testingDiscount, setTestingDiscount] = React.useState<DiscountItem | null>(null);
  const [testQuantity, setTestQuantity] = React.useState(10);
  const [testResult, setTestResult] = React.useState<PricingPreviewResponse | null>(null);
  const [testingLoading, setTestingLoading] = React.useState(false);
  const [testError, setTestError] = React.useState<string | null>(null);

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
    setEditingDiscount(null);
    setName("");
    setType("percentage");
    setValue("10.00");
    setAppliesTo("products");
    setSelectedProductIds([]);
    setMinPurchaseAmount("");
    setMinQuantity("");
    const today = new Date().toISOString().split("T")[0];
    const nextMonth = new Date(Date.now() + 30 * 24 * 60 * 60 * 1000)
      .toISOString()
      .split("T")[0];
    setStartDate(today);
    setEndDate(nextMonth);
    setUsageLimit("");
    setFormError(null);
    setSheetOpen(true);
  };

  const handleOpenEdit = (d: DiscountItem) => {
    setEditingDiscount(d);
    setName(d.name);
    setType(d.type);
    setValue(d.value);
    setAppliesTo(d.applies_to);
    setSelectedProductIds(d.product_ids || []);
    setMinPurchaseAmount(d.min_purchase_amount || "");
    setMinQuantity(d.min_quantity !== null ? String(d.min_quantity) : "");
    setStartDate(d.start_date);
    setEndDate(d.end_date);
    setUsageLimit(d.usage_limit !== null ? String(d.usage_limit) : "");
    setFormError(null);
    setSheetOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setFormError("Discount name is required.");
      return;
    }
    if (!startDate || !endDate) {
      setFormError("Start and End dates are required.");
      return;
    }
    if (endDate < startDate) {
      setFormError("End date must be on or after start date.");
      return;
    }
    if (appliesTo === "products" && selectedProductIds.length === 0) {
      setFormError("Select at least one product for products scope.");
      return;
    }

    setFormSubmitting(true);
    setFormError(null);

    try {
      const payload = {
        name: name.trim(),
        type,
        value,
        applies_to: appliesTo,
        product_ids: appliesTo === "products" ? selectedProductIds : [],
        min_purchase_amount: minPurchaseAmount ? minPurchaseAmount : null,
        min_quantity: minQuantity ? parseInt(minQuantity, 10) : null,
        start_date: startDate,
        end_date: endDate,
        usage_limit: usageLimit ? parseInt(usageLimit, 10) : null,
      };

      if (editingDiscount) {
        await updateDiscount(editingDiscount.id, payload);
        toast.success("Discount updated successfully.");
      } else {
        await createDiscount(payload);
        toast.success("Discount created successfully.");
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
        await restoreDiscount(confirmItem.discount.id);
        toast.success(`Discount "${confirmItem.discount.name}" restored.`);
      } else {
        await archiveDiscount(confirmItem.discount.id);
        toast.success(`Discount "${confirmItem.discount.name}" archived.`);
      }
      setConfirmItem(null);
      refetch();
    } finally {
      setConfirmLoading(false);
    }
  };

  // Open "Test this discount" dialog
  const handleOpenTest = (d: DiscountItem) => {
    setTestingDiscount(d);
    setTestQuantity(d.min_quantity ? Math.max(d.min_quantity, 1) : 1);
    setTestResult(null);
    setTestError(null);
    setTestDialogOpen(true);
  };

  const handleExecuteTest = async () => {
    if (!testingDiscount || !lookups) return;
    setTestingLoading(true);
    setTestError(null);

    try {
      // Pick target product
      const targetProdId =
        testingDiscount.product_ids.length > 0
          ? testingDiscount.product_ids[0]
          : lookups.products[0]?.id;

      const targetPlanId = lookups.active_plans[0]?.id;

      if (!targetProdId || !targetPlanId) {
        throw new Error("No products or plans available to simulate pricing.");
      }

      const res = await previewPricing({
        plan_id: targetPlanId,
        lines: [
          {
            product_id: targetProdId,
            quantity: testQuantity,
          },
        ],
      });

      setTestResult(res);
    } catch (err) {
      setTestError(
        err instanceof Error ? err.message : "Pricing preview failed.",
      );
    } finally {
      setTestingLoading(false);
    }
  };

  const columns: DataTableColumn<DiscountItem>[] = [
    {
      id: "name",
      header: "Discount Name",
      cell: (d) => (
        <div>
          <div className="font-semibold text-text">{d.name}</div>
          <div className="text-[11px] text-text-muted capitalize">
            {d.applies_to === "products"
              ? `${d.product_ids.length} Product(s) scoped`
              : "Entire Subscription order"}
          </div>
        </div>
      ),
    },
    {
      id: "value",
      header: "Discount Value",
      cell: (d) => (
        <div className="font-mono font-bold text-text">
          {d.type === "percentage" ? `${d.value}%` : <Money amount={d.value} />}
        </div>
      ),
    },
    {
      id: "thresholds",
      header: "Thresholds",
      cell: (d) => (
        <div className="text-[11px] space-y-0.5">
          {d.min_quantity && (
            <div>
              Min Qty:{" "}
              <span className="font-mono font-medium">{d.min_quantity}</span>
            </div>
          )}
          {d.min_purchase_amount && (
            <div>
              Min Purchase: <Money amount={d.min_purchase_amount} />
            </div>
          )}
          {!d.min_quantity && !d.min_purchase_amount && (
            <span className="text-text-muted italic">None</span>
          )}
        </div>
      ),
    },
    {
      id: "dates",
      header: "Valid Period",
      cell: (d) => (
        <div className="text-[11px] font-mono text-text-muted">
          {d.start_date} → {d.end_date}
        </div>
      ),
    },
    {
      id: "usage",
      header: "Usage Limit",
      cell: (d) => {
        if (d.usage_limit === null) {
          return (
            <div className="text-xs">
              <span className="text-text font-medium">{d.times_used} used</span>
              <span className="text-[11px] text-text-muted block">
                Unlimited
              </span>
            </div>
          );
        }
        const pct = Math.min(100, (d.times_used / d.usage_limit) * 100);
        return (
          <div className="space-y-1 w-28">
            <div className="flex justify-between text-[11px]">
              <span className="font-mono font-medium text-text">
                {d.times_used} / {d.usage_limit}
              </span>
              <span className="text-text-muted">{Math.round(pct)}%</span>
            </div>
            <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
              <div
                className={`h-full rounded-full ${
                  pct >= 100 ? "bg-[var(--danger)]" : "bg-primary"
                }`}
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        );
      },
    },
    {
      id: "status",
      header: "Derived State",
      cell: (d) => <StateBadge state={d.derived_state} />,
    },
    {
      id: "actions",
      header: "",
      className: "w-10 text-right",
      cell: (d) => (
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
            <DropdownMenuItem onClick={() => handleOpenTest(d)}>
              <Sparkles className="h-4 w-4 mr-2 text-primary" /> Test this
              discount
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => handleOpenEdit(d)}>
              {canWrite ? "Edit discount" : "View details"}
            </DropdownMenuItem>
            {canWrite && (
              <>
                {d.is_active ? (
                  <DropdownMenuItem
                    onClick={() =>
                      setConfirmItem({ discount: d, isRestore: false })
                    }
                    className="text-[var(--danger)] focus:text-[var(--danger)]"
                  >
                    Archive discount
                  </DropdownMenuItem>
                ) : (
                  <DropdownMenuItem
                    onClick={() =>
                      setConfirmItem({ discount: d, isRestore: true })
                    }
                    className="text-[var(--success)] focus:text-[var(--success)]"
                  >
                    Restore discount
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
            <Tag className="h-5 w-5 text-primary" /> Discounts & Promotions
          </h1>
          <p className="text-xs text-text-muted mt-0.5">
            Configure line-level and subscription-level volume deals, limits,
            and dates.
          </p>
        </div>

        {canWrite && (
          <Button
            onClick={handleOpenCreate}
            size="sm"
            className="gap-1.5 shadow-sm"
          >
            <Plus className="h-4 w-4" /> Create Discount
          </Button>
        )}
      </div>

      <DataTable
        columns={columns}
        data={discounts}
        isLoading={isLoading}
        searchQuery={searchQuery}
        onSearchChange={(q) => {
          setSearchQuery(q);
          setCursor(null);
          setCursorStack([]);
        }}
        searchPlaceholder="Search discounts by name..."
        filters={[
          {
            id: "state",
            label: "State",
            options: [
              { label: "Active", value: "active" },
              { label: "Scheduled", value: "scheduled" },
              { label: "Expired", value: "expired" },
              { label: "Exhausted", value: "exhausted" },
              { label: "Archived", value: "archived" },
            ],
            selectedValue: stateFilter,
            onSelect: (val) => {
              setStateFilter(val);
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
        emptyTitle="No discounts found"
        emptyDescription="Create discount coupons or volume promotions for your catalog."
        emptyAction={
          canWrite ? (
            <Button
              onClick={handleOpenCreate}
              size="sm"
              className="gap-1.5 mt-2"
            >
              <Plus className="h-4 w-4" /> Add Discount
            </Button>
          ) : null
        }
      />

      {/* Discount Create / Edit Side Sheet */}
      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent className="w-full sm:max-w-xl overflow-y-auto">
          <SheetHeader>
            <SheetTitle className="text-base font-semibold">
              {editingDiscount
                ? canWrite
                  ? "Edit Discount"
                  : "Discount Details"
                : "Create New Discount"}
            </SheetTitle>
            <SheetDescription className="text-xs text-text-muted">
              Configure discount type, thresholds, eligible items, and validity
              dates.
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
                  Discount Name <span className="text-[var(--danger)]">*</span>
                </Label>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Summer Cloud 10% Off"
                  disabled={!canWrite}
                  className="text-xs"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Discount Type
                  </Label>
                  <select
                    value={type}
                    onChange={(e) =>
                      setType(e.target.value as "fixed" | "percentage")
                    }
                    disabled={!canWrite}
                    className="w-full h-9 rounded-md border border-border bg-surface px-3 text-xs font-medium text-text focus:outline-none focus:ring-1 focus:ring-primary"
                  >
                    <option value="percentage">Percentage (%)</option>
                    <option value="fixed">Fixed Amount (₹)</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Value <span className="text-[var(--danger)]">*</span>
                  </Label>
                  {type === "percentage" ? (
                    <PercentInput
                      value={value}
                      onChange={setValue}
                      disabled={!canWrite}
                    />
                  ) : (
                    <MoneyInput
                      value={value}
                      onChange={setValue}
                      disabled={!canWrite}
                    />
                  )}
                </div>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Applies To Scope
                </Label>
                <select
                  value={appliesTo}
                  onChange={(e) =>
                    setAppliesTo(e.target.value as "products" | "subscription")
                  }
                  disabled={!canWrite}
                  className="w-full h-9 rounded-md border border-border bg-surface px-3 text-xs font-medium text-text focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  <option value="products">
                    Specific Products (Evaluated per line)
                  </option>
                  <option value="subscription">
                    Entire Subscription (Evaluated on order total)
                  </option>
                </select>
              </div>

              {appliesTo === "products" && (
                <div className="space-y-2 p-3 rounded-md border border-border bg-muted/20 max-h-48 overflow-y-auto">
                  <Label className="text-xs font-medium text-text">
                    Eligible Products{" "}
                    <span className="text-[var(--danger)]">*</span>
                  </Label>
                  {lookups?.products && lookups.products.length > 0 ? (
                    <div className="space-y-1.5">
                      {lookups.products.map((p) => {
                        const isChecked = selectedProductIds.includes(p.id);
                        return (
                          <label
                            key={p.id}
                            className="flex items-center justify-between text-xs p-2 rounded border border-border bg-surface cursor-pointer hover:bg-surface-raised"
                          >
                            <div className="flex items-center gap-2">
                              <input
                                type="checkbox"
                                checked={isChecked}
                                onChange={(e) => {
                                  if (!canWrite) return;
                                  if (e.target.checked) {
                                    setSelectedProductIds((prev) => [
                                      ...prev,
                                      p.id,
                                    ]);
                                  } else {
                                    setSelectedProductIds((prev) =>
                                      prev.filter((id) => id !== p.id),
                                    );
                                  }
                                }}
                                disabled={!canWrite}
                                className="rounded border-border text-primary focus:ring-primary"
                              />
                              <span className="font-medium text-text">
                                {p.name}
                              </span>
                            </div>
                            <span className="font-mono text-text-muted text-[11px]">
                              {p.sku || p.sales_price}
                            </span>
                          </label>
                        );
                      })}
                    </div>
                  ) : (
                    <p className="text-xs text-text-muted italic">
                      No products available in catalog.
                    </p>
                  )}
                </div>
              )}

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Min Purchase Amount
                  </Label>
                  <MoneyInput
                    value={minPurchaseAmount}
                    onChange={setMinPurchaseAmount}
                    disabled={!canWrite}
                    placeholder="Optional (e.g. 1000.00)"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Min Quantity Threshold
                  </Label>
                  <Input
                    type="number"
                    min="1"
                    value={minQuantity}
                    onChange={(e) => setMinQuantity(e.target.value)}
                    disabled={!canWrite}
                    placeholder="Optional (e.g. 5)"
                    className="text-xs font-mono"
                  />
                </div>
              </div>

              <DateRangeFields
                startDate={startDate}
                endDate={endDate}
                onStartDateChange={setStartDate}
                onEndDateChange={setEndDate}
                startRequired
                endRequired
                disabled={!canWrite}
              />

              <div className="grid grid-cols-2 gap-4 pt-2 border-t border-border">
                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Usage Limit
                  </Label>
                  <Input
                    type="number"
                    min="1"
                    value={usageLimit}
                    onChange={(e) => setUsageLimit(e.target.value)}
                    disabled={!canWrite}
                    placeholder="Blank = Unlimited"
                    className="text-xs font-mono"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Times Used (Read-only)
                  </Label>
                  <Input
                    value={
                      editingDiscount ? String(editingDiscount.times_used) : "0"
                    }
                    disabled
                    className="text-xs font-mono bg-muted"
                  />
                </div>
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
                    : editingDiscount
                      ? "Update Discount"
                      : "Create Discount"}
                </Button>
              </div>
            )}
          </form>
        </SheetContent>
      </Sheet>

      {/* "Test this discount" Dialog */}
      <Dialog open={testDialogOpen} onOpenChange={setTestDialogOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-base font-semibold flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary" /> Test Discount
              Calculation
            </DialogTitle>
            <DialogDescription className="text-xs text-text-muted">
              Simulate the pricing engine with sample lines to test eligibility
              and discount amounts.
            </DialogDescription>
          </DialogHeader>

          {testingDiscount && (
            <div className="space-y-4 my-2">
              <div className="rounded-md border border-border bg-surface-raised p-3 text-xs space-y-1">
                <div className="flex justify-between font-medium">
                  <span>Discount:</span>
                  <span className="font-semibold text-text">
                    {testingDiscount.name}
                  </span>
                </div>
                <div className="flex justify-between text-text-muted">
                  <span>Scope:</span>
                  <span className="capitalize">
                    {testingDiscount.applies_to}
                  </span>
                </div>
                <div className="flex justify-between text-text-muted">
                  <span>Value:</span>
                  <span>
                    {testingDiscount.type === "percentage"
                      ? `${testingDiscount.value}%`
                      : `₹${testingDiscount.value}`}
                  </span>
                </div>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Simulated Line Quantity
                </Label>
                <div className="flex gap-2">
                  <Input
                    type="number"
                    min="1"
                    value={testQuantity}
                    onChange={(e) =>
                      setTestQuantity(parseInt(e.target.value, 10) || 1)
                    }
                    className="text-xs font-mono"
                  />
                  <Button
                    onClick={handleExecuteTest}
                    disabled={testingLoading}
                    size="sm"
                    className="gap-1.5 shrink-0"
                  >
                    {testingLoading ? "Calculating..." : "Run Preview"}
                  </Button>
                </div>
              </div>

              {testError && (
                <div className="rounded-md border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-2.5 text-xs text-[var(--danger)]">
                  {testError}
                </div>
              )}

              {testResult && (
                <div className="rounded-lg border border-border bg-surface p-3 space-y-3">
                  <div className="flex items-center justify-between text-xs pb-2 border-b border-border">
                    <span className="font-semibold text-text flex items-center gap-1.5">
                      <CheckCircle2 className="h-4 w-4 text-[var(--success)]" />{" "}
                      Calculation Result
                    </span>
                    <Badge variant="outline" className="font-mono text-[10px]">
                      Engine Verified
                    </Badge>
                  </div>

                  {testResult.lines.map((ln, idx) => (
                    <div key={idx} className="space-y-1 text-xs">
                      <div className="flex justify-between font-medium text-text">
                        <span>
                          {ln.product_name} (x{ln.quantity})
                        </span>
                        <Money amount={ln.subtotal} />
                      </div>
                      {ln.applied_discount_id && (
                        <div className="flex justify-between text-[11px] text-[var(--success)]">
                          <span>Applied: {ln.applied_discount_name}</span>
                          <span>-₹{ln.discount_amount}</span>
                        </div>
                      )}
                      <div className="flex justify-between text-[11px] text-text-muted">
                        <span>Taxable Net:</span>
                        <Money amount={ln.taxable_net} />
                      </div>
                    </div>
                  ))}

                  {testResult.order_discount_id && (
                    <div className="flex justify-between text-xs font-semibold text-[var(--success)] pt-1 border-t border-border">
                      <span>
                        Order Discount: {testResult.order_discount_name}
                      </span>
                      <span>-₹{testResult.order_discount_amount}</span>
                    </div>
                  )}

                  <div className="pt-2 border-t border-border flex justify-between font-bold text-xs">
                    <span>Order Grand Total:</span>
                    <Money amount={testResult.totals.grand_total} />
                  </div>
                </div>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* Archive / Restore Confirmation Dialog */}
      {confirmItem && (
        <ArchiveConfirmDialog
          open={Boolean(confirmItem)}
          onOpenChange={(open) => !open && setConfirmItem(null)}
          title={
            confirmItem.isRestore
              ? `Restore Discount: ${confirmItem.discount.name}`
              : `Archive Discount: ${confirmItem.discount.name}`
          }
          description={
            confirmItem.isRestore
              ? "This discount will be reactivated and will become eligible for applications matching its date and threshold conditions."
              : "This discount will be archived and will no longer be considered by the pricing engine for new quotations."
          }
          confirmLabel={
            confirmItem.isRestore ? "Restore Discount" : "Archive Discount"
          }
          isRestore={confirmItem.isRestore}
          isLoading={confirmLoading}
          onConfirm={handleConfirmAction}
        />
      )}
    </div>
  );
}
