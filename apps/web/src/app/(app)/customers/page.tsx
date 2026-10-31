"use client";

import * as React from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useAuth } from "@/providers/auth-provider";
import {
  fetchCustomers,
  createCustomer,
  updateCustomer,
  archiveCustomer,
  restoreCustomer,
  sendCustomerPortalInvitation,
  CustomerItem,
  CustomerCreateInput,
} from "@/lib/customers-api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetDescription,
  SheetFooter,
} from "@/components/ui/sheet";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Users,
  Plus,
  Search,
  MoreHorizontal,
  Mail,
  Building,
  Phone,
  CheckCircle2,
  Clock,
  Send,
  Archive,
  RefreshCw,
  ExternalLink,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api-client";

export default function CustomersPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("customer:write");

  // Filter & Search states
  const [search, setSearch] = React.useState("");
  const [debouncedSearch, setDebouncedSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<"all" | "active" | "archived">("active");
  const [portalFilter, setPortalFilter] = React.useState<"all" | "linked" | "unlinked">("all");

  // Keyset pagination
  const [cursor, setCursor] = React.useState<string | undefined>(undefined);
  const [cursorStack, setCursorStack] = React.useState<string[]>([]);

  // Search debounce
  React.useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search);
      setCursor(undefined);
      setCursorStack([]);
    }, 300);
    return () => clearTimeout(timer);
  }, [search]);

  // Customer query
  const {
    data: customersData,
    isLoading,
    isFetching,
    error,
  } = useQuery({
    queryKey: [
      "customers",
      debouncedSearch,
      statusFilter,
      portalFilter,
      cursor,
    ],
    queryFn: () =>
      fetchCustomers({
        q: debouncedSearch || undefined,
        is_active:
          statusFilter === "all"
            ? undefined
            : statusFilter === "active"
            ? true
            : false,
        has_portal_login:
          portalFilter === "all"
            ? undefined
            : portalFilter === "linked"
            ? true
            : false,
        cursor,
        limit: 25,
      }),
  });

  const customers = customersData?.items ?? [];
  const nextCursor = customersData?.next_cursor;
  const hasMore = customersData?.has_more ?? false;

  // Pagination navigation
  const handleNext = () => {
    if (nextCursor) {
      setCursorStack((prev) => [...prev, cursor || ""]);
      setCursor(nextCursor);
    }
  };

  const handlePrev = () => {
    if (cursorStack.length > 0) {
      const prev = cursorStack[cursorStack.length - 1];
      setCursorStack((prevList) => prevList.slice(0, -1));
      setCursor(prev || undefined);
    }
  };

  // Sheet Create / Edit state
  const [sheetOpen, setSheetOpen] = React.useState(false);
  const [editingCustomer, setEditingCustomer] = React.useState<CustomerItem | null>(null);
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

  const openCreateSheet = () => {
    setEditingCustomer(null);
    setFormName("");
    setFormEmail("");
    setFormCompany("");
    setFormPhone("");
    setFormTaxId("");
    setFormNotes("");
    setFormLine1("");
    setFormCity("");
    setFormState("");
    setFormPostalCode("");
    setFormCountry("");
    setFormError(null);
    setSheetOpen(true);
  };

  const openEditSheet = (cust: CustomerItem) => {
    setEditingCustomer(cust);
    setFormName(cust.name);
    setFormEmail(cust.email);
    setFormCompany(cust.company_name || "");
    setFormPhone(cust.phone || "");
    setFormTaxId(cust.tax_id || "");
    setFormNotes(cust.notes || "");
    const addr = cust.billing_address || {};
    setFormLine1(addr.line1 || "");
    setFormCity(addr.city || "");
    setFormState(addr.state || "");
    setFormPostalCode(addr.postal_code || "");
    setFormCountry(addr.country || "");
    setFormError(null);
    setSheetOpen(true);
  };

  const handleSaveCustomer = async (e: React.FormEvent) => {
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
      if (editingCustomer) {
        await updateCustomer(editingCustomer.id, {
          name: formName.trim(),
          email: formEmail.trim(),
          company_name: formCompany.trim() || null,
          phone: formPhone.trim() || null,
          tax_id: formTaxId.trim() || null,
          notes: formNotes.trim() || null,
          billing_address: billingAddress,
        });
        toast.success("Customer updated successfully.");
      } else {
        await createCustomer({
          name: formName.trim(),
          email: formEmail.trim(),
          company_name: formCompany.trim() || null,
          phone: formPhone.trim() || null,
          tax_id: formTaxId.trim() || null,
          notes: formNotes.trim() || null,
          billing_address: billingAddress,
        });
        toast.success("Customer created successfully.");
      }
      setSheetOpen(false);
      queryClient.invalidateQueries({ queryKey: ["customers"] });
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError(err instanceof Error ? err.message : "Failed to save customer.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  // Portal Invite Mutation
  const inviteMutation = useMutation({
    mutationFn: (customerId: string) => sendCustomerPortalInvitation(customerId),
    onSuccess: (_, customerId) => {
      toast.success("Portal invitation sent via email.");
      queryClient.invalidateQueries({ queryKey: ["customers"] });
    },
    onError: (err) => {
      toast.error(
        err instanceof Error ? err.message : "Failed to send invitation."
      );
    },
  });

  // Archive / Restore Mutations
  const archiveMutation = useMutation({
    mutationFn: (id: string) => archiveCustomer(id),
    onSuccess: () => {
      toast.success("Customer archived.");
      queryClient.invalidateQueries({ queryKey: ["customers"] });
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Failed to archive.");
    },
  });

  const restoreMutation = useMutation({
    mutationFn: (id: string) => restoreCustomer(id),
    onSuccess: () => {
      toast.success("Customer restored.");
      queryClient.invalidateQueries({ queryKey: ["customers"] });
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Failed to restore.");
    },
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text flex items-center gap-2">
            <Users className="h-5 w-5 text-primary" /> Customers
          </h1>
          <p className="text-xs text-text-muted">
            Manage enterprise accounts, billing addresses, contacts, and customer portal access.
          </p>
        </div>
        {canWrite && (
          <Button
            onClick={openCreateSheet}
            className="gap-1.5 text-xs h-9 bg-primary text-primary-foreground hover:bg-primary-hover shadow-xs"
          >
            <Plus className="h-4 w-4" /> Add Customer
          </Button>
        )}
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-3 p-3 rounded-xl border border-border bg-surface shadow-xs">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-text-muted" />
          <Input
            placeholder="Search by name, company, or email..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9 text-xs h-9 bg-surface-raised"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Status Segment */}
          <div className="inline-flex rounded-lg border border-border bg-muted/30 p-0.5 text-xs">
            <button
              onClick={() => {
                setStatusFilter("active");
                setCursor(undefined);
              }}
              className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                statusFilter === "active"
                  ? "bg-surface text-text shadow-xs"
                  : "text-text-muted hover:text-text"
              }`}
            >
              Active
            </button>
            <button
              onClick={() => {
                setStatusFilter("archived");
                setCursor(undefined);
              }}
              className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                statusFilter === "archived"
                  ? "bg-surface text-text shadow-xs"
                  : "text-text-muted hover:text-text"
              }`}
            >
              Archived
            </button>
            <button
              onClick={() => {
                setStatusFilter("all");
                setCursor(undefined);
              }}
              className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                statusFilter === "all"
                  ? "bg-surface text-text shadow-xs"
                  : "text-text-muted hover:text-text"
              }`}
            >
              All
            </button>
          </div>

          {/* Portal Filter */}
          <div className="inline-flex rounded-lg border border-border bg-muted/30 p-0.5 text-xs">
            <button
              onClick={() => {
                setPortalFilter("all");
                setCursor(undefined);
              }}
              className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                portalFilter === "all"
                  ? "bg-surface text-text shadow-xs"
                  : "text-text-muted hover:text-text"
              }`}
            >
              All Portal
            </button>
            <button
              onClick={() => {
                setPortalFilter("linked");
                setCursor(undefined);
              }}
              className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                portalFilter === "linked"
                  ? "bg-surface text-text shadow-xs"
                  : "text-text-muted hover:text-text"
              }`}
            >
              Linked
            </button>
            <button
              onClick={() => {
                setPortalFilter("unlinked");
                setCursor(undefined);
              }}
              className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                portalFilter === "unlinked"
                  ? "bg-surface text-text shadow-xs"
                  : "text-text-muted hover:text-text"
              }`}
            >
              Unlinked
            </button>
          </div>
        </div>
      </div>

      {/* Customer Table */}
      <div className="rounded-xl border border-border bg-surface overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 font-medium text-text-muted">
                <th className="py-3 px-4">Contact Person</th>
                <th className="py-3 px-4">Company</th>
                <th className="py-3 px-4">Email</th>
                <th className="py-3 px-4">Phone</th>
                <th className="py-3 px-4">Portal Login</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/60">
              {isLoading ? (
                Array.from({ length: 6 }).map((_, i) => (
                  <tr key={`skel-${i}`} className="animate-pulse">
                    <td className="py-3.5 px-4">
                      <div className="h-4 w-32 bg-muted rounded" />
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="h-4 w-24 bg-muted rounded" />
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="h-4 w-36 bg-muted rounded" />
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="h-4 w-20 bg-muted rounded" />
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="h-4 w-16 bg-muted rounded" />
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="h-4 w-14 bg-muted rounded" />
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <div className="h-4 w-8 bg-muted rounded ml-auto" />
                    </td>
                  </tr>
                ))
              ) : error ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-xs text-[var(--danger)]">
                    {error instanceof Error ? error.message : "Failed to load customers."}
                  </td>
                </tr>
              ) : customers.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-xs text-text-muted">
                    No customers found matching your filters.
                  </td>
                </tr>
              ) : (
                customers.map((c) => (
                  <tr
                    key={c.id}
                    onClick={() => router.push(`/customers/${c.id}`)}
                    className="hover:bg-surface-raised cursor-pointer transition-colors"
                  >
                    <td className="py-3 px-4 font-semibold text-text">
                      {c.name}
                    </td>
                    <td className="py-3 px-4 text-text-muted">
                      {c.company_name ? (
                        <span className="flex items-center gap-1.5 text-text">
                          <Building className="h-3.5 w-3.5 text-text-muted" />
                          {c.company_name}
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-3 px-4 text-text font-mono text-[11px]">
                      {c.email}
                    </td>
                    <td className="py-3 px-4 text-text-muted font-mono text-[11px]">
                      {c.phone || "—"}
                    </td>
                    <td className="py-3 px-4">
                      {c.has_portal_login ? (
                        <Badge
                          variant="outline"
                          className="text-[10px] font-medium border-[var(--success-border)] text-[var(--success)] bg-[var(--success-subtle)] gap-1"
                        >
                          <CheckCircle2 className="h-3 w-3" /> Linked
                        </Badge>
                      ) : (
                        <Badge
                          variant="outline"
                          className="text-[10px] font-medium text-text-muted border-border bg-muted/40"
                        >
                          Unlinked
                        </Badge>
                      )}
                    </td>
                    <td className="py-3 px-4">
                      {c.is_active ? (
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
                    <td
                      className="py-3 px-4 text-right"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-7 w-7 text-text-muted hover:text-text"
                            aria-label="Actions"
                          >
                            <MoreHorizontal className="h-4 w-4" />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end" className="text-xs">
                          <DropdownMenuItem
                            onClick={() => router.push(`/customers/${c.id}`)}
                            className="gap-2"
                          >
                            <ExternalLink className="h-3.5 w-3.5 text-text-muted" /> View Customer
                          </DropdownMenuItem>
                          {canWrite && (
                            <>
                              <DropdownMenuItem
                                onClick={() => openEditSheet(c)}
                                className="gap-2"
                              >
                                Edit Profile
                              </DropdownMenuItem>
                              {!c.has_portal_login && (
                                <DropdownMenuItem
                                  onClick={() => inviteMutation.mutate(c.id)}
                                  className="gap-2"
                                >
                                  <Send className="h-3.5 w-3.5 text-primary" /> Invite to Portal
                                </DropdownMenuItem>
                              )}
                              {c.is_active ? (
                                <DropdownMenuItem
                                  onClick={() => archiveMutation.mutate(c.id)}
                                  className="gap-2 text-[var(--danger)]"
                                >
                                  <Archive className="h-3.5 w-3.5" /> Archive
                                </DropdownMenuItem>
                              ) : (
                                <DropdownMenuItem
                                  onClick={() => restoreMutation.mutate(c.id)}
                                  className="gap-2 text-[var(--success)]"
                                >
                                  <RefreshCw className="h-3.5 w-3.5" /> Restore
                                </DropdownMenuItem>
                              )}
                            </>
                          )}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Keyset Pagination Bar */}
        <div className="flex items-center justify-between px-4 py-3 border-t border-border bg-surface text-xs text-text-muted">
          <span>
            {customers.length > 0
              ? `Showing ${customers.length} customer${customers.length === 1 ? "" : "s"}`
              : "No records"}
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={cursorStack.length === 0 || isFetching}
              onClick={handlePrev}
              className="h-7 text-xs px-2.5"
            >
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!hasMore || isFetching}
              onClick={handleNext}
              className="h-7 text-xs px-2.5"
            >
              Next
            </Button>
          </div>
        </div>
      </div>

      {/* Customer Create / Edit Sheet */}
      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent className="sm:max-w-lg overflow-y-auto">
          <SheetHeader>
            <SheetTitle className="text-base font-bold text-text">
              {editingCustomer ? "Edit Customer Profile" : "Add New Customer"}
            </SheetTitle>
            <SheetDescription className="text-xs text-text-muted">
              Configure contact details and billing addresses for invoicing and quotations.
            </SheetDescription>
          </SheetHeader>

          <form onSubmit={handleSaveCustomer} className="space-y-4 py-4 text-xs">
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
                placeholder="Jane Doe"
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
                placeholder="jane@enterprise.com"
                className="text-xs h-8 font-mono"
                required
              />
              <p className="text-[10px] text-text-muted">
                Portal linking automatically matches verified accounts with this email.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">Company Name</Label>
                <Input
                  value={formCompany}
                  onChange={(e) => setFormCompany(e.target.value)}
                  placeholder="Acme Corp"
                  className="text-xs h-8"
                />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-medium text-text">Phone</Label>
                <Input
                  value={formPhone}
                  onChange={(e) => setFormPhone(e.target.value)}
                  placeholder="+91 98765 43210"
                  className="text-xs h-8 font-mono"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs font-medium text-text">Tax ID (GSTIN / VAT)</Label>
              <Input
                value={formTaxId}
                onChange={(e) => setFormTaxId(e.target.value)}
                placeholder="29AAAAA0000A1Z5"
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
                placeholder="Private operational notes..."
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
                {isSubmitting ? "Saving..." : editingCustomer ? "Save Changes" : "Create Customer"}
              </Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>
    </div>
  );
}
