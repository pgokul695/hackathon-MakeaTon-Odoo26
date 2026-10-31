"use client";

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/providers/auth-provider";
import {
  createSubscription,
  SubscriptionCreateInput,
} from "@/lib/subscriptions-api";
import {
  fetchCatalogLookups,
  fetchProducts,
  previewPricing,
  fetchQuotationTemplates,
  fetchQuotationTemplate,
  ProductItem,
  PricingPreviewResponse,
} from "@/lib/catalog-api";
import { fetchPaymentTerms } from "@/lib/payment-terms-api";
import { CustomerCombobox } from "@/components/subscriptions/customer-combobox";
import { LinesEditor, EditorLineState } from "@/components/subscriptions/lines-editor";
import { PricingPanel } from "@/components/subscriptions/pricing-panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import {
  ChevronLeft,
  Calendar,
  Sparkles,
  Layers,
  FileText,
  CreditCard,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Repeat,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";

export default function NewSubscriptionPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const preselectedCustomerId = searchParams?.get("customer_id") || "";

  const { hasPermission } = useAuth();
  const canWrite = hasPermission("subscription:write");

  // Step 1: Customer
  const [customerId, setCustomerId] = React.useState<string>(preselectedCustomerId);

  // Step 2: Template
  const [selectedTemplateId, setSelectedTemplateId] = React.useState<string>("");

  // Step 3: Plan & Terms & Dates
  const [planId, setPlanId] = React.useState<string>("");
  const [paymentTermId, setPaymentTermId] = React.useState<string>("");

  // Default dates: start today, expiry = start + 1 year
  const getTodayString = () => {
    const d = new Date();
    return d.toISOString().split("T")[0];
  };

  const getOneYearLater = (startDateStr: string) => {
    try {
      const d = new Date(startDateStr);
      d.setFullYear(d.getFullYear() + 1);
      return d.toISOString().split("T")[0];
    } catch {
      return "";
    }
  };

  const [startDate, setStartDate] = React.useState<string>(getTodayString());
  const [expiryDate, setExpiryDate] = React.useState<string>(getOneYearLater(getTodayString()));
  const [notes, setNotes] = React.useState<string>("");

  // Step 4: Lines & Live Pricing
  const [lines, setLines] = React.useState<EditorLineState[]>([]);
  const [pricingPreview, setPricingPreview] = React.useState<PricingPreviewResponse | null>(null);
  const [pricingLoading, setPricingLoading] = React.useState(false);
  const [pricingError, setPricingError] = React.useState<string | null>(null);

  const [formError, setFormError] = React.useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = React.useState(false);

  // When start date changes, automatically update expiry to start + 1 year if not manually modified
  const handleStartDateChange = (val: string) => {
    setStartDate(val);
    if (val) {
      setExpiryDate(getOneYearLater(val));
    }
  };

  // Queries
  const { data: lookups } = useQuery({
    queryKey: ["catalog", "lookups"],
    queryFn: fetchCatalogLookups,
  });

  const { data: productsData } = useQuery({
    queryKey: ["products", "active"],
    queryFn: () => fetchProducts({ is_active: true, limit: 100 }),
  });
  const activeProducts = productsData?.items ?? [];

  const { data: paymentTerms } = useQuery({
    queryKey: ["payment-terms", "active"],
    queryFn: () => fetchPaymentTerms(true),
  });

  const { data: templatesData } = useQuery({
    queryKey: ["quotation-templates", "active"],
    queryFn: () => fetchQuotationTemplates({ is_active: true, limit: 50 }),
  });
  const activeTemplates = templatesData?.items ?? [];

  // Set default payment term if available
  React.useEffect(() => {
    if (paymentTerms && paymentTerms.length > 0 && !paymentTermId) {
      const termId = paymentTerms[0].id;
      setTimeout(() => setPaymentTermId(termId), 0);
    }
  }, [paymentTerms, paymentTermId]);

  // Set default plan if available and not from template
  React.useEffect(() => {
    if (lookups?.active_plans && lookups.active_plans.length > 0 && !planId && !selectedTemplateId) {
      const firstPlanId = lookups.active_plans[0].id;
      setTimeout(() => setPlanId(firstPlanId), 0);
    }
  }, [lookups, planId, selectedTemplateId]);

  // When a template is selected, pre-populate plan, validity, and lines
  const handleTemplateSelect = async (tmplId: string) => {
    setSelectedTemplateId(tmplId);
    if (!tmplId) return;

    try {
      const tmpl = await fetchQuotationTemplate(tmplId);
      setPlanId(tmpl.plan_id);

      // Map template lines to editor lines
      const mappedLines: EditorLineState[] = tmpl.lines.map((l, idx) => ({
        product_id: l.product_id,
        quantity: l.quantity,
        unit_price_override: l.unit_price_override || "",
        selected_variant_ids: l.selected_variant_ids || (l.variants ? l.variants.map((v) => v.id) : []),
        sort_order: idx,
      }));
      setLines(mappedLines);
      toast.success(`Copied configuration from template "${tmpl.name}".`);
    } catch {
      toast.error("Failed to load template details.");
    }
  };

  // Selected plan metadata
  const selectedPlan = lookups?.active_plans.find((p) => p.id === planId);

  // Debounced Live Pricing Preview
  React.useEffect(() => {
    if (!planId || lines.length === 0) {
      setTimeout(() => {
        setPricingPreview(null);
        setPricingError(null);
      }, 0);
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
              unit_price_override: l.unit_price_override ? l.unit_price_override : null,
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
            err instanceof Error ? err.message : "Pricing engine preview error"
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

  // Submit Handler
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customerId) {
      setFormError("Please select a customer.");
      return;
    }
    if (!planId) {
      setFormError("Please select an associated plan.");
      return;
    }
    if (!paymentTermId) {
      setFormError("Please select a payment term.");
      return;
    }
    if (!startDate || !expiryDate) {
      setFormError("Start date and expiry date are required.");
      return;
    }
    if (expiryDate <= startDate) {
      setFormError("Expiry date must be strictly after start date.");
      return;
    }

    setIsSubmitting(true);
    setFormError(null);

    try {
      const payload: SubscriptionCreateInput = {
        customer_id: customerId,
        template_id: selectedTemplateId || undefined,
        plan_id: planId,
        start_date: startDate,
        expiry_date: expiryDate,
        payment_term_id: paymentTermId,
        notes: notes.trim() || undefined,
        lines:
          lines.length > 0
            ? lines.map((l, idx) => ({
                product_id: l.product_id,
                quantity: l.quantity,
                unit_price_override: l.unit_price_override ? l.unit_price_override : undefined,
                variant_ids: l.selected_variant_ids,
                sort_order: idx,
              }))
            : undefined,
      };

      const created = await createSubscription(payload);
      toast.success(`Subscription ${created.number} created as Draft.`);
      router.push(`/subscriptions/${created.id}`);
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError(err instanceof Error ? err.message : "Failed to create subscription.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Back button */}
      <Button
        variant="ghost"
        size="sm"
        onClick={() => router.push("/subscriptions")}
        className="gap-1.5 text-xs text-text-muted hover:text-text h-8 px-2"
      >
        <ChevronLeft className="h-4 w-4" /> Back to Subscriptions
      </Button>

      {/* Header */}
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text flex items-center gap-2">
          <Repeat className="h-5 w-5 text-primary" /> Create New Subscription
        </h1>
        <p className="text-xs text-text-muted">
          Generate a draft subscription or prepare a quotation from a pre-configured template.
        </p>
      </div>

      {formError && (
        <div className="rounded-lg border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-3 text-xs text-[var(--danger)]">
          {formError}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Form & Stepper */}
        <div className="lg:col-span-8 space-y-5">
          <form onSubmit={handleSubmit} className="space-y-5">
            {/* Step 1: Customer Selection */}
            <div className="rounded-xl border border-border bg-surface p-5 space-y-4 shadow-xs">
              <div className="flex items-center gap-2 pb-2 border-b border-border">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-primary text-[11px] font-bold text-primary-foreground">
                  1
                </span>
                <h2 className="text-sm font-semibold text-text">Customer Account</h2>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Select Customer <span className="text-[var(--danger)]">*</span>
                </Label>
                <CustomerCombobox
                  value={customerId}
                  onChange={setCustomerId}
                  placeholder="Search and choose customer..."
                />
                <p className="text-[10px] text-text-muted">
                  Search by contact name, company name, or email address. Click &quot;+ Create new customer&quot; if not found.
                </p>
              </div>
            </div>

            {/* Step 2: Quotation Template (Optional) */}
            <div className="rounded-xl border border-border bg-surface p-5 space-y-4 shadow-xs">
              <div className="flex items-center gap-2 pb-2 border-b border-border">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-muted text-[11px] font-bold text-text">
                  2
                </span>
                <h2 className="text-sm font-semibold text-text">Quotation Template (Optional)</h2>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">
                  Load Offer from Template
                </Label>
                <select
                  value={selectedTemplateId}
                  onChange={(e) => handleTemplateSelect(e.target.value)}
                  className="w-full h-9 rounded-md border border-border bg-surface px-3 text-xs text-text focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  <option value="">Start from blank / Scratch</option>
                  {activeTemplates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name} ({t.lines?.length ?? 0} lines • {t.validity_days} days validity)
                    </option>
                  ))}
                </select>
                <p className="text-[10px] text-text-muted">
                  Templates pre-populate associated plan, products, variants, and price overrides.
                </p>
              </div>
            </div>

            {/* Step 3: Plan, Dates & Payment Terms */}
            <div className="rounded-xl border border-border bg-surface p-5 space-y-4 shadow-xs">
              <div className="flex items-center gap-2 pb-2 border-b border-border">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-muted text-[11px] font-bold text-text">
                  3
                </span>
                <h2 className="text-sm font-semibold text-text">Plan & Contract Terms</h2>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Plan <span className="text-[var(--danger)]">*</span>
                  </Label>
                  <select
                    value={planId}
                    onChange={(e) => setPlanId(e.target.value)}
                    className="w-full h-9 rounded-md border border-border bg-surface px-3 text-xs text-text focus:outline-none focus:ring-1 focus:ring-primary"
                  >
                    {lookups?.active_plans.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.billing_period} • Min {p.min_quantity} qty)
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Payment Term <span className="text-[var(--danger)]">*</span>
                  </Label>
                  <select
                    value={paymentTermId}
                    onChange={(e) => setPaymentTermId(e.target.value)}
                    className="w-full h-9 rounded-md border border-border bg-surface px-3 text-xs text-text focus:outline-none focus:ring-1 focus:ring-primary"
                  >
                    {paymentTerms?.map((pt) => (
                      <option key={pt.id} value={pt.id}>
                        {pt.name} ({pt.days_due === 0 ? "Immediate" : `Net ${pt.days_due}`})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {selectedPlan && (
                <div className="p-3 rounded-lg bg-surface-raised border border-border/70 space-y-1.5 text-xs">
                  <div className="flex justify-between font-medium text-text">
                    <span>{selectedPlan.name} Capabilities:</span>
                    <span className="font-mono text-primary font-bold">₹{selectedPlan.price} / {selectedPlan.billing_period}</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    <Badge variant="outline" className="text-[10px] bg-surface border-border">
                      Min Quantity: {selectedPlan.min_quantity}
                    </Badge>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-1">
                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Start Date <span className="text-[var(--danger)]">*</span>
                  </Label>
                  <Input
                    type="date"
                    value={startDate}
                    onChange={(e) => handleStartDateChange(e.target.value)}
                    className="text-xs h-9 font-mono"
                    required
                  />
                  <p className="text-[10px] text-text-muted">
                    Activation triggers automatically when start date is reached.
                  </p>
                </div>

                <div className="space-y-1.5">
                  <Label className="text-xs font-medium text-text">
                    Expiry Date <span className="text-[var(--danger)]">*</span>
                  </Label>
                  <Input
                    type="date"
                    value={expiryDate}
                    onChange={(e) => setExpiryDate(e.target.value)}
                    className="text-xs h-9 font-mono"
                    required
                  />
                  <p className="text-[10px] text-text-muted">
                    Pre-filled to Start + 1 year (editable).
                  </p>
                </div>
              </div>

              <div className="space-y-1.5 pt-1">
                <Label className="text-xs font-medium text-text">Contract Notes</Label>
                <Textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Special SLA agreements, delivery notes, or scope description..."
                  rows={2}
                  className="text-xs"
                />
              </div>
            </div>

            {/* Step 4: Line Items */}
            <div className="space-y-2">
              <LinesEditor
                lines={lines}
                onChange={setLines}
                activeProducts={activeProducts}
                minQuantity={selectedPlan?.min_quantity || 1}
              />
            </div>

            {/* Submit Action Bar */}
            <div className="flex items-center justify-end gap-3 pt-4 border-t border-border">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => router.push("/subscriptions")}
                className="text-xs h-9"
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={isSubmitting}
                className="text-xs h-9 bg-primary text-primary-foreground hover:bg-primary-hover shadow-xs gap-1.5"
              >
                {isSubmitting ? (
                  "Creating..."
                ) : (
                  <>
                    <CheckCircle2 className="h-4 w-4" /> Create Draft Subscription
                  </>
                )}
              </Button>
            </div>
          </form>
        </div>

        {/* Right Column: Live Sticky Pricing Panel */}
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
