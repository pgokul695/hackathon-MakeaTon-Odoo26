"use client";

import * as React from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useAuth } from "@/providers/auth-provider";
import {
  fetchPaymentTerms,
  createPaymentTerm,
  updatePaymentTerm,
  archivePaymentTerm,
  restorePaymentTerm,
  PaymentTermItem,
} from "@/lib/payment-terms-api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import {
  ChevronLeft,
  CalendarClock,
  Plus,
  Edit2,
  Archive,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";

export default function PaymentTermsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("payment_term:write");

  // Query payment terms
  const {
    data: paymentTerms,
    isLoading,
    error,
  } = useQuery({
    queryKey: ["payment-terms"],
    queryFn: () => fetchPaymentTerms(false),
  });

  // Dialog State
  const [dialogOpen, setDialogOpen] = React.useState(false);
  const [editingTerm, setEditingTerm] = React.useState<PaymentTermItem | null>(null);
  const [formName, setFormName] = React.useState("");
  const [formDaysDue, setFormDaysDue] = React.useState("0");
  const [formError, setFormError] = React.useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = React.useState(false);

  const openCreateDialog = () => {
    setEditingTerm(null);
    setFormName("");
    setFormDaysDue("0");
    setFormError(null);
    setDialogOpen(true);
  };

  const openEditDialog = (term: PaymentTermItem) => {
    setEditingTerm(term);
    setFormName(term.name);
    setFormDaysDue(String(term.days_due));
    setFormError(null);
    setDialogOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formName.trim()) {
      setFormError("Term name is required.");
      return;
    }
    const days = parseInt(formDaysDue, 10);
    if (isNaN(days) || days < 0) {
      setFormError("Days due must be 0 or greater.");
      return;
    }

    setIsSubmitting(true);
    setFormError(null);

    try {
      if (editingTerm) {
        await updatePaymentTerm(editingTerm.id, {
          name: formName.trim(),
          days_due: days,
        });
        toast.success("Payment term updated.");
      } else {
        await createPaymentTerm({
          name: formName.trim(),
          days_due: days,
        });
        toast.success("Payment term created.");
      }
      setDialogOpen(false);
      queryClient.invalidateQueries({ queryKey: ["payment-terms"] });
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError(err instanceof Error ? err.message : "Failed to save payment term.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  // Archive / Restore
  const archiveMutation = useMutation({
    mutationFn: (id: string) => archivePaymentTerm(id),
    onSuccess: () => {
      toast.success("Payment term archived.");
      queryClient.invalidateQueries({ queryKey: ["payment-terms"] });
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Failed to archive.");
    },
  });

  const restoreMutation = useMutation({
    mutationFn: (id: string) => restorePaymentTerm(id),
    onSuccess: () => {
      toast.success("Payment term restored.");
      queryClient.invalidateQueries({ queryKey: ["payment-terms"] });
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Failed to restore.");
    },
  });

  return (
    <div className="space-y-6">
      {/* Back button */}
      <Button
        variant="ghost"
        size="sm"
        onClick={() => router.push("/settings")}
        className="gap-1.5 text-xs text-text-muted hover:text-text h-8 px-2"
      >
        <ChevronLeft className="h-4 w-4" /> Back to Settings
      </Button>

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text flex items-center gap-2">
            <CalendarClock className="h-5 w-5 text-primary" /> Payment Terms
          </h1>
          <p className="text-xs text-text-muted">
            Configure payment due terms for customer subscriptions and invoices (Phase 4).
          </p>
        </div>
        {canWrite && (
          <Button
            onClick={openCreateDialog}
            className="gap-1.5 text-xs h-9 bg-primary text-primary-foreground hover:bg-primary-hover shadow-xs"
          >
            <Plus className="h-4 w-4" /> Add Payment Term
          </Button>
        )}
      </div>

      {/* Table */}
      <div className="rounded-xl border border-border bg-surface overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 font-medium text-text-muted">
                <th className="py-3 px-4">Term Name</th>
                <th className="py-3 px-4">Days Due</th>
                <th className="py-3 px-4">Invoice Due Date Calculation</th>
                <th className="py-3 px-4">Status</th>
                {canWrite && <th className="py-3 px-4 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-border/60">
              {isLoading ? (
                Array.from({ length: 4 }).map((_, i) => (
                  <tr key={`term-skel-${i}`} className="animate-pulse">
                    <td className="py-3.5 px-4"><div className="h-4 w-28 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4"><div className="h-4 w-16 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4"><div className="h-4 w-36 bg-muted rounded" /></td>
                    <td className="py-3.5 px-4"><div className="h-4 w-14 bg-muted rounded" /></td>
                    {canWrite && <td className="py-3.5 px-4 text-right"><div className="h-4 w-12 bg-muted rounded ml-auto" /></td>}
                  </tr>
                ))
              ) : error ? (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-xs text-[var(--danger)]">
                    {error instanceof Error ? error.message : "Failed to load payment terms."}
                  </td>
                </tr>
              ) : (paymentTerms?.length ?? 0) === 0 ? (
                <tr>
                  <td colSpan={5} className="py-12 text-center text-xs text-text-muted">
                    No payment terms defined yet.
                  </td>
                </tr>
              ) : (
                paymentTerms?.map((pt) => (
                  <tr key={pt.id} className="hover:bg-surface-raised transition-colors">
                    <td className="py-3.5 px-4 font-semibold text-text">
                      {pt.name}
                    </td>
                    <td className="py-3.5 px-4 font-mono font-medium text-text">
                      {pt.days_due} {pt.days_due === 1 ? "day" : "days"}
                    </td>
                    <td className="py-3.5 px-4 text-text-muted">
                      {pt.days_due === 0 ? (
                        <span className="italic">Due immediately upon invoice issue</span>
                      ) : (
                        <span>Invoice Date + {pt.days_due} days</span>
                      )}
                    </td>
                    <td className="py-3.5 px-4">
                      {pt.is_active ? (
                        <Badge
                          variant="outline"
                          className="text-[10px] font-medium border-border text-text bg-surface"
                        >
                          Active
                        </Badge>
                      ) : (
                        <Badge
                          variant="outline"
                          className="text-[10px] font-medium border-[var(--danger-border)] text-[var(--danger)] bg-[var(--danger-subtle)]"
                        >
                          Archived
                        </Badge>
                      )}
                    </td>
                    {canWrite && (
                      <td className="py-3.5 px-4 text-right">
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => openEditDialog(pt)}
                            className="h-7 w-7 text-text-muted hover:text-text"
                            aria-label="Edit Term"
                          >
                            <Edit2 className="h-3.5 w-3.5" />
                          </Button>
                          {pt.is_active ? (
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => archiveMutation.mutate(pt.id)}
                              className="h-7 w-7 text-text-muted hover:text-[var(--danger)]"
                              aria-label="Archive Term"
                            >
                              <Archive className="h-3.5 w-3.5" />
                            </Button>
                          ) : (
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => restoreMutation.mutate(pt.id)}
                              className="h-7 w-7 text-text-muted hover:text-[var(--success)]"
                              aria-label="Restore Term"
                            >
                              <RefreshCw className="h-3.5 w-3.5" />
                            </Button>
                          )}
                        </div>
                      </td>
                    )}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Dialog Create/Edit */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-base font-bold text-text">
              {editingTerm ? "Edit Payment Term" : "Add Payment Term"}
            </DialogTitle>
            <DialogDescription className="text-xs text-text-muted">
              Define the payment schedule and invoice due calculation days.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleSave} className="space-y-4 py-2 text-xs">
            {formError && (
              <div className="rounded-lg border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-3 text-xs text-[var(--danger)]">
                {formError}
              </div>
            )}

            <div className="space-y-1.5">
              <Label className="text-xs font-medium text-text">
                Term Name <span className="text-[var(--danger)]">*</span>
              </Label>
              <Input
                value={formName}
                onChange={(e) => setFormName(e.target.value)}
                placeholder="e.g. Net 30, Immediate"
                className="text-xs h-8"
                required
              />
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs font-medium text-text">
                Days Due (0 = due immediately) <span className="text-[var(--danger)]">*</span>
              </Label>
              <Input
                type="number"
                min="0"
                value={formDaysDue}
                onChange={(e) => setFormDaysDue(e.target.value)}
                className="text-xs h-8 font-mono"
                required
              />
              <p className="text-[10px] text-text-muted">
                Invoice Due Date = Invoice Date + Days Due.
              </p>
            </div>

            <DialogFooter className="pt-4 border-t border-border">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setDialogOpen(false)}
                className="text-xs h-8"
              >
                Cancel
              </Button>
              <Button
                type="submit"
                size="sm"
                disabled={isSubmitting}
                className="text-xs h-8 bg-primary text-primary-foreground hover:bg-primary-hover shadow-xs"
              >
                {isSubmitting ? "Saving..." : editingTerm ? "Save Changes" : "Create Term"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
