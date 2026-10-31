import { ComingSoonPlaceholder } from "@/components/app/coming-soon-placeholder";

export default function InvoicesPage() {
  return (
    <ComingSoonPlaceholder
      title="Invoices"
      description="Automated invoice generation, tax calculations, discounts, and payment tracking."
      phase="Phase 3 Scope"
      details="Invoice states (draft, confirmed, paid, cancelled, overdue), immutable line items, and Resend email delivery will be introduced in Phase 3."
    />
  );
}
