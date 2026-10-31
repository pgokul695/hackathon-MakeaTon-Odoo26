"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/providers/auth-provider";
import {
  TaxItem,
  fetchTaxes,
  createTax,
  updateTax,
  archiveTax,
  restoreTax,
  fetchCatalogLookups,
} from "@/lib/catalog-api";
import { DataTable, DataTableColumn } from "@/components/catalog/data-table";
import { StateBadge } from "@/components/catalog/state-badge";
import { PercentInput } from "@/components/catalog/percent-input";
import { ArchiveConfirmDialog } from "@/components/catalog/archive-confirm-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
import { Plus, MoreHorizontal, Percent } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";

const ALL_PRODUCT_TYPES = [
  { label: "Software", value: "software" },
  { label: "Add-on", value: "add_on" },
  { label: "Service", value: "service" },
  { label: "Goods", value: "goods" },
];

export default function TaxesPage() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("tax:write");

  // Filters & Search
  const [searchQuery, setSearchQuery] = React.useState("");
  const [scopeFilter, setScopeFilter] = React.useState<string | undefined>(undefined);
  const [activeFilter, setActiveFilter] = React.useState<string | undefined>(undefined);

  // Keyset pagination cursor stack
  const [cursor, setCursor] = React.useState<string | null>(null);
  const [cursorStack, setCursorStack] = React.useState<string[]>([]);

  // Keyset query with TanStack Query
  const {
    data: taxesData,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: ["taxes", cursor, searchQuery, scopeFilter, activeFilter],
    queryFn: () =>
      fetchTaxes({
        cursor,
        limit: 25,
        q: searchQuery || undefined,
        scope: scopeFilter,
        is_active:
          activeFilter === undefined ? undefined : activeFilter === "true",
      }),
  });

  const taxes = taxesData?.items ?? [];
  const nextCursor = taxesData?.next_cursor ?? null;
  const hasMore = taxesData?.has_more ?? false;

  // Lookups for products
  const { data: lookups } = useQuery({
    queryKey: ["catalog", "lookups"],
    queryFn: fetchCatalogLookups,
  });

  // Sheet Create / Edit
  const [sheetOpen, setSheetOpen] = React.useState(false);
  const [editingTax, setEditingTax] = React.useState<TaxItem | null>(null);
  const [formSubmitting, setFormSubmitting] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  // Form Fields
  const [name, setName] = React.useState("");
  const [ratePercent, setRatePercent] = React.useState("18.00");
  const [priceIncluded, setPriceIncluded] = React.useState(false);
  const [scope, setScope] = React.useState<"all" | "product_types" | "specific_products">("all");
  const [selectedProductTypes, setSelectedProductTypes] = React.useState<string[]>([]);
  const [selectedProductIds, setSelectedProductIds] = React.useState<string[]>([]);

  // Archive Confirm
  const [confirmItem, setConfirmItem] = React.useState<{ tax: TaxItem; isRestore: boolean } | null>(null);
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
    setEditingTax(null);
    setName("");
    setRatePercent("18.00");
    setPriceIncluded(false);
    setScope("all");
    setSelectedProductTypes([]);
    setSelectedProductIds([]);
    setFormError(null);
    setSheetOpen(true);
  };

  const handleOpenEdit = (t: TaxItem) => {
    setEditingTax(t);
    setName(t.name);
    setRatePercent(t.rate_percent);
    setPriceIncluded(t.price_included);
    setScope(t.scope);
    setSelectedProductTypes(t.product_types || []);
    setSelectedProductIds(t.specific_product_ids || []);
    setFormError(null);
    setSheetOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setFormError("Tax name is required.");
      return;
    }
    const rate = parseFloat(ratePercent);
    if (isNaN(rate) || rate < 0 || rate > 100) {
      setFormError("Tax rate must be between 0.00% and 100.00%.");
      return;
    }
    if (scope === "product_types" && selectedProductTypes.length === 0) {
      setFormError("Select at least one product type for product_types scope.");
      return;
    }
    if (scope === "specific_products" && selectedProductIds.length === 0) {
      setFormError("Select at least one product for specific_products scope.");
      return;
    }

    setFormSubmitting(true);
    setFormError(null);

    try {
      const payload = {
        name: name.trim(),
        rate_percent: ratePercent,
        price_included: priceIncluded,
        scope,
        product_types: scope === "product_types" ? selectedProductTypes : null,
        specific_product_ids:
          scope === "specific_products" ? selectedProductIds : [],
      };

      if (editingTax) {
        await updateTax(editingTax.id, payload);
        toast.success("Tax rule updated successfully.");
      } else {
        await createTax(payload);
        toast.success("Tax rule created successfully.");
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
        await restoreTax(confirmItem.tax.id);
        toast.success(`Tax "${confirmItem.tax.name}" restored.`);
      } else {
        await archiveTax(confirmItem.tax.id);
        toast.success(`Tax "${confirmItem.tax.name}" archived.`);
      }
      setConfirmItem(null);
      refetch();
    } finally {
      setConfirmLoading(false);
    }
  };

  const columns: DataTableColumn<TaxItem>[] = [
    {
      id: "name",
      header: "Tax Name",
      cell: (t) => (
        <div>
          <div className="font-semibold text-text">{t.name}</div>
          <div className="text-[11px] text-text-muted">
            {t.price_included ? (
              <span className="text-[var(--info)] font-medium">
                Price Included (Gross)
              </span>
            ) : (
              <span>Exclusive (Added to Net)</span>
            )}
          </div>
        </div>
      ),
    },
    {
      id: "rate",
      header: "Rate",
      cell: (t) => (
        <span className="font-mono font-bold text-text tabular-nums text-sm">
          {t.rate_percent}%
        </span>
      ),
    },
    {
      id: "scope",
      header: "Scope & Target",
      cell: (t) => {
        if (t.scope === "all") {
          return (
            <Badge variant="outline" className="text-[11px] bg-surface">
              All Products & Plans
            </Badge>
          );
        }
        if (t.scope === "product_types") {
          return (
            <div className="space-y-1">
              <Badge variant="outline" className="text-[11px] bg-surface">
                Product Types
              </Badge>
              <div className="text-[11px] text-text-muted">
                {t.product_types?.join(", ") || "None"}
              </div>
            </div>
          );
        }
        return (
          <Badge variant="outline" className="text-[11px] bg-surface">
            {t.specific_product_ids?.length || 0} Specific Product(s)
          </Badge>
        );
      },
    },
    {
      id: "status",
      header: "Status",
      cell: (t) => <StateBadge state={t.is_active ? "active" : "archived"} />,
    },
    {
      id: "actions",
      header: "",
      className: "w-10 text-right",
      cell: (t) => (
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
            <DropdownMenuItem onClick={() => handleOpenEdit(t)}>
              {canWrite ? "Edit tax rule" : "View details"}
            </DropdownMenuItem>
            {canWrite && (
              <>
                {t.is_active ? (
                  <DropdownMenuItem
                    onClick={() => setConfirmItem({ tax: t, isRestore: false })}
                    className="text-[var(--danger)] focus:text-[var(--danger)]"
                  >
                    Archive tax
                  </DropdownMenuItem>
                ) : (
                  <DropdownMenuItem
                    onClick={() => setConfirmItem({ tax: t, isRestore: true })}
                    className="text-[var(--success)] focus:text-[var(--success)]"
                  >
                    Restore tax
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
            <Percent className="h-5 w-5 text-primary" /> Tax Rules
          </h1>
          <p className="text-xs text-text-muted mt-0.5">
            Configure rates, inclusive/exclusive calculation, and product
            scoping.
          </p>
        </div>

        {canWrite && (
          <Button
            onClick={handleOpenCreate}
            size="sm"
            className="gap-1.5 shadow-sm"
          >
            <Plus className="h-4 w-4" /> Create Tax Rule
          </Button>
        )}
      </div>

      <DataTable
        columns={columns}
        data={taxes}
        isLoading={isLoading}
        searchQuery={searchQuery}
        onSearchChange={(q) => {
          setSearchQuery(q);
          setCursor(null);
          setCursorStack([]);
        }}
        searchPlaceholder="Search tax rules by name..."
        filters={[
          {
            id: "scope",
            label: "Scope",
            options: [
              { label: "All Products & Plans", value: "all" },
              { label: "Product Types", value: "product_types" },
              { label: "Specific Products", value: "specific_products" },
            ],
            selectedValue: scopeFilter,
            onSelect: (val) => {
              setScopeFilter(val);
              setCursor(null);
              setCursorStack([]);
            },
          },
          {
            id: "status",
            label: "Status",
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
        emptyTitle="No tax rules found"
        emptyDescription="Create tax rules such as GST, VAT, or Sales Tax."
        emptyAction={
          canWrite ? (
            <Button
              onClick={handleOpenCreate}
              size="sm"
              className="gap-1.5 mt-2"
            >
              <Plus className="h-4 w-4" /> Add Tax Rule
            </Button>
          ) : null
        }
      />

      {/* Tax Create / Edit Side Sheet */}
      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent className="w-full sm:max-w-xl overflow-y-auto">
          <SheetHeader>
            <SheetTitle className="text-base font-semibold">
              {editingTax
                ? canWrite
                  ? "Edit Tax Rule"
                  : "Tax Details"
                : "Create New Tax Rule"}
            </SheetTitle>
            <SheetDescription className="text-xs text-text-muted">
              Configure tax percentage, inclusive calculation, and applicable
              scope.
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
                  Tax Name <span className="text-[var(--danger)]">*</span>
                </Label>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. GST 18% or VAT Standard"
                  disabled={!canWrite}
                  className="text-xs"
                />
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Rate Percentage{" "}
                  <span className="text-[var(--danger)]">*</span>
                </Label>
                <PercentInput
                  value={ratePercent}
                  onChange={setRatePercent}
                  disabled={!canWrite}
                />
              </div>

              {/* Inclusive Pricing Switch */}
              <div className="rounded-lg border border-border bg-surface p-3.5 space-y-1.5 shadow-xs">
                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label className="text-xs font-semibold text-text cursor-pointer">
                      Price Included in Sales Price
                    </Label>
                    <p className="text-[11px] text-text-muted">
                      When enabled, product catalog prices already contain this
                      tax. The pricing engine extracts the base net value before
                      applying taxes.
                    </p>
                  </div>
                  <Switch
                    checked={priceIncluded}
                    onCheckedChange={setPriceIncluded}
                    disabled={!canWrite}
                  />
                </div>
              </div>

              {/* Scope Selection */}
              <div className="space-y-2 pt-2 border-t border-border">
                <Label className="text-xs font-semibold text-text">
                  Application Scope
                </Label>
                <select
                  value={scope}
                  onChange={(e) =>
                    setScope(
                      e.target.value as
                        "all" | "product_types" | "specific_products",
                    )
                  }
                  disabled={!canWrite}
                  className="w-full h-9 rounded-md border border-border bg-surface px-3 text-xs font-medium text-text focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  <option value="all">All Products and Recurring Plans</option>
                  <option value="product_types">Selected Product Types</option>
                  <option value="specific_products">
                    Specific Individual Products
                  </option>
                </select>
              </div>

              {/* Scope: product_types multiselect */}
              {scope === "product_types" && (
                <div className="space-y-2 p-3 rounded-md border border-border bg-muted/20">
                  <Label className="text-xs font-medium text-text">
                    Select Product Types{" "}
                    <span className="text-[var(--danger)]">*</span>
                  </Label>
                  <div className="grid grid-cols-2 gap-2">
                    {ALL_PRODUCT_TYPES.map((pt) => {
                      const isChecked = selectedProductTypes.includes(pt.value);
                      return (
                        <label
                          key={pt.value}
                          className="flex items-center gap-2 text-xs p-2 rounded border border-border bg-surface cursor-pointer hover:bg-surface-raised"
                        >
                          <input
                            type="checkbox"
                            checked={isChecked}
                            onChange={(e) => {
                              if (!canWrite) return;
                              if (e.target.checked) {
                                setSelectedProductTypes((prev) => [
                                  ...prev,
                                  pt.value,
                                ]);
                              } else {
                                setSelectedProductTypes((prev) =>
                                  prev.filter((v) => v !== pt.value),
                                );
                              }
                            }}
                            disabled={!canWrite}
                            className="rounded border-border text-primary focus:ring-primary"
                          />
                          <span className="font-medium text-text">
                            {pt.label}
                          </span>
                        </label>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Scope: specific_products picker */}
              {scope === "specific_products" && (
                <div className="space-y-2 p-3 rounded-md border border-border bg-muted/20 max-h-56 overflow-y-auto">
                  <Label className="text-xs font-medium text-text">
                    Select Products{" "}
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
                            <span className="text-[11px] font-mono text-text-muted">
                              {p.sku || p.type}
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
                    : editingTax
                      ? "Update Tax Rule"
                      : "Create Tax Rule"}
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
              ? `Restore Tax Rule: ${confirmItem.tax.name}`
              : `Archive Tax Rule: ${confirmItem.tax.name}`
          }
          description={
            confirmItem.isRestore
              ? "This tax rule will be reactivated and will immediately apply to calculations for eligible products and plans."
              : "This tax rule will be archived. It will not apply to new pricing previews or subscriptions, but existing records are preserved."
          }
          confirmLabel={confirmItem.isRestore ? "Restore Tax" : "Archive Tax"}
          isRestore={confirmItem.isRestore}
          isLoading={confirmLoading}
          onConfirm={handleConfirmAction}
        />
      )}
    </div>
  );
}
