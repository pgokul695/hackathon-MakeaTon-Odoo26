"use client";

import * as React from "react";
import { ProductItem } from "@/lib/catalog-api";
import { MoneyInput } from "@/components/catalog/money-input";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Plus, Trash2, ArrowUp, ArrowDown } from "lucide-react";

export interface EditorLineState {
  id?: string;
  product_id: string;
  quantity: number;
  unit_price_override?: string | null;
  selected_variant_ids: string[];
  sort_order: number;
}

interface LinesEditorProps {
  lines: EditorLineState[];
  onChange: (lines: EditorLineState[]) => void;
  activeProducts: ProductItem[];
  minQuantity?: number;
  readOnly?: boolean;
}

export function LinesEditor({
  lines,
  onChange,
  activeProducts,
  minQuantity = 1,
  readOnly = false,
}: LinesEditorProps) {
  const handleAddLine = () => {
    if (activeProducts.length === 0) return;
    const defaultProduct = activeProducts[0];
    const newLine: EditorLineState = {
      product_id: defaultProduct.id,
      quantity: minQuantity,
      unit_price_override: "",
      selected_variant_ids: [],
      sort_order: lines.length,
    };
    onChange([...lines, newLine]);
  };

  const handleRemoveLine = (index: number) => {
    const updated = lines.filter((_, i) => i !== index);
    onChange(updated.map((l, i) => ({ ...l, sort_order: i })));
  };

  const handleMoveLine = (index: number, direction: "up" | "down") => {
    const newIdx = direction === "up" ? index - 1 : index + 1;
    if (newIdx < 0 || newIdx >= lines.length) return;
    const copy = [...lines];
    const temp = copy[index];
    copy[index] = copy[newIdx];
    copy[newIdx] = temp;
    onChange(copy.map((l, i) => ({ ...l, sort_order: i })));
  };

  const handleLineProductChange = (index: number, productId: string) => {
    const updated = [...lines];
    updated[index] = {
      ...updated[index],
      product_id: productId,
      selected_variant_ids: [], // Reset variants when product changes
    };
    onChange(updated);
  };

  const handleLineFieldChange = (
    index: number,
    field: "quantity" | "unit_price_override",
    value: number | string
  ) => {
    const updated = [...lines];
    updated[index] = {
      ...updated[index],
      [field]: value,
    };
    onChange(updated);
  };

  const handleToggleVariant = (
    lineIndex: number,
    attributeName: string,
    variantId: string,
    allVariantsForAttribute: Array<{ id: string }>
  ) => {
    const line = lines[lineIndex];
    const isSelected = line.selected_variant_ids.includes(variantId);
    let newSelected: string[];

    if (isSelected) {
      newSelected = line.selected_variant_ids.filter((id) => id !== variantId);
    } else {
      // Remove other variants with same attribute (one value per attribute rule)
      const otherAttrIds = allVariantsForAttribute.map((v) => v.id);
      newSelected = line.selected_variant_ids.filter((id) => !otherAttrIds.includes(id));
      newSelected.push(variantId);
    }

    const updated = [...lines];
    updated[lineIndex] = {
      ...line,
      selected_variant_ids: newSelected,
    };
    onChange(updated);
  };

  return (
    <div className="rounded-xl border border-border bg-surface p-5 space-y-4 shadow-xs">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-text">Line Items</h2>
          <p className="text-xs text-text-muted">
            Configure products, quantities, price overrides, and variants.
          </p>
        </div>
        {!readOnly && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleAddLine}
            disabled={activeProducts.length === 0}
            className="gap-1.5 text-xs h-8 cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" /> Add Product Line
          </Button>
        )}
      </div>

      {lines.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-8 text-center text-xs text-text-muted">
          No line items added yet. Click &quot;Add Product Line&quot; to configure items.
        </div>
      ) : (
        <div className="space-y-3">
          {lines.map((ln, idx) => {
            const product = activeProducts.find((p) => p.id === ln.product_id);
            const hasQtyError = ln.quantity < minQuantity;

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
                className="rounded-lg border border-border bg-surface-raised p-4 space-y-3 shadow-xs transition-colors"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="flex h-5 w-5 items-center justify-center rounded bg-muted text-[11px] font-mono font-semibold text-text">
                      {idx + 1}
                    </span>
                    <span className="text-xs font-semibold text-text">
                      {product?.name || "Select Product"}
                    </span>
                  </div>

                  {!readOnly && (
                    <div className="flex items-center gap-1">
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        disabled={idx === 0}
                        onClick={() => handleMoveLine(idx, "up")}
                        className="h-7 w-7 text-text-muted hover:text-text cursor-pointer"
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
                        className="h-7 w-7 text-text-muted hover:text-text cursor-pointer"
                        aria-label="Move line down"
                      >
                        <ArrowDown className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => handleRemoveLine(idx)}
                        className="h-7 w-7 text-text-muted hover:text-[var(--danger)] cursor-pointer"
                        aria-label="Delete line"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  )}
                </div>

                {/* Product Picker & Pricing Controls */}
                <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
                  <div className="sm:col-span-6 space-y-1">
                    <Label className="text-[11px] font-medium text-text-muted">Product</Label>
                    <select
                      value={ln.product_id}
                      onChange={(e) => handleLineProductChange(idx, e.target.value)}
                      disabled={readOnly}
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
                      Quantity {minQuantity > 1 && `(Min ${minQuantity})`}
                    </Label>
                    <Input
                      type="number"
                      min="1"
                      value={ln.quantity}
                      onChange={(e) =>
                        handleLineFieldChange(
                          idx,
                          "quantity",
                          parseInt(e.target.value, 10) || 1
                        )
                      }
                      disabled={readOnly}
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
                      value={ln.unit_price_override || ""}
                      onChange={(val) => handleLineFieldChange(idx, "unit_price_override", val)}
                      placeholder="Default"
                      disabled={readOnly}
                      className="h-8 text-xs"
                    />
                  </div>
                </div>

                {/* Variants Picker */}
                {product && Object.keys(variantsByAttribute).length > 0 && (
                  <div className="space-y-2 pt-2 border-t border-border/50">
                    <Label className="text-[11px] font-medium text-text-muted">
                      Product Variants (one per attribute):
                    </Label>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {Object.entries(variantsByAttribute).map(([attr, vList]) => (
                        <div
                          key={attr}
                          className="rounded border border-border/60 bg-muted/20 p-2 space-y-1.5"
                        >
                          <span className="text-[11px] font-semibold text-text">
                            {attr}:
                          </span>
                          <div className="flex flex-wrap gap-1.5">
                            {vList.map((v) => {
                              const isSelected = ln.selected_variant_ids.includes(v.id);
                              return (
                                <button
                                  type="button"
                                  key={v.id}
                                  disabled={readOnly}
                                  onClick={() =>
                                    handleToggleVariant(idx, attr, v.id, vList)
                                  }
                                  className={`px-2 py-1 rounded text-[11px] border transition-colors cursor-pointer ${
                                    isSelected
                                      ? "bg-primary text-primary-foreground border-primary font-medium shadow-xs"
                                      : "bg-surface text-text-muted border-border hover:bg-muted/50"
                                  }`}
                                >
                                  {v.value}
                                  {parseFloat(v.extra_price) > 0 && (
                                    <span className="ml-1 opacity-80 font-mono">
                                      (+₹{v.extra_price})
                                    </span>
                                  )}
                                </button>
                              );
                            })}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
