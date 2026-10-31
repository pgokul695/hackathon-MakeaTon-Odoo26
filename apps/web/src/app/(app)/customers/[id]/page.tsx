"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/providers/auth-provider";
import {
  fetchCustomer,
  updateCustomer,
  archiveCustomer,
  restoreCustomer,
  sendCustomerPortalInvitation,
  fetchCustomerSubscriptions,
  CustomerItem,
} from "@/lib/customers-api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetDescription,
  SheetFooter,
} from "@/components/ui/sheet";
import {
  ChevronLeft,
  Building,
  Mail,
  Phone,
  Send,
  CheckCircle2,
  Clock,
  Archive,
  RefreshCw,
  Plus,
  Repeat,
  ExternalLink,
  ShieldCheck,
  FileText,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";
import { StatusBadge } from "@/components/app/status-badge";
import { Money } from "@/components/app/money";

export default function CustomerDetailPage() {
  const params = useParams<{ id: string }>();
  const customerId = params?.id as string;
  const router = useRouter();
  const queryClient = useQueryClient();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("customer:write");
  const canWriteSub = hasPermission("subscription:write");

  // Query Customer Details
  const {
    data: customer,
    isLoading,
    error,
  } = useQuery({
    queryKey: ["customer", customerId],
    queryFn: () => fetchCustomer(customerId),
    enabled: Boolean(customerId),
  });

  // Query Customer Subscriptions
  const {
    data: subscriptionsData,
    isLoading: subsLoading,
  } = useQuery({
    queryKey: ["customer", customerId, "subscriptions"],
    queryFn: () => fetchCustomerSubscriptions(customerId, { limit: 50 }),
    enabled: Boolean(customerId),
  });

  const subscriptions = subscriptionsData?.items ?? [];

  // Sheet Edit State
  const [sheetOpen, setSheetOpen] = React.useState(false);
  const [formName, setFormName] = React.useState("");
  const [formEmail, setFormEmail] = React.useState("");
  const [formCompany, setFormCompany] = React.useState("");
  const [formPhone, setFormPhone] = React.useState("");
  const [formTaxId, setFormTaxId] = React.useState("");
  const [formNotes, setFormNotes] = React.useState("");
  const [formLine1, setFormLine1] = React.useState("");
  const [formCity, setFormCity] = React.useState("");
  const [formState, setFormState] = React.useState("");
  const [formPostalCode, setFormPostalCode] = React.useState("");
  const [formCountry, setFormCountry] = React.useState("");
  const [formError, setFormError] = React.useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = React.useState(false);

  const openEditSheet = () => {
    if (!customer) return;
    setFormName(customer.name);
    setFormEmail(customer.email);
    setFormCompany(customer.company_name || "");
    setFormPhone(customer.phone || "");
    setFormTaxId(customer.tax_id || "");
    setFormNotes(customer.notes || "");
    const addr = customer.billing_address || {};
    setFormLine1(addr.line1 || "");
    setFormCity(addr.city || "");
    setFormState(addr.state || "");
    setFormPostalCode(addr.postal_code || "");
    setFormCountry(addr.country || "");
    setFormError(null);
    setSheetOpen(true);
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formName.trim()) {
      setFormError("Name is required.");
      return;
    }
    if (!formEmail.trim()) {
      setFormError("Email is required.");
      return;
    }

    setIsSubmitting(true);
    setFormError(null);

    const billingAddress = {
      line1: formLine1.trim() || undefined,
      city: formCity.trim() || undefined,
      state: formState.trim() || undefined,
      postal_code: formPostalCode.trim() || undefined,
      country: formCountry.trim() || undefined,
    };

    try {
      await updateCustomer(customerId, {
        name: formName.trim(),
        email: formEmail.trim(),
        company_name: formCompany.trim() || null,
        phone: formPhone.trim() || null,
        tax_id: formTaxId.trim() || null,
        notes: formNotes.trim() || null,
        billing_address: billingAddress,
      });
      toast.success("Customer profile updated.");
      setSheetOpen(false);
      queryClient.invalidateQueries({ queryKey: ["customer", customerId] });
      queryClient.invalidateQueries({ queryKey: ["customers"] });
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError(err instanceof Error ? err.message : "Failed to update customer.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  // Portal Invite Mutation
  const inviteMutation = useMutation({
    mutationFn: () => sendCustomerPortalInvitation(customerId),
    onSuccess: () => {
      toast.success("Portal invitation sent to " + customer?.email);
      queryClient.invalidateQueries({ queryKey: ["customer", customerId] });
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Failed to send invitation.");
    },
  });

  // Archive / Restore Mutations
  const archiveMutation = useMutation({
    mutationFn: () => archiveCustomer(customerId),
    onSuccess: () => {
      toast.success("Customer archived.");
      queryClient.invalidateQueries({ queryKey: ["customer", customerId] });
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Failed to archive.");
    },
  });

  const restoreMutation = useMutation({
    mutationFn: () => restoreCustomer(customerId),
    onSuccess: () => {
      toast.success("Customer restored.");
      queryClient.invalidateQueries({ queryKey: ["customer", customerId] });
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Failed to restore.");
    },
  });

  if (isLoading) {
    return (
      <div className="p-8 text-center text-xs text-text-muted animate-pulse">
        Loading customer details...
      </div>
    );
  }

  if (error || !customer) {
    return (
      <div className="space-y-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/customers")}
          className="gap-1.5 text-xs text-text-muted"
        >
          <ChevronLeft className="h-4 w-4" /> Back to Customers
        </Button>
        <div className="rounded-xl border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-6 text-center text-xs text-[var(--danger)]">
          {error instanceof Error ? error.message : "Customer not found."}
        </div>
      </div>
    );
  }

  const addr = customer.billing_address || {};

  return (
    <div className="space-y-6">
      {/* Back button */}
      <Button
        variant="ghost"
        size="sm"
        onClick={() => router.push("/customers")}
        className="gap-1.5 text-xs text-text-muted hover:text-text h-8 px-2"
      >
        <ChevronLeft className="h-4 w-4" /> Back to Customers
      </Button>

      {/* Header Profile Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-5 rounded-xl border border-border bg-surface shadow-xs">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-bold tracking-tight text-text">
              {customer.name}
            </h1>
            {customer.is_active ? (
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

            {customer.has_portal_login ? (
              <Badge
                variant="outline"
                className="text-[10px] font-medium border-[var(--success-border)] text-[var(--success)] bg-[var(--success-subtle)] gap-1"
              >
                <CheckCircle2 className="h-3 w-3" /> Portal Linked
              </Badge>
            ) : (
              <Badge
                variant="outline"
                className="text-[10px] font-medium text-text-muted border-border bg-muted/40"
              >
                Portal Unlinked
              </Badge>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs text-text-muted">
            {customer.company_name && (
              <span className="flex items-center gap-1.5 text-text">
                <Building className="h-3.5 w-3.5 text-text-muted" />
                {customer.company_name}
              </span>
            )}
            <span className="flex items-center gap-1.5 font-mono">
              <Mail className="h-3.5 w-3.5 text-text-muted" />
              {customer.email}
            </span>
            {customer.phone && (
              <span className="flex items-center gap-1.5 font-mono">
                <Phone className="h-3.5 w-3.5 text-text-muted" />
                {customer.phone}
              </span>
            )}
          </div>
        </div>

        {/* Action Controls */}
        <div className="flex flex-wrap items-center gap-2">
          {canWrite && (
            <>
              {!customer.has_portal_login && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => inviteMutation.mutate()}
                  disabled={inviteMutation.isPending}
                  className="gap-1.5 text-xs h-8"
                >
                  <Send className="h-3.5 w-3.5 text-primary" />
                  {inviteMutation.isPending ? "Sending..." : "Invite to Portal"}
                </Button>
              )}

              <Button
                variant="outline"
                size="sm"
                onClick={openEditSheet}
                className="text-xs h-8"
              >
                Edit Customer
              </Button>

              {customer.is_active ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => archiveMutation.mutate()}
                  disabled={archiveMutation.isPending}
                  className="text-xs h-8 text-[var(--danger)] hover:bg-[var(--danger-subtle)]"
                >
                  <Archive className="h-3.5 w-3.5 mr-1" /> Archive
                </Button>
              ) : (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => restoreMutation.mutate()}
                  disabled={restoreMutation.isPending}
                  className="text-xs h-8 text-[var(--success)] hover:bg-[var(--success-subtle)]"
                >
                  <RefreshCw className="h-3.5 w-3.5 mr-1" /> Restore
                </Button>
              )}
            </>
          )}

          {canWriteSub && (
            <Button
              size="sm"
              onClick={() => router.push(`/subscriptions/new?customer_id=${customer.id}`)}
              className="gap-1.5 text-xs h-8 bg-primary text-primary-foreground hover:bg-primary-hover shadow-xs"
            >
              <Plus className="h-3.5 w-3.5" /> New Subscription
            </Button>
          )}
        </div>
      </div>

      {/* Tabs Layout */}
      <Tabs defaultValue="subscriptions" className="space-y-4">
        <TabsList className="bg-surface border border-border p-1">
          <TabsTrigger value="subscriptions" className="text-xs gap-1.5">
            <Repeat className="h-3.5 w-3.5" /> Subscriptions ({subscriptions.length})
          </TabsTrigger>
          <TabsTrigger value="details" className="text-xs gap-1.5">
            <FileText className="h-3.5 w-3.5" /> Profile & Address
          </TabsTrigger>
        </TabsList>

        {/* Subscriptions Tab */}
        <TabsContent value="subscriptions" className="space-y-4">
          <div className="rounded-xl border border-border bg-surface overflow-hidden shadow-xs">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-muted/40 font-medium text-text-muted">
                    <th className="py-3 px-4">Subscription #</th>
                    <th className="py-3 px-4">Plan</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4">Start Date</th>
                    <th className="py-3 px-4">Expiry Date</th>
                    <th className="py-3 px-4">Next Billing</th>
                    <th className="py-3 px-4 text-right">Total / Period</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60">
                  {subsLoading ? (
                    Array.from({ length: 3 }).map((_, i) => (
                      <tr key={`sub-skel-${i}`} className="animate-pulse">
                        <td className="py-3.5 px-4"><div className="h-4 w-24 bg-muted rounded" /></td>
                        <td className="py-3.5 px-4"><div className="h-4 w-28 bg-muted rounded" /></td>
                        <td className="py-3.5 px-4"><div className="h-4 w-16 bg-muted rounded" /></td>
                        <td className="py-3.5 px-4"><div className="h-4 w-20 bg-muted rounded" /></td>
                        <td className="py-3.5 px-4"><div className="h-4 w-20 bg-muted rounded" /></td>
                        <td className="py-3.5 px-4"><div className="h-4 w-20 bg-muted rounded" /></td>
                        <td className="py-3.5 px-4 text-right"><div className="h-4 w-16 bg-muted rounded ml-auto" /></td>
                      </tr>
                    ))
                  ) : subscriptions.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-12 text-center text-xs text-text-muted">
                        No subscriptions found for this customer.
                      </td>
                    </tr>
                  ) : (
                    subscriptions.map((s) => (
                      <tr
                        key={s.id}
                        onClick={() => router.push(`/subscriptions/${s.id}`)}
                        className="hover:bg-surface-raised cursor-pointer transition-colors"
                      >
                        <td className="py-3 px-4 font-mono font-semibold text-text flex items-center gap-1.5">
                          {s.number}
                          <ExternalLink className="h-3 w-3 text-text-muted" />
                        </td>
                        <td className="py-3 px-4 text-text">
                          <span className="font-medium">{s.plan_name}</span>{" "}
                          <span className="text-text-muted capitalize text-[11px]">
                            ({s.billing_period})
                          </span>
                        </td>
                        <td className="py-3 px-4">
                          <StatusBadge status={s.status} />
                          {s.is_paused && (
                            <Badge
                              variant="outline"
                              className="ml-1 text-[10px] border-[var(--warning-border)] text-[var(--warning)] bg-[var(--warning-subtle)]"
                            >
                              Paused
                            </Badge>
                          )}
                        </td>
                        <td className="py-3 px-4 font-mono text-[11px] text-text-muted">
                          {s.start_date}
                        </td>
                        <td className="py-3 px-4 font-mono text-[11px] text-text-muted">
                          {s.expiry_date}
                        </td>
                        <td className="py-3 px-4 font-mono text-[11px] text-text-muted">
                          {s.next_billing_date || "—"}
                        </td>
                        <td className="py-3 px-4 text-right font-medium text-text">
                          <Money amount={s.grand_total} />
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </TabsContent>

        {/* Details Tab */}
        <TabsContent value="details" className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Contact & Legal Card */}
            <Card className="bg-surface border-border">
              <CardHeader className="pb-3">
                <CardTitle className="text-xs font-semibold text-text uppercase tracking-wider">
                  Contact & Identification
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-text-muted">Contact Name</span>
                  <span className="font-medium text-text">{customer.name}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-text-muted">Company</span>
                  <span className="font-medium text-text">{customer.company_name || "—"}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-text-muted">Email</span>
                  <span className="font-mono text-text">{customer.email}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-text-muted">Phone</span>
                  <span className="font-mono text-text">{customer.phone || "—"}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-text-muted">Tax ID (GSTIN/VAT)</span>
                  <span className="font-mono text-text">{customer.tax_id || "—"}</span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-text-muted">Portal User ID</span>
                  <span className="font-mono text-text">{customer.user_id || "Unlinked"}</span>
                </div>
              </CardContent>
            </Card>

            {/* Billing Address Card */}
            <Card className="bg-surface border-border">
              <CardHeader className="pb-3">
                <CardTitle className="text-xs font-semibold text-text uppercase tracking-wider">
                  Billing Address
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-text-muted">Street Line 1</span>
                  <span className="font-medium text-text">{addr.line1 || "—"}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-text-muted">City</span>
                  <span className="font-medium text-text">{addr.city || "—"}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-text-muted">State / Province</span>
                  <span className="font-medium text-text">{addr.state || "—"}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-text-muted">Postal Code</span>
                  <span className="font-mono text-text">{addr.postal_code || "—"}</span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-text-muted">Country</span>
                  <span className="font-medium text-text">{addr.country || "—"}</span>
                </div>
              </CardContent>
            </Card>
          </div>

          {customer.notes && (
            <Card className="bg-surface border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs font-semibold text-text uppercase tracking-wider">
                  Internal Notes
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-text-muted whitespace-pre-wrap">{customer.notes}</p>
              </CardContent>
            </Card>
          )}
        </TabsContent>
      </Tabs>

      {/* Edit Customer Sheet */}
      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent className="sm:max-w-lg overflow-y-auto">
          <SheetHeader>
            <SheetTitle className="text-base font-bold text-text">
              Edit Customer Profile
            </SheetTitle>
            <SheetDescription className="text-xs text-text-muted">
              Update contact information and billing address.
            </SheetDescription>
          </SheetHeader>

          <form onSubmit={handleUpdate} className="space-y-4 py-4 text-xs">
            {formError && (
              <div className="rounded-lg border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-3 text-xs text-[var(--danger)]">
                {formError}
              </div>
            )}

            <div className="space-y-1.5">
              <Label className="text-xs font-medium text-text">
                Contact Person Name <span className="text-[var(--danger)]">*</span>
              </Label>
              <Input
                value={formName}
                onChange={(e) => setFormName(e.target.value)}
                className="text-xs h-8"
                required
              />
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs font-medium text-text">
                Email Address <span className="text-[var(--danger)]">*</span>
              </Label>
              <Input
                type="email"
                value={formEmail}
                onChange={(e) => setFormEmail(e.target.value)}
                className="text-xs h-8 font-mono"
                required
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">Company Name</Label>
                <Input
                  value={formCompany}
                  onChange={(e) => setFormCompany(e.target.value)}
                  className="text-xs h-8"
                />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">Phone</Label>
                <Input
                  value={formPhone}
                  onChange={(e) => setFormPhone(e.target.value)}
                  className="text-xs h-8 font-mono"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs font-medium text-text">Tax ID (GSTIN / VAT)</Label>
              <Input
                value={formTaxId}
                onChange={(e) => setFormTaxId(e.target.value)}
                className="text-xs h-8 font-mono"
              />
            </div>

            <div className="space-y-2 pt-2 border-t border-border">
              <Label className="text-xs font-semibold text-text">Billing Address</Label>
              <div className="space-y-2">
                <Input
                  value={formLine1}
                  onChange={(e) => setFormLine1(e.target.value)}
                  placeholder="Street Address Line 1"
                  className="text-xs h-8"
                />
                <div className="grid grid-cols-2 gap-2">
                  <Input
                    value={formCity}
                    onChange={(e) => setFormCity(e.target.value)}
                    placeholder="City"
                    className="text-xs h-8"
                  />
                  <Input
                    value={formState}
                    onChange={(e) => setFormState(e.target.value)}
                    placeholder="State / Province"
                    className="text-xs h-8"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <Input
                    value={formPostalCode}
                    onChange={(e) => setFormPostalCode(e.target.value)}
                    placeholder="Postal Code"
                    className="text-xs h-8 font-mono"
                  />
                  <Input
                    value={formCountry}
                    onChange={(e) => setFormCountry(e.target.value)}
                    placeholder="Country"
                    className="text-xs h-8"
                  />
                </div>
              </div>
            </div>

            <div className="space-y-1.5 pt-2 border-t border-border">
              <Label className="text-xs font-medium text-text">Internal Notes</Label>
              <Textarea
                value={formNotes}
                onChange={(e) => setFormNotes(e.target.value)}
                rows={3}
                className="text-xs"
              />
            </div>

            <SheetFooter className="pt-4 border-t border-border">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setSheetOpen(false)}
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
                {isSubmitting ? "Saving..." : "Save Changes"}
              </Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>
    </div>
  );
}
