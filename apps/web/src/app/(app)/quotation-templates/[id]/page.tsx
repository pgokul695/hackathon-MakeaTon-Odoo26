"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/providers/auth-provider";
import { ApiError } from "@/lib/api-client";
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
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  ChevronLeft,
  Copy,
  CheckCircle2,
  AlertCircle,
  FileText,
} from "lucide-react";
import { toast } from "sonner";
import { LinesEditor, EditorLineState } from "@/components/subscriptions/lines-editor";
import { PricingPanel } from "@/components/subscriptions/pricing-panel";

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
            <LinesEditor
              lines={lines}
              onChange={setLines}
              activeProducts={activeProducts}
              minQuantity={selectedPlan?.min_quantity || 1}
              readOnly={!canWrite}
            />
          </form>
        </div>

        {/* Right Column: Sticky Live Pricing Panel */}
        <div className="lg:col-span-4 sticky top-6 space-y-4">
          <PricingPanel
            pricingPreview={pricingPreview}
            isLoading={pricingLoading}
            error={pricingError}
          />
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
