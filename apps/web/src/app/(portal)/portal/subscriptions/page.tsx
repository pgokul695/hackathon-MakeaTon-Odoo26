import { PageHeader } from "@/components/app/page-header";
import { EmptyState } from "@/components/app/empty-state";
import { Repeat } from "lucide-react";
import { Badge } from "@/components/ui/badge";

export default function PortalSubscriptionsPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Your Subscriptions"
        description="View your active software subscriptions, renewal dates, and billing cadences."
        badge={<Badge variant="secondary">Customer Portal</Badge>}
      />
      <EmptyState
        icon={<Repeat className="h-6 w-6 text-primary" />}
        title="Customer Subscriptions Portal"
        description="Self-service subscription upgrades, plan switches, and cancellations will be available in later phases."
      />
    </div>
  );
}
