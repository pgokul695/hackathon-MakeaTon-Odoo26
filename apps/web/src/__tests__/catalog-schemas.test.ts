import { describe, it, expect } from "vitest";
import {
  ProductFormSchema,
  TaxFormSchema,
  DiscountFormSchema,
  PlanFormSchema,
  QuotationTemplateFormSchema,
} from "@/lib/schemas";

describe("Catalog Zod Validation Schemas", () => {
  it("validates ProductFormSchema rules correctly", () => {
    // Valid product
    const valid = ProductFormSchema.safeParse({
      name: "CRM Pro",
      sku: "CRM-01",
      type: "software",
      sales_price: "1000.00",
      cost_price: "500.00",
      notes: "Internal notes",
      tax_ids: [],
    });
    expect(valid.success).toBe(true);

    // Empty name rejected
    const badName = ProductFormSchema.safeParse({
      name: "",
      type: "software",
      sales_price: "1000.00",
      cost_price: "500.00",
    });
    expect(badName.success).toBe(false);

    // Negative sales price rejected
    const badPrice = ProductFormSchema.safeParse({
      name: "CRM",
      type: "software",
      sales_price: "-10.00",
      cost_price: "5.00",
    });
    expect(badPrice.success).toBe(false);
  });

  it("validates TaxFormSchema scoping and rate bounds", () => {
    // Valid scope=all tax
    const validAll = TaxFormSchema.safeParse({
      name: "GST 18%",
      rate_percent: "18.00",
      price_included: false,
      scope: "all",
    });
    expect(validAll.success).toBe(true);

    // Rate > 100% rejected
    const badRate = TaxFormSchema.safeParse({
      name: "Super Tax",
      rate_percent: "150.00",
      price_included: false,
      scope: "all",
    });
    expect(badRate.success).toBe(false);

    // Scope=product_types without selecting any type rejected
    const badScopeTypes = TaxFormSchema.safeParse({
      name: "Type Tax",
      rate_percent: "5.00",
      price_included: false,
      scope: "product_types",
      product_types: [],
    });
    expect(badScopeTypes.success).toBe(false);
  });

  it("validates DiscountFormSchema dates and scope bounds", () => {
    // Valid percentage discount
    const valid = DiscountFormSchema.safeParse({
      name: "Flash Sale",
      type: "percentage",
      value: "15.00",
      start_date: "2026-10-01",
      end_date: "2026-10-31",
      applies_to: "subscription",
    });
    expect(valid.success).toBe(true);

    // End date < start date rejected
    const badDates = DiscountFormSchema.safeParse({
      name: "Flash Sale",
      type: "percentage",
      value: "15.00",
      start_date: "2026-10-31",
      end_date: "2026-10-01",
      applies_to: "subscription",
    });
    expect(badDates.success).toBe(false);

    // Scope=products without products rejected
    const badProdScope = DiscountFormSchema.safeParse({
      name: "Prod Deal",
      type: "fixed",
      value: "100.00",
      start_date: "2026-10-01",
      end_date: "2026-10-31",
      applies_to: "products",
      product_ids: [],
    });
    expect(badProdScope.success).toBe(false);
  });

  it("validates PlanFormSchema and min_quantity", () => {
    const valid = PlanFormSchema.safeParse({
      name: "Enterprise Annual",
      price: "12000.00",
      billing_period: "yearly",
      min_quantity: 5,
    });
    expect(valid.success).toBe(true);

    // Min quantity < 1 rejected
    const badQty = PlanFormSchema.safeParse({
      name: "Enterprise Annual",
      price: "12000.00",
      billing_period: "yearly",
      min_quantity: 0,
    });
    expect(badQty.success).toBe(false);
  });

  it("validates QuotationTemplateFormSchema requires at least one line", () => {
    // Empty lines rejected
    const emptyLines = QuotationTemplateFormSchema.safeParse({
      name: "Empty Template",
      validity_days: 30,
      plan_id: "00000000-0000-0000-0000-000000000001",
      lines: [],
    });
    expect(emptyLines.success).toBe(false);

    // Valid template with line
    const valid = QuotationTemplateFormSchema.safeParse({
      name: "Standard Quote",
      validity_days: 30,
      plan_id: "00000000-0000-0000-0000-000000000001",
      lines: [
        {
          product_id: "00000000-0000-0000-0000-000000000002",
          quantity: 2,
        },
      ],
    });
    expect(valid.success).toBe(true);
  });
});
