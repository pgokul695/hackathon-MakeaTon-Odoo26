"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/providers/auth-provider";
import {
  ProductItem,
  fetchProducts,
  createProduct,
  updateProduct,
  archiveProduct,
  restoreProduct,
  bulkReplaceVariants,
  fetchCatalogLookups,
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
import {
  Plus,
  MoreHorizontal,
  Package,
  Layers,
  Percent,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";

interface VariantFormState {
  id?: string;
  attribute: string;
  value: string;
  extra_price: string;
}

export default function ProductsPage() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("product:write");

  // Filters & Search
  const [searchQuery, setSearchQuery] = React.useState("");
  const [typeFilter, setTypeFilter] = React.useState<string | undefined>(undefined);
  const [activeFilter, setActiveFilter] = React.useState<string | undefined>(undefined);

  // Pagination cursor stack
  const [cursor, setCursor] = React.useState<string | null>(null);
  const [cursorStack, setCursorStack] = React.useState<string[]>([]);

  // Keyset query with TanStack Query
  const {
    data: productsData,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: ["products", cursor, searchQuery, typeFilter, activeFilter],
    queryFn: () =>
      fetchProducts({
        cursor,
        limit: 25,
        q: searchQuery || undefined,
        type: typeFilter,
        is_active:
          activeFilter === undefined ? undefined : activeFilter === "true",
      }),
  });

  const products = productsData?.items ?? [];
  const nextCursor = productsData?.next_cursor ?? null;
  const hasMore = productsData?.has_more ?? false;

  // Lookups (taxes, etc.)
  const { data: lookups } = useQuery({
    queryKey: ["catalog", "lookups"],
    queryFn: fetchCatalogLookups,
  });

  // Sheet Create / Edit
  const [sheetOpen, setSheetOpen] = React.useState(false);
  const [editingProduct, setEditingProduct] = React.useState<ProductItem | null>(null);
  const [formSubmitting, setFormSubmitting] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  // Form Fields
  const [name, setName] = React.useState("");
  const [sku, setSku] = React.useState("");
  const [type, setType] = React.useState<"software" | "add_on" | "service" | "goods">("software");
  const [salesPrice, setSalesPrice] = React.useState("0.00");
  const [costPrice, setCostPrice] = React.useState("0.00");
  const [notes, setNotes] = React.useState("");
  const [selectedTaxIds, setSelectedTaxIds] = React.useState<string[]>([]);
  const [variants, setVariants] = React.useState<VariantFormState[]>([]);

  // Archive Confirm Dialog
  const [confirmItem, setConfirmItem] = React.useState<{
    product: ProductItem;
    isRestore: boolean;
  } | null>(null);
  const [confirmLoading, setConfirmLoading] = React.useState(false);

  const handleNextPage = () => {
    if (nextCursor) {
      setCursorStack((prev) => [...prev, cursor || ""]);
      setCursor(nextCursor);
    }
  };

  const handlePrevPage = () => {
    if (cursorStack.length > 0) {
      const prevCursor = cursorStack[cursorStack.length - 1];
      setCursorStack((prev) => prev.slice(0, -1));
      setCursor(prevCursor || null);
    }
  };

  const handleOpenCreate = () => {
    setEditingProduct(null);
    setName("");
    setSku("");
    setType("software");
    setSalesPrice("0.00");
    setCostPrice("0.00");
    setNotes("");
    setSelectedTaxIds([]);
    setVariants([]);
    setFormError(null);
    setSheetOpen(true);
  };

  const handleOpenEdit = (p: ProductItem) => {
    setEditingProduct(p);
    setName(p.name);
    setSku(p.sku || "");
    setType(p.type);
    setSalesPrice(p.sales_price);
    setCostPrice(p.cost_price);
    setNotes(p.notes || "");
    setSelectedTaxIds(p.tax_ids || []);
    setVariants(
      p.variants.map((v) => ({
        id: v.id,
        attribute: v.attribute,
        value: v.value,
        extra_price: v.extra_price,
      })),
    );
    setFormError(null);
    setSheetOpen(true);
  };

  const handleAddVariant = () => {
    setVariants((prev) => [
      ...prev,
      { attribute: "", value: "", extra_price: "0.00" },
    ]);
  };

  const handleRemoveVariant = (index: number) => {
    setVariants((prev) => prev.filter((_, i) => i !== index));
  };

  const handleVariantChange = (
    index: number,
    field: keyof VariantFormState,
    val: string,
  ) => {
    setVariants((prev) =>
      prev.map((v, i) => (i === index ? { ...v, [field]: val } : v)),
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setFormError("Product name is required.");
      return;
    }
    setFormSubmitting(true);
    setFormError(null);

    try {
      const payload = {
        name: name.trim(),
        sku: sku.trim() || null,
        type,
        sales_price: salesPrice || "0.00",
        cost_price: costPrice || "0.00",
        notes: notes.trim() || null,
        tax_ids: selectedTaxIds,
      };

      let savedProduct: ProductItem;
      if (editingProduct) {
        savedProduct = await updateProduct(editingProduct.id, payload);
        toast.success("Product updated successfully.");
      } else {
        savedProduct = await createProduct(payload);
        toast.success("Product created successfully.");
      }

      // Save variants if any
      if (variants.length > 0) {
        await bulkReplaceVariants(
          savedProduct.id,
          variants
            .filter((v) => v.attribute.trim() && v.value.trim())
            .map((v) => ({
              attribute: v.attribute.trim(),
              value: v.value.trim(),
              extra_price: v.extra_price || "0.00",
            })),
        );
      } else if (editingProduct && editingProduct.variants.length > 0) {
        await bulkReplaceVariants(savedProduct.id, []);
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
        await restoreProduct(confirmItem.product.id);
        toast.success(`Product "${confirmItem.product.name}" restored.`);
      } else {
        await archiveProduct(confirmItem.product.id);
        toast.success(`Product "${confirmItem.product.name}" archived.`);
      }
      setConfirmItem(null);
      refetch();
    } finally {
      setConfirmLoading(false);
    }
  };

  // Live margin computation for form
  const liveMargin = React.useMemo(() => {
    const s = parseFloat(salesPrice) || 0;
    const c = parseFloat(costPrice) || 0;
    const m = s - c;
    const pct = s > 0 ? (m / s) * 100 : 0;
    return { amount: m.toFixed(2), percent: pct.toFixed(2) };
  }, [salesPrice, costPrice]);

  const columns: DataTableColumn<ProductItem>[] = [
    {
      id: "name",
      header: "Product / SKU",
      cell: (p) => (
        <div>
          <div className="font-semibold text-text">{p.name}</div>
          <div className="text-[11px] font-mono text-text-muted">
            {p.sku ? p.sku : <span className="italic">No SKU</span>}
          </div>
        </div>
      ),
    },
    {
      id: "type",
      header: "Type",
      cell: (p) => (
        <Badge
          variant="outline"
          className="text-[11px] font-medium capitalize bg-surface border-border"
        >
          {p.type.replace("_", " ")}
        </Badge>
      ),
    },
    {
      id: "sales_price",
      header: "Sales Price",
      cell: (p) => <Money amount={p.sales_price} />,
    },
    {
      id: "cost_price",
      header: "Cost Price",
      cell: (p) => <Money amount={p.cost_price} className="text-text-muted" />,
    },
    {
      id: "margin",
      header: "Margin",
      cell: (p) => (
        <div>
          <Money amount={p.margin} className="font-medium" />
          <span className="text-[11px] text-text-muted ml-1.5 font-mono">
            ({p.margin_percent}%)
          </span>
        </div>
      ),
    },
    {
      id: "variants",
      header: "Variants",
      cell: (p) => (
        <div className="text-xs">
          {p.variants && p.variants.length > 0 ? (
            <Badge variant="secondary" className="text-[11px] font-mono">
              {p.variants.length} variant{p.variants.length === 1 ? "" : "s"}
            </Badge>
          ) : (
            <span className="text-text-muted text-[11px]">—</span>
          )}
        </div>
      ),
    },
    {
      id: "status",
      header: "Status",
      cell: (p) => <StateBadge state={p.is_active ? "active" : "archived"} />,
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
              {canWrite ? "Edit product" : "View details"}
            </DropdownMenuItem>
            {canWrite && (
              <>
                {p.is_active ? (
                  <DropdownMenuItem
                    onClick={() =>
                      setConfirmItem({ product: p, isRestore: false })
                    }
                    className="text-[var(--danger)] focus:text-[var(--danger)]"
                  >
                    Archive product
                  </DropdownMenuItem>
                ) : (
                  <DropdownMenuItem
                    onClick={() =>
                      setConfirmItem({ product: p, isRestore: true })
                    }
                    className="text-[var(--success)] focus:text-[var(--success)]"
                  >
                    Restore product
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
            <Package className="h-5 w-5 text-primary" /> Products Catalog
          </h1>
          <p className="text-xs text-text-muted mt-0.5">
            Manage software, add-ons, services, variants, and pricing rules.
          </p>
        </div>

        {canWrite && (
          <Button
            onClick={handleOpenCreate}
            size="sm"
            className="gap-1.5 shadow-sm"
          >
            <Plus className="h-4 w-4" /> Create Product
          </Button>
        )}
      </div>

      <DataTable
        columns={columns}
        data={products}
        isLoading={isLoading}
        searchQuery={searchQuery}
        onSearchChange={(q) => {
          setSearchQuery(q);
          setCursor(null);
          setCursorStack([]);
        }}
        searchPlaceholder="Search products by name or SKU..."
        filters={[
          {
            id: "type",
            label: "Type",
            options: [
              { label: "Software", value: "software" },
              { label: "Add-on", value: "add_on" },
              { label: "Service", value: "service" },
              { label: "Goods", value: "goods" },
            ],
            selectedValue: typeFilter,
            onSelect: (val) => {
              setTypeFilter(val);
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
        emptyTitle="No products found"
        emptyDescription="Create your first catalog product or adjust your filters."
        emptyAction={
          canWrite ? (
            <Button
              onClick={handleOpenCreate}
              size="sm"
              className="gap-1.5 mt-2"
            >
              <Plus className="h-4 w-4" /> Add Product
            </Button>
          ) : null
        }
      />

      {/* Product Create / Edit Side Sheet */}
      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent className="w-full sm:max-w-xl overflow-y-auto">
          <SheetHeader>
            <SheetTitle className="text-base font-semibold">
              {editingProduct
                ? canWrite
                  ? "Edit Product"
                  : "Product Details"
                : "Create New Product"}
            </SheetTitle>
            <SheetDescription className="text-xs text-text-muted">
              Configure product details, pricing, variants, and assigned taxes.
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
                  Product Name <span className="text-[var(--danger)]">*</span>
                </Label>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Enterprise Cloud Suite"
                  disabled={!canWrite}
                  className="text-xs"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    SKU Code
                  </Label>
                  <Input
                    value={sku}
                    onChange={(e) => setSku(e.target.value.toUpperCase())}
                    placeholder="e.g. CRM-PRO-01"
                    disabled={!canWrite}
                    className="text-xs font-mono"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">Type</Label>
                  <select
                    value={type}
                    onChange={(e) =>
                      setType(
                        e.target.value as
                          "software" | "add_on" | "service" | "goods",
                      )
                    }
                    disabled={!canWrite}
                    className="w-full h-9 rounded-md border border-border bg-surface px-3 text-xs font-medium text-text focus:outline-none focus:ring-1 focus:ring-primary"
                  >
                    <option value="software">Software</option>
                    <option value="add_on">Add-on</option>
                    <option value="service">Service</option>
                    <option value="goods">Goods</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Sales Price <span className="text-[var(--danger)]">*</span>
                  </Label>
                  <MoneyInput
                    value={salesPrice}
                    onChange={setSalesPrice}
                    disabled={!canWrite}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Cost Price
                  </Label>
                  <MoneyInput
                    value={costPrice}
                    onChange={setCostPrice}
                    disabled={!canWrite}
                  />
                </div>
              </div>

              {/* Derived Margin Summary Banner */}
              <div className="rounded-md border border-border bg-muted/30 p-2.5 flex items-center justify-between text-xs">
                <span className="text-text-muted">Calculated Margin:</span>
                <div className="font-mono font-medium">
                  <span className="text-text font-bold">
                    ₹{liveMargin.amount}
                  </span>{" "}
                  <span className="text-text-muted">
                    ({liveMargin.percent}%)
                  </span>
                </div>
              </div>

              {/* Variants Section */}
              <div className="space-y-3 pt-2 border-t border-border">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5">
                    <Layers className="h-4 w-4 text-primary" />
                    <Label className="text-xs font-semibold text-text">
                      Product Variants
                    </Label>
                  </div>
                  {canWrite && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleAddVariant}
                      className="h-7 text-xs gap-1"
                    >
                      <Plus className="h-3.5 w-3.5" /> Add Variant
                    </Button>
                  )}
                </div>

                {variants.length === 0 ? (
                  <p className="text-xs text-text-muted italic bg-surface-raised p-2 rounded border border-border/50 text-center">
                    No variants added. Base price applies.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {variants.map((v, idx) => {
                      const baseP = parseFloat(salesPrice) || 0;
                      const extraP = parseFloat(v.extra_price) || 0;
                      const effP = Math.max(0, baseP + extraP).toFixed(2);

                      return (
                        <div
                          key={`var-edit-${idx}`}
                          className="rounded-md border border-border bg-surface p-2.5 space-y-2 shadow-xs"
                        >
                          <div className="grid grid-cols-12 gap-2 items-center">
                            <div className="col-span-4">
                              <Input
                                placeholder="Attribute (e.g. Brand)"
                                value={v.attribute}
                                onChange={(e) =>
                                  handleVariantChange(
                                    idx,
                                    "attribute",
                                    e.target.value,
                                  )
                                }
                                disabled={!canWrite}
                                className="text-xs h-8"
                              />
                            </div>
                            <div className="col-span-4">
                              <Input
                                placeholder="Value (e.g. Odoo)"
                                value={v.value}
                                onChange={(e) =>
                                  handleVariantChange(
                                    idx,
                                    "value",
                                    e.target.value,
                                  )
                                }
                                disabled={!canWrite}
                                className="text-xs h-8"
                              />
                            </div>
                            <div className="col-span-3">
                              <MoneyInput
                                value={v.extra_price}
                                onChange={(val) =>
                                  handleVariantChange(idx, "extra_price", val)
                                }
                                disabled={!canWrite}
                                className="h-8 text-xs"
                              />
                            </div>
                            {canWrite && (
                              <div className="col-span-1 text-right">
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="icon"
                                  onClick={() => handleRemoveVariant(idx)}
                                  className="h-7 w-7 text-text-muted hover:text-[var(--danger)]"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </Button>
                              </div>
                            )}
                          </div>
                          <div className="text-[11px] text-text-muted flex justify-between px-1">
                            <span>Extra price modifier</span>
                            <span className="font-mono font-medium text-text">
                              Effective unit price: ₹{effP}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Taxes Section */}
              <div className="space-y-3 pt-2 border-t border-border">
                <div className="flex items-center gap-1.5">
                  <Percent className="h-4 w-4 text-primary" />
                  <Label className="text-xs font-semibold text-text">
                    Assigned Taxes
                  </Label>
                </div>

                {lookups?.taxes && lookups.taxes.length > 0 ? (
                  <div className="space-y-1.5">
                    {lookups.taxes.map((t) => {
                      const isScopeAuto =
                        t.scope === "all" ||
                        (t.scope === "product_types" && type === "add_on");
                      const isChecked = selectedTaxIds.includes(t.id);

                      return (
                        <label
                          key={t.id}
                          className="flex items-center justify-between p-2 rounded border border-border bg-surface hover:bg-surface-raised cursor-pointer text-xs"
                        >
                          <div className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              checked={isChecked}
                              onChange={(e) => {
                                if (!canWrite) return;
                                if (e.target.checked) {
                                  setSelectedTaxIds((prev) => [...prev, t.id]);
                                } else {
                                  setSelectedTaxIds((prev) =>
                                    prev.filter((id) => id !== t.id),
                                  );
                                }
                              }}
                              disabled={!canWrite}
                              className="rounded border-border text-primary focus:ring-primary"
                            />
                            <span className="font-medium text-text">
                              {t.name}
                            </span>
                            <span className="font-mono text-text-muted">
                              ({t.rate_percent}%)
                            </span>
                          </div>

                          <div className="flex items-center gap-1.5">
                            {isScopeAuto && (
                              <Badge
                                variant="outline"
                                className="text-[10px] bg-muted/50 border-border"
                              >
                                Auto-applied ({t.scope})
                              </Badge>
                            )}
                            {t.price_included && (
                              <Badge
                                variant="outline"
                                className="text-[10px] text-[var(--info)] border-[var(--info-border)]"
                              >
                                Inclusive
                              </Badge>
                            )}
                          </div>
                        </label>
                      );
                    })}
                  </div>
                ) : (
                  <p className="text-xs text-text-muted italic">
                    No taxes configured in catalog.
                  </p>
                )}
              </div>

              <div className="space-y-1.5 pt-2 border-t border-border">
                <Label className="text-xs font-medium text-text">
                  Internal Notes
                </Label>
                <Textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional notes for catalog staff..."
                  disabled={!canWrite}
                  className="text-xs min-h-[60px]"
                />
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
                    : editingProduct
                      ? "Update Product"
                      : "Create Product"}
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
              ? `Restore Product: ${confirmItem.product.name}`
              : `Archive Product: ${confirmItem.product.name}`
          }
          description={
            confirmItem.isRestore
              ? "This product will be reactivated and will immediately become available in new quotation templates and line pickers."
              : "This product will be archived. It will be hidden from new template pickers, but existing history and references will be preserved."
          }
          confirmLabel={
            confirmItem.isRestore ? "Restore Product" : "Archive Product"
          }
          isRestore={confirmItem.isRestore}
          isLoading={confirmLoading}
          onConfirm={handleConfirmAction}
        />
      )}
    </div>
  );
}
