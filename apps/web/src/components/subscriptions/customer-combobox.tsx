"use client";

import * as React from "react";
import { CustomerItem, fetchCustomers, createCustomer } from "@/lib/customers-api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { Check, ChevronsUpDown, Plus, Search, User, Building, Loader2 } from "lucide-react";
import { toast } from "sonner";

interface CustomerComboboxProps {
  value: string;
  onChange: (customerId: string, customer?: CustomerItem) => void;
  disabled?: boolean;
  className?: string;
  placeholder?: string;
}

export function CustomerCombobox({
  value,
  onChange,
  disabled = false,
  className = "",
  placeholder = "Select customer...",
}: CustomerComboboxProps) {
  const [isOpen, setIsOpen] = React.useState(false);
  const [search, setSearch] = React.useState("");
  const [customers, setCustomers] = React.useState<CustomerItem[]>([]);
  const [isLoading, setIsLoading] = React.useState(false);

  // Selected customer object cache
  const [selectedCustomer, setSelectedCustomer] = React.useState<CustomerItem | null>(null);

  // Quick Create Customer Modal State
  const [createDialogOpen, setCreateDialogOpen] = React.useState(false);
  const [createLoading, setCreateLoading] = React.useState(false);
  const [newName, setNewName] = React.useState("");
  const [newEmail, setNewEmail] = React.useState("");
  const [newCompany, setNewCompany] = React.useState("");
  const [newPhone, setNewPhone] = React.useState("");

  // Debounced search
  React.useEffect(() => {
    let ignore = false;
    const timer = setTimeout(async () => {
      setIsLoading(true);
      try {
        const res = await fetchCustomers({
          q: search || undefined,
          is_active: true,
          limit: 30,
        });
        if (!ignore) {
          setCustomers(res.items);
          // If value is set but not in cache, try to find it
          if (value && !selectedCustomer) {
            const match = res.items.find((c) => c.id === value);
            if (match) setSelectedCustomer(match);
          }
        }
      } catch (err) {
        console.error("Failed to load customers", err);
      } finally {
        if (!ignore) setIsLoading(false);
      }
    }, 200);

    return () => {
      ignore = true;
      clearTimeout(timer);
    };
  }, [search, value, selectedCustomer]);

  const handleSelect = (cust: CustomerItem) => {
    setSelectedCustomer(cust);
    onChange(cust.id, cust);
    setIsOpen(false);
  };

  const handleQuickCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim() || !newEmail.trim()) {
      toast.error("Name and Email are required");
      return;
    }
    setCreateLoading(true);
    try {
      const created = await createCustomer({
        name: newName.trim(),
        email: newEmail.trim(),
        company_name: newCompany.trim() || null,
        phone: newPhone.trim() || null,
      });
      toast.success(`Customer "${created.name}" created!`);
      setSelectedCustomer(created);
      onChange(created.id, created);
      setCustomers((prev) => [created, ...prev]);
      setCreateDialogOpen(false);
      setIsOpen(false);
      // Reset form
      setNewName("");
      setNewEmail("");
      setNewCompany("");
      setNewPhone("");
    } catch (err) {
      toast.error(
        "Failed to create customer: " +
          (err instanceof Error ? err.message : "Email conflict or error")
      );
    } finally {
      setCreateLoading(false);
    }
  };

  return (
    <div className={`relative ${className}`}>
      {/* Combobox Trigger */}
      <button
        type="button"
        disabled={disabled}
        onClick={() => setIsOpen((prev) => !prev)}
        className="w-full flex items-center justify-between rounded-md border border-border bg-surface px-3 py-2 text-xs text-text shadow-xs hover:bg-muted/30 focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-50 cursor-pointer"
      >
        {selectedCustomer ? (
          <div className="flex items-center gap-2 text-left truncate">
            <span className="font-semibold text-text truncate">
              {selectedCustomer.name}
            </span>
            {selectedCustomer.company_name && (
              <span className="text-text-muted truncate">
                ({selectedCustomer.company_name})
              </span>
            )}
            <span className="text-[11px] text-text-muted font-mono truncate">
              - {selectedCustomer.email}
            </span>
          </div>
        ) : (
          <span className="text-text-muted">{placeholder}</span>
        )}
        <ChevronsUpDown className="h-4 w-4 shrink-0 text-text-muted opacity-70" />
      </button>

      {/* Dropdown Menu */}
      {isOpen && (
        <>
          <div
            className="fixed inset-0 z-40"
            onClick={() => setIsOpen(false)}
          />
          <div className="absolute top-full left-0 right-0 mt-1 z-50 rounded-lg border border-border bg-surface p-2 shadow-lg space-y-2">
            {/* Search Input */}
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-text-muted" />
              <Input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name, company, email..."
                className="pl-8 h-8 text-xs"
                autoFocus
              />
            </div>

            {/* Quick Create Button */}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                setCreateDialogOpen(true);
              }}
              className="w-full justify-start gap-2 text-xs h-8 border-dashed text-primary hover:text-primary cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" /> Create New Customer
            </Button>

            {/* List */}
            <div className="max-h-56 overflow-y-auto space-y-1 divide-y divide-border/30">
              {isLoading && customers.length === 0 ? (
                <div className="p-4 text-center text-xs text-text-muted">
                  <Loader2 className="h-4 w-4 animate-spin mx-auto mb-1 text-primary" />
                  Loading customers...
                </div>
              ) : customers.length === 0 ? (
                <div className="p-4 text-center text-xs text-text-muted">
                  No matching customers found.
                </div>
              ) : (
                customers.map((c) => {
                  const isSelected = c.id === value;
                  return (
                    <button
                      type="button"
                      key={c.id}
                      onClick={() => handleSelect(c)}
                      className={`w-full text-left p-2 rounded flex items-center justify-between text-xs transition-colors cursor-pointer ${
                        isSelected
                          ? "bg-primary/10 text-primary font-medium"
                          : "hover:bg-muted/50 text-text"
                      }`}
                    >
                      <div className="space-y-0.5 truncate pr-2">
                        <div className="flex items-center gap-1.5 truncate">
                          <span className="font-semibold text-text truncate">
                            {c.name}
                          </span>
                          {c.company_name && (
                            <span className="text-[11px] text-text-muted truncate">
                              • {c.company_name}
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-text-muted font-mono truncate">
                          {c.email}
                        </div>
                      </div>
                      {isSelected && (
                        <Check className="h-4 w-4 shrink-0 text-primary" />
                      )}
                    </button>
                  );
                })
              )}
            </div>
          </div>
        </>
      )}

      {/* Quick Create Dialog */}
      <Dialog open={createDialogOpen} onOpenChange={setCreateDialogOpen}>
        <DialogContent className="sm:max-w-md">
          <form onSubmit={handleQuickCreate} className="space-y-4">
            <DialogHeader>
              <DialogTitle className="text-base font-bold flex items-center gap-2">
                <User className="h-4 w-4 text-primary" /> Create New Customer
              </DialogTitle>
            </DialogHeader>

            <div className="space-y-3">
              <div className="space-y-1">
                <Label htmlFor="qc-name" className="text-xs font-medium">
                  Contact Person Name *
                </Label>
                <Input
                  id="qc-name"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. Jane Doe"
                  required
                  className="h-8 text-xs"
                />
              </div>

              <div className="space-y-1">
                <Label htmlFor="qc-email" className="text-xs font-medium">
                  Email Address *
                </Label>
                <Input
                  id="qc-email"
                  type="email"
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  placeholder="jane@example.com"
                  required
                  className="h-8 text-xs"
                />
              </div>

              <div className="space-y-1">
                <Label htmlFor="qc-company" className="text-xs font-medium">
                  Company Name (optional)
                </Label>
                <Input
                  id="qc-company"
                  value={newCompany}
                  onChange={(e) => setNewCompany(e.target.value)}
                  placeholder="Acme Corp"
                  className="h-8 text-xs"
                />
              </div>

              <div className="space-y-1">
                <Label htmlFor="qc-phone" className="text-xs font-medium">
                  Phone (optional)
                </Label>
                <Input
                  id="qc-phone"
                  value={newPhone}
                  onChange={(e) => setNewPhone(e.target.value)}
                  placeholder="+1-555-0199"
                  className="h-8 text-xs"
                />
              </div>
            </div>

            <DialogFooter className="gap-2 sm:gap-0">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setCreateDialogOpen(false)}
                className="cursor-pointer"
              >
                Cancel
              </Button>
              <Button
                type="submit"
                size="sm"
                disabled={createLoading}
                className="cursor-pointer"
              >
                {createLoading ? "Creating..." : "Create & Select"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
