import { PageHeader } from "@/components/app/page-header";
import { EmptyState } from "@/components/app/empty-state";
import { UserCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";

export default function PortalAccountPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Account & Billing Information"
        description="Manage company details, tax registration (GSTIN/VAT), and billing contacts."
        badge={<Badge variant="secondary">Customer Portal</Badge>}
      />
      <EmptyState
        icon={<UserCheck className="h-6 w-6 text-primary" />}
        title="Customer Profile Management"
        description="Account contact maintenance and tax ID self-updates will be enabled in later phases."
      />
    </div>
  );
}
