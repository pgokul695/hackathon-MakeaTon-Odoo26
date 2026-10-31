import { PageHeader } from "@/components/app/page-header";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ApiStatusBadge } from "@/components/app/api-status-badge";
import { ThemeToggle } from "@/components/app/theme-toggle";
import { Badge } from "@/components/ui/badge";

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Workspace Settings"
        description="Environment configurations, system health status, and administrative preferences."
        badge={<Badge variant="secondary">System</Badge>}
      />

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">API Backend Connection</CardTitle>
            <CardDescription className="text-xs">
              Live connectivity status to the FastAPI backend service
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between p-3 rounded-md bg-surface-raised/40 border border-border">
              <span className="text-xs font-medium text-text">
                Service Status
              </span>
              <ApiStatusBadge />
            </div>
            <div className="text-xs text-text-muted space-y-1">
              <p>
                Default Endpoint:{" "}
                <code className="font-mono text-text">
                  http://localhost:8000
                </code>
              </p>
              <p>
                OpenAPI Spec:{" "}
                <code className="font-mono text-text">
                  /api/v1/openapi.json
                </code>
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Appearance & Interface</CardTitle>
            <CardDescription className="text-xs">
              Select your color preference across Light, Dark, or System
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between p-3 rounded-md bg-surface-raised/40 border border-border">
              <span className="text-xs font-medium text-text">
                Active Theme
              </span>
              <ThemeToggle />
            </div>
            <p className="text-xs text-text-muted">
              Theme preference is persisted and respects the operating
              system&apos;s color mode.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Billing & Payment Terms</CardTitle>
            <CardDescription className="text-xs">
              Manage net days due and invoice payment schedules
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-xs text-text-muted">
              Configure payment terms (Immediate, Net 15, Net 30, Net 45) applied to customer subscriptions.
            </p>
            <a
              href="/settings/payment-terms"
              className="inline-flex items-center text-xs font-medium text-primary hover:underline gap-1"
            >
              Configure Payment Terms &rarr;
            </a>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
