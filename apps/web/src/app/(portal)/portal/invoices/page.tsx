import { PageHeader } from "@/components/app/page-header";
import { EmptyState } from "@/components/app/empty-state";
import { Receipt } from "lucide-react";
import { Badge } from "@/components/ui/badge";

export default function PortalInvoicesPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Invoices & Receipts"
        description="Download past invoices, track payment receipts, and view outstanding balances."
        badge={<Badge variant="secondary">Customer Portal</Badge>}
      />
      <EmptyState
        icon={<Receipt className="h-6 w-6 text-primary" />}
        title="Billing History & Invoices"
        description="Historical PDF invoice downloads and Stripe test checkout links will be enabled in later phases."
      />
    </div>
  );
}
