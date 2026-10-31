import Link from "next/link";
import {
  ArrowRight,
  CreditCard,
  DollarSign,
  Layers,
  Repeat,
  Users,
} from "lucide-react";
import { PageHeader } from "@/components/app/page-header";
import { StatCard } from "@/components/app/stat-card";
import { Money } from "@/components/app/money";
import { ChartCard } from "@/components/charts/chart-card";
import {
  SampleAreaChart,
  SampleBarChart,
} from "@/components/charts/sample-charts";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function DashboardPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Finance & Operations Dashboard"
        description="Subscription revenue performance, billing operations, and system health metrics."
        badge={<Badge variant="default">Phase 0 Foundation</Badge>}
        actions={
          <div className="flex items-center gap-2">
            <Button asChild variant="outline" size="sm">
              <Link href="/design">
                <span>Design Preview</span>
                <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
              </Link>
            </Button>
          </div>
        }
      />

      {/* Top Metric Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Monthly Recurring (MRR)"
          value={<Money amount={45200} currency="INR" />}
          delta={{ value: "+16.2%", trend: "up", period: "vs previous month" }}
          icon={<DollarSign className="h-4 w-4" />}
        />
        <StatCard
          label="Active Subscriptions"
          value="1,428"
          delta={{ value: "+8.4%", trend: "up", period: "vs previous month" }}
          icon={<Repeat className="h-4 w-4" />}
        />
        <StatCard
          label="Invoiced This Month"
          value={<Money amount={56400} currency="INR" />}
          delta={{ value: "+17.5%", trend: "up", period: "vs previous month" }}
          icon={<CreditCard className="h-4 w-4" />}
        />
        <StatCard
          label="Average Revenue Per User"
          value={<Money amount={1890} currency="INR" />}
          delta={{ value: "-0.8%", trend: "down", period: "vs previous month" }}
          icon={<Users className="h-4 w-4" />}
        />
      </div>

      {/* Charts Section */}
      <div className="grid gap-6 lg:grid-cols-2">
        <ChartCard
          title="MRR Growth Velocity"
          description="Trajectory of recurring subscription revenue over the last 6 months"
        >
          <SampleAreaChart />
        </ChartCard>

        <ChartCard
          title="Invoiced vs Collected Volume"
          description="Monthly comparison between generated invoices and realized payments"
        >
          <SampleBarChart />
        </ChartCard>
      </div>

      {/* Workspace Architecture Overview Card */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">
            Brightloop Monorepo & System Architecture
          </CardTitle>
          <CardDescription className="text-xs">
            Phase 0 scaffolds the unified application shell, styling tokens, and
            backend services.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-md border border-border p-3 bg-surface-raised/40 space-y-1.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-text">
                <Repeat className="h-4 w-4 text-primary" />
                <span>Backend Architecture</span>
              </div>
              <p className="text-[11px] text-text-muted leading-relaxed">
                Python 3.12, FastAPI, sync SQLAlchemy 2.0 with psycopg3, Alembic
                migrations, and background worker loop.
              </p>
            </div>

            <div className="rounded-md border border-border p-3 bg-surface-raised/40 space-y-1.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-text">
                <Layers className="h-4 w-4 text-primary" />
                <span>Frontend Design System</span>
              </div>
              <p className="text-[11px] text-text-muted leading-relaxed">
                Tokens-driven Next.js App Router, shadcn/ui components,
                next-themes dark/light mode, and live Recharts theming.
              </p>
            </div>

            <div className="rounded-md border border-border p-3 bg-surface-raised/40 space-y-1.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-text">
                <DollarSign className="h-4 w-4 text-primary" />
                <span>Financial Conventions</span>
              </div>
              <p className="text-[11px] text-text-muted leading-relaxed">
                Numeric(12,2) immutable snapshots, UTC timestamps, keyset
                pagination, and typed Pydantic contracts.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
