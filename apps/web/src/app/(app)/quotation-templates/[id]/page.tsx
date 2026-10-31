"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/providers/auth-provider";
import {
  fetchQuotationTemplate,
  createQuotationTemplate,
  updateQuotationTemplate,
  duplicateQuotationTemplate,
  fetchCatalogLookups,
  CatalogLookups,
  fetchProducts,
  ProductItem,
  previewPricing,
  PricingPreviewResponse,
} from "@/lib/catalog-api";
import { Money } from "@/components/app/money";
import { MoneyInput } from "@/components/catalog/money-input";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  ChevronLeft,
  Plus,
  Trash2,
  ArrowUp,
  ArrowDown,
  Copy,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  FileText,
  Calculator,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";

interface EditorLineState {
  id?: string;
  product_id: string;
  quantity: number;
  unit_price_override: string;
  selected_variant_ids: string[];
  sort_order: number;
}

function QuotationTemplateEditorInner() {
  const params = useParams<{ id: string }>();
  const id = params?.id || "new";
  const isNew = id === "new";

  const { hasPermission } = useAuth();
  const canWrite = hasPermission("template:write");
  const router = useRouter();

  // Template Form State
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [validityDays, setValidityDays] = React.useState("30");
  const [planId, setPlanId] = React.useState("");
  const [lines, setLines] = React.useState<EditorLineState[]>([]);

  // Metadata & Lookups
  const [lookups, setLookups] = React.useState<CatalogLookups | null>(null);
  const [activeProducts, setActiveProducts] = React.useState<ProductItem[]>([]);
  const [isLoading, setIsLoading] = React.useState(true);
  const [isSaving, setIsSaving] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  // Live Pricing Preview State
  const [pricingPreview, setPricingPreview] =
    React.useState<PricingPreviewResponse | null>(null);
  const [pricingLoading, setPricingLoading] = React.useState(false);
  const [pricingError, setPricingError] = React.useState<string | null>(null);

  // Load initial data
  React.useEffect(() => {
    async function init() {
      setIsLoading(true);
      try {
        const [lookupsData, prodsData] = await Promise.all([
          fetchCatalogLookups(),
          fetchProducts({ limit: 100, is_active: true }),
        ]);
        setLookups(lookupsData);
        setActiveProducts(prodsData.items);

        if (!isNew) {
          const tmpl = await fetchQuotationTemplate(id);
          setName(tmpl.name);
          setDescription(tmpl.description || "");
          setValidityDays(String(tmpl.validity_days));
          setPlanId(tmpl.plan_id);
          setLines(
            tmpl.lines.map((ln) => ({
              id: ln.id,
              product_id: ln.product_id,
              quantity: ln.quantity,
              unit_price_override: ln.unit_price_override || "",
              selected_variant_ids: ln.selected_variant_ids || [],
              sort_order: ln.sort_order,
            })),
          );
        } else if (lookupsData.active_plans.length > 0) {
          setPlanId(lookupsData.active_plans[0].id);
        }
      } catch (err) {
        toast.error(
          "Failed to load quotation template: " +
            (err instanceof Error ? err.message : "Unknown error"),
        );
      } finally {
        setIsLoading(false);
      }
    }
    init();
  }, [id, isNew]);

  // Selected Plan helper
  const selectedPlan = React.useMemo(() => {
    return lookups?.active_plans.find((p) => p.id === planId) || null;
  }, [lookups, planId]);

  // Debounced Live Pricing Preview
  React.useEffect(() => {
    if (!planId || lines.length === 0) {
      return;
    }

    let ignore = false;
    const timer = setTimeout(async () => {
      setPricingLoading(true);
      try {
        const previewReq = {
          plan_id: planId,
          lines: lines
            .filter((l) => Boolean(l.product_id))
            .map((l) => ({
              product_id: l.product_id,
              variant_ids: l.selected_variant_ids,
              quantity: Math.max(1, l.quantity),
              unit_price_override: l.unit_price_override
                ? l.unit_price_override
                : null,
            })),
        };

        if (previewReq.lines.length === 0) {
          if (!ignore) setPricingPreview(null);
          return;
        }

        const res = await previewPricing(previewReq);
        if (!ignore) {
          setPricingPreview(res);
          setPricingError(null);
        }
      } catch (err) {
        if (!ignore) {
          setPricingError(
            err instanceof Error ? err.message : "Pricing calculation error",
          );
        }
      } finally {
        if (!ignore) {
          setPricingLoading(false);
        }
      }
    }, 300);

    return () => {
      ignore = true;
      clearTimeout(timer);
    };
  }, [planId, lines]);

  // Line item operations
  const handleAddLine = () => {
    if (activeProducts.length === 0) return;
    const defaultProd = activeProducts[0];
    const minQ = selectedPlan?.min_quantity || 1;
    setLines((prev) => [
      ...prev,
      {
        product_id: defaultProd.id,
        quantity: minQ,
        unit_price_override: "",
        selected_variant_ids: [],
        sort_order: prev.length,
      },
    ]);
  };

  const handleRemoveLine = (idx: number) => {
    setLines((prev) =>
      prev.filter((_, i) => i !== idx).map((l, i) => ({ ...l, sort_order: i })),
    );
  };

  const handleMoveLine = (idx: number, direction: "up" | "down") => {
    const targetIdx = direction === "up" ? idx - 1 : idx + 1;
    if (targetIdx < 0 || targetIdx >= lines.length) return;
    const reordered = [...lines];
    const temp = reordered[idx];
    reordered[idx] = reordered[targetIdx];
    reordered[targetIdx] = temp;
    setLines(reordered.map((l, i) => ({ ...l, sort_order: i })));
  };

  const handleLineProductChange = (idx: number, prodId: string) => {
    setLines((prev) =>
      prev.map((ln, i) =>
        i === idx
          ? {
              ...ln,
              product_id: prodId,
              selected_variant_ids: [], // Reset variants for new product
            }
          : ln,
      ),
    );
  };

  const handleLineVariantToggle = (
    lineIdx: number,
    attribute: string,
    variantId: string,
    product: ProductItem,
  ) => {
    setLines((prev) =>
      prev.map((ln, i) => {
        if (i !== lineIdx) return ln;

        // One-value-per-attribute rule:
        // Find existing variant for this attribute if any
        const attrVariantIds = new Set(
          product.variants
            .filter((v) => v.attribute === attribute)
            .map((v) => v.id),
        );

        const currentSelected = ln.selected_variant_ids.filter(
          (vid) => !attrVariantIds.has(vid),
        );

        // If toggling on, add variantId. If clicking the already selected one, uncheck it.
        if (!ln.selected_variant_ids.includes(variantId)) {
          currentSelected.push(variantId);
        }

        return {
          ...ln,
          selected_variant_ids: currentSelected,
        };
      }),
    );
  };

  const handleLineFieldChange = (
    idx: number,
    field: "quantity" | "unit_price_override",
    value: string | number,
  ) => {
    setLines((prev) =>
      prev.map((ln, i) => (i === idx ? { ...ln, [field]: value } : ln)),
    );
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setFormError("Template name is required.");
      return;
    }
    if (!planId) {
      setFormError("Select an associated plan.");
      return;
    }
    const valDays = parseInt(validityDays, 10);
    if (isNaN(valDays) || valDays < 1) {
      setFormError("Validity days must be at least 1.");
      return;
    }
    if (lines.length === 0) {
      setFormError("Template must have at least one line item.");
      return;
    }

    const minQ = selectedPlan?.min_quantity || 1;
    for (let i = 0; i < lines.length; i++) {
      if (lines[i].quantity < minQ) {
        setFormError(
          `Line ${i + 1} quantity (${lines[i].quantity}) is less than plan minimum (${minQ}).`,
        );
        return;
      }
    }

    setIsSaving(true);
    setFormError(null);

    try {
      const payload = {
        name: name.trim(),
        description: description.trim() || null,
        validity_days: valDays,
        plan_id: planId,
        lines: lines.map((ln, i) => ({
          product_id: ln.product_id,
          quantity: ln.quantity,
          unit_price_override: ln.unit_price_override
            ? ln.unit_price_override
            : null,
          variant_ids: ln.selected_variant_ids,
          sort_order: i,
        })),
      };

      if (isNew) {
        const created = await createQuotationTemplate(payload);
        toast.success("Quotation template created successfully.");
        router.push(`/quotation-templates/${created.id}`);
      } else {
        await updateQuotationTemplate(id, payload);
        toast.success("Quotation template updated successfully.");
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError("An unexpected error occurred while saving.");
      }
    } finally {
      setIsSaving(false);
    }
  };

  const handleDuplicate = async () => {
    if (isNew) return;
    try {
      const dup = await duplicateQuotationTemplate(id);
      toast.success(`Template duplicated as "${dup.name}".`);
      router.push(`/quotation-templates/${dup.id}`);
    } catch (err) {
      toast.error(
        "Failed to duplicate template: " +
          (err instanceof Error ? err.message : "Unknown error"),
      );
    }
  };

  if (isLoading) {
    return (
      <div className="p-8 text-center text-xs text-text-muted">
        Loading quotation template editor...
      </div>
    );
  }

  return (
    <div className="space-y-6 p-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <Link
            href="/quotation-templates"
            className="inline-flex items-center text-xs text-text-muted hover:text-text transition-colors gap-1 mb-1"
          >
            <ChevronLeft className="h-3.5 w-3.5" /> Back to Quotation Templates
          </Link>
          <h1 className="text-xl font-bold tracking-tight text-text flex items-center gap-2">
            <FileText className="h-5 w-5 text-primary" />
            {isNew ? "Create Quotation Template" : `Edit Template: ${name}`}
          </h1>
        </div>

        <div className="flex items-center gap-2">
          {!isNew && canWrite && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleDuplicate}
              className="gap-1.5"
            >
              <Copy className="h-4 w-4" /> Duplicate
            </Button>
          )}
          {canWrite && (
            <Button
              type="submit"
              form="template-form"
              size="sm"
              disabled={isSaving}
              className="gap-1.5 shadow-sm"
            >
              <CheckCircle2 className="h-4 w-4" />
              {isSaving
                ? "Saving..."
                : isNew
                  ? "Create Template"
                  : "Save Changes"}
            </Button>
          )}
        </div>
      </div>

      {formError && (
        <div className="rounded-md border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-3 text-xs text-[var(--danger)] flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{formError}</span>
        </div>
      )}

      {/* Main Grid: Left side Editor Form, Right side Sticky Live Pricing Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Form & Lines Editor */}
        <div className="lg:col-span-8 space-y-6">
          <form id="template-form" onSubmit={handleSave} className="space-y-6">
            {/* Header Details Card */}
            <div className="rounded-lg border border-border bg-surface p-5 space-y-4 shadow-xs">
              <h2 className="text-sm font-semibold text-text">
                Template Details
              </h2>

              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Template Name <span className="text-[var(--danger)]">*</span>
                </Label>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Standard Enterprise Bundle"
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
                  placeholder="Terms, scope of work, or contract description..."
                  disabled={!canWrite}
                  className="text-xs min-h-[60px]"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Associated Plan{" "}
                    <span className="text-[var(--danger)]">*</span>
                  </Label>
                  <select
                    value={planId}
                    onChange={(e) => setPlanId(e.target.value)}
                    disabled={!canWrite}
                    className="w-full h-9 rounded-md border border-border bg-surface px-3 text-xs font-medium text-text focus:outline-none focus:ring-1 focus:ring-primary"
                  >
                    {lookups?.active_plans.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.billing_period} • Min {p.min_quantity} qty)
                      </option>
                    ))}
                  </select>
                  {selectedPlan && (
                    <div className="text-[11px] text-text-muted flex items-center justify-between px-0.5">
                      <span>Recurring plan fee: ₹{selectedPlan.price}</span>
                      <span>
                        Min line quantity: {selectedPlan.min_quantity}
                      </span>
                    </div>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Validity (Days){" "}
                    <span className="text-[var(--danger)]">*</span>
                  </Label>
                  <Input
                    type="number"
                    min="1"
                    value={validityDays}
                    onChange={(e) => setValidityDays(e.target.value)}
                    disabled={!canWrite}
                    className="text-xs font-mono"
                  />
                  <p className="text-[11px] text-text-muted">
                    Quotations generated from this template will expire after
                    this period.
                  </p>
                </div>
              </div>
            </div>

            {/* Line Items Card */}
            <div className="rounded-lg border border-border bg-surface p-5 space-y-4 shadow-xs">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-text">
                    Line Items
                  </h2>
                  <p className="text-xs text-text-muted">
                    Products and optional variants included in this quotation
                    template.
                  </p>
                </div>
                {canWrite && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={handleAddLine}
                    className="gap-1.5 text-xs h-8"
                  >
                    <Plus className="h-3.5 w-3.5" /> Add Product Line
                  </Button>
                )}
              </div>

              {lines.length === 0 ? (
                <div className="rounded-md border border-dashed border-border p-6 text-center text-xs text-text-muted">
                  No line items added yet. Click &quot;Add Product Line&quot; to
                  configure offerings.
                </div>
              ) : (
                <div className="space-y-3">
                  {lines.map((ln, idx) => {
                    const product = activeProducts.find(
                      (p) => p.id === ln.product_id,
                    );
                    const minQ = selectedPlan?.min_quantity || 1;
                    const hasQtyError = ln.quantity < minQ;

                    // Group variants by attribute
                    const variantsByAttribute: Record<
                      string,
                      Array<{ id: string; value: string; extra_price: string }>
                    > = {};
                    if (product && product.variants) {
                      product.variants.forEach((v) => {
                        if (!variantsByAttribute[v.attribute]) {
                          variantsByAttribute[v.attribute] = [];
                        }
                        variantsByAttribute[v.attribute].push(v);
                      });
                    }

                    return (
                      <div
                        key={`line-${idx}`}
                        className="rounded-lg border border-border bg-surface p-3.5 space-y-3 shadow-xs transition-colors"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            <span className="flex h-5 w-5 items-center justify-center rounded bg-muted text-[11px] font-mono font-semibold text-text">
                              {idx + 1}
                            </span>
                            <span className="text-xs font-semibold text-text">
                              {product?.name || "Select Product"}
                            </span>
                          </div>

                          <div className="flex items-center gap-1">
                            {canWrite && (
                              <>
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="icon"
                                  disabled={idx === 0}
                                  onClick={() => handleMoveLine(idx, "up")}
                                  className="h-7 w-7 text-text-muted hover:text-text"
                                  aria-label="Move line up"
                                >
                                  <ArrowUp className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="icon"
                                  disabled={idx === lines.length - 1}
                                  onClick={() => handleMoveLine(idx, "down")}
                                  className="h-7 w-7 text-text-muted hover:text-text"
                                  aria-label="Move line down"
                                >
                                  <ArrowDown className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="icon"
                                  onClick={() => handleRemoveLine(idx)}
                                  className="h-7 w-7 text-text-muted hover:text-[var(--danger)]"
                                  aria-label="Delete line"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </Button>
                              </>
                            )}
                          </div>
                        </div>

                        {/* Product Picker & Pricing Controls */}
                        <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
                          <div className="sm:col-span-6 space-y-1">
                            <Label className="text-[11px] font-medium text-text-muted">
                              Product
                            </Label>
                            <select
                              value={ln.product_id}
                              onChange={(e) =>
                                handleLineProductChange(idx, e.target.value)
                              }
                              disabled={!canWrite}
                              className="w-full h-8 rounded border border-border bg-surface px-2.5 text-xs text-text focus:outline-none focus:ring-1 focus:ring-primary"
                            >
                              {activeProducts.map((p) => (
                                <option key={p.id} value={p.id}>
                                  {p.name} (Base: ₹{p.sales_price})
                                </option>
                              ))}
                            </select>
                          </div>

                          <div className="sm:col-span-3 space-y-1">
                            <Label className="text-[11px] font-medium text-text-muted">
                              Quantity (Min {minQ})
                            </Label>
                            <Input
                              type="number"
                              min="1"
                              value={ln.quantity}
                              onChange={(e) =>
                                handleLineFieldChange(
                                  idx,
                                  "quantity",
                                  parseInt(e.target.value, 10) || 1,
                                )
                              }
                              disabled={!canWrite}
                              className={`h-8 text-xs font-mono ${
                                hasQtyError ? "border-[var(--danger)]" : ""
                              }`}
                            />
                          </div>

                          <div className="sm:col-span-3 space-y-1">
                            <Label className="text-[11px] font-medium text-text-muted">
                              Price Override
                            </Label>
                            <MoneyInput
                              value={ln.unit_price_override}
                              onChange={(val) =>
                                handleLineFieldChange(
                                  idx,
                                  "unit_price_override",
                                  val,
                                )
                              }
                              placeholder="Default"
                              disabled={!canWrite}
                              className="h-8 text-xs"
                            />
                          </div>
                        </div>

                        {/* Variants Picker (Grouped by Attribute, One Value per Attribute) */}
                        {product &&
                          Object.keys(variantsByAttribute).length > 0 && (
                            <div className="space-y-2 pt-2 border-t border-border/50">
                              <Label className="text-[11px] font-medium text-text-muted">
                                Product Variants (Select at most one value per
                                attribute):
                              </Label>
                              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                                {Object.entries(variantsByAttribute).map(
                                  ([attr, vList]) => (
                                    <div
                                      key={attr}
                                      className="rounded border border-border/60 bg-muted/20 p-2 space-y-1.5"
                                    >
                                      <span className="text-[11px] font-semibold text-text">
                                        {attr}:
                                      </span>
                                      <div className="flex flex-wrap gap-1.5">
                                        {vList.map((v) => {
                                          const isSelected =
                                            ln.selected_variant_ids.includes(
                                              v.id,
                                            );
                                          return (
                                            <button
                                              key={v.id}
                                              type="button"
                                              disabled={!canWrite}
                                              onClick={() =>
                                                handleLineVariantToggle(
                                                  idx,
                                                  attr,
                                                  v.id,
                                                  product,
                                                )
                                              }
                                              className={`text-[11px] px-2 py-0.5 rounded border transition-colors ${
                                                isSelected
                                                  ? "bg-primary text-primary-foreground border-primary font-semibold"
                                                  : "bg-surface border-border text-text hover:bg-surface-raised"
                                              }`}
                                            >
                                              {v.value} (+₹{v.extra_price})
                                            </button>
                                          );
                                        })}
                                      </div>
                                    </div>
                                  ),
                                )}
                              </div>
                            </div>
                          )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </form>
        </div>

        {/* Right Column: Sticky Live Pricing Panel */}
        <div className="lg:col-span-4 sticky top-6 space-y-4">
          <div className="rounded-xl border border-border bg-surface p-5 shadow-sm space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-border">
              <h3 className="text-sm font-bold text-text flex items-center gap-2">
                <Calculator className="h-4 w-4 text-primary" /> Live Pricing
                Preview
              </h3>
              {pricingLoading && (
                <span className="text-[11px] text-text-muted animate-pulse">
                  Computing...
                </span>
              )}
            </div>

            {pricingError && (
              <div className="rounded-md border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-2.5 text-xs text-[var(--danger)]">
                {pricingError}
              </div>
            )}

            {!pricingPreview && !pricingLoading && (
              <p className="text-xs text-text-muted italic text-center py-4">
                Add products to calculate live pricing and taxes.
              </p>
            )}

            {pricingPreview && (
              <div className="space-y-3.5 text-xs">
                {/* Line Items Breakdown */}
                <div className="space-y-2">
                  <span className="text-[11px] font-semibold text-text-muted uppercase tracking-wider block">
                    Product Lines
                  </span>
                  {pricingPreview.lines.map((ln) => (
                    <div
                      key={ln.line_index}
                      className="p-2 rounded bg-surface-raised border border-border/50 space-y-1"
                    >
                      <div className="flex justify-between font-medium text-text">
                        <span>
                          {ln.product_name}{" "}
                          <span className="font-mono text-text-muted">
                            x{ln.quantity}
                          </span>
                        </span>
                        <Money amount={ln.line_gross} />
                      </div>
                      <div className="text-[11px] text-text-muted flex justify-between">
                        <span>Unit Price: ₹{ln.unit_price}</span>
                        <span>Net: ₹{ln.taxable_net}</span>
                      </div>
                      {ln.applied_discount_id && (
                        <div className="flex justify-between text-[11px] text-[var(--success)] font-medium">
                          <span>Discount ({ln.applied_discount_name})</span>
                          <span>-₹{ln.discount_amount}</span>
                        </div>
                      )}
                      {ln.taxes && ln.taxes.length > 0 && (
                        <div className="text-[10px] text-text-muted space-y-0.5 pt-0.5">
                          {ln.taxes.map((tx) => (
                            <div
                              key={tx.tax_id}
                              className="flex justify-between"
                            >
                              <span>
                                {tx.tax_name} ({tx.rate_percent}%)
                              </span>
                              <span>₹{tx.amount}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                {/* Plan Recurring Fee Line */}
                <div className="p-2.5 rounded bg-muted/40 border border-border space-y-1">
                  <div className="flex justify-between font-semibold text-text">
                    <span>Recurring Plan Fee</span>
                    <Money amount={pricingPreview.plan_fee.gross_amount} />
                  </div>
                  <div className="text-[11px] text-text-muted flex justify-between">
                    <span>{pricingPreview.plan_fee.plan_name}</span>
                    <span className="capitalize">
                      {pricingPreview.plan_fee.billing_period}
                    </span>
                  </div>
                  {pricingPreview.plan_fee.taxes &&
                    pricingPreview.plan_fee.taxes.length > 0 && (
                      <div className="text-[10px] text-text-muted space-y-0.5 pt-0.5">
                        {pricingPreview.plan_fee.taxes.map((tx) => (
                          <div key={tx.tax_id} className="flex justify-between">
                            <span>
                              {tx.tax_name} ({tx.rate_percent}%)
                            </span>
                            <span>₹{tx.amount}</span>
                          </div>
                        ))}
                      </div>
                    )}
                </div>

                {/* Subscription-Level Discount (if any) */}
                {pricingPreview.order_discount_id && (
                  <div className="flex justify-between text-xs font-semibold text-[var(--success)] p-2 rounded bg-[var(--success-subtle)] border border-[var(--success-border)]">
                    <span>{pricingPreview.order_discount_name}</span>
                    <span>-₹{pricingPreview.order_discount_amount}</span>
                  </div>
                )}

                {/* Order Totals Summary */}
                <div className="pt-3 border-t border-border space-y-1.5">
                  <div className="flex justify-between text-text-muted">
                    <span>Pre-tax Subtotal:</span>
                    <Money amount={pricingPreview.totals.subtotal} />
                  </div>
                  <div className="flex justify-between text-[var(--success)]">
                    <span>Total Discounts:</span>
                    <span>-₹{pricingPreview.totals.discount_total}</span>
                  </div>
                  <div className="flex justify-between text-text-muted">
                    <span>Total Taxes:</span>
                    <Money amount={pricingPreview.totals.tax_total} />
                  </div>
                  <div className="flex justify-between text-base font-bold text-text pt-2 border-t border-border">
                    <span>Grand Total:</span>
                    <Money
                      amount={pricingPreview.totals.grand_total}
                      className="text-primary"
                    />
                  </div>
                </div>

                {pricingPreview.redeemed_discount_ids.length > 0 && (
                  <div className="rounded-md bg-muted/30 p-2 text-[10px] text-text-muted flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 text-primary" />
                    <span>
                      {pricingPreview.redeemed_discount_ids.length} discount
                      coupon(s) eligible for redemption on subscription
                      confirmation.
                    </span>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function QuotationTemplateEditorPage() {
  return (
    <React.Suspense
      fallback={
        <div className="p-8 text-center text-xs text-text-muted">
          Loading quotation template editor...
        </div>
      }
    >
      <QuotationTemplateEditorInner />
    </React.Suspense>
  );
}
