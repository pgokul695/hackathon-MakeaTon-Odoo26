"use client";

import * as React from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { toast } from "sonner";
import {
  ArrowLeft,
  DollarSign,
  Download,
  Filter,
  Layers,
  Plus,
  Repeat,
  Search,
  Sparkles,
  TrendingUp,
} from "lucide-react";

import { StatCard } from "@/components/app/stat-card";
import {
  StatusBadge,
  SubscriptionState,
  InvoiceState,
} from "@/components/app/status-badge";
import { Money } from "@/components/app/money";
import { EmptyState } from "@/components/app/empty-state";
import { DataTableShell } from "@/components/app/data-table-shell";
import { ChartCard } from "@/components/charts/chart-card";
import {
  SampleAreaChart,
  SampleBarChart,
  SampleDonutChart,
} from "@/components/charts/sample-charts";
import { ThemeToggle } from "@/components/app/theme-toggle";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Skeleton } from "@/components/ui/skeleton";
import { Separator } from "@/components/ui/separator";
import {
  Pagination,
  PaginationContent,
  PaginationItem,
  PaginationLink,
  PaginationNext,
  PaginationPrevious,
} from "@/components/ui/pagination";
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { DatePicker } from "@/components/ui/date-picker";

const formSchema = z.object({
  planName: z.string().min(3, "Plan name must be at least 3 characters"),
  monthlyPrice: z.coerce.number().min(1, "Price must be greater than zero"),
  billingCycle: z.enum(["monthly", "yearly"]),
  autoRenew: z.boolean(),
  notes: z.string().optional(),
});

type FormValues = z.infer<typeof formSchema>;

const sampleTableData = [
  {
    id: "SUB-8291",
    customer: "Acme Cybernetics Ltd",
    plan: "Enterprise Pro (Annual)",
    amount: 144000,
    subStatus: "active" as SubscriptionState,
    invStatus: "paid" as InvoiceState,
    date: "2026-10-15",
  },
  {
    id: "SUB-7419",
    customer: "HyperScale Dynamics",
    plan: "Growth Tier (Monthly)",
    amount: 12500,
    subStatus: "confirmed" as SubscriptionState,
    invStatus: "confirmed" as InvoiceState,
    date: "2026-10-24",
  },
  {
    id: "SUB-6102",
    customer: "Nexus Global Robotics",
    plan: "Starter Tier (Monthly)",
    amount: 4999,
    subStatus: "quotation" as SubscriptionState,
    invStatus: "draft" as InvoiceState,
    date: "2026-10-28",
  },
  {
    id: "SUB-5541",
    customer: "Synthetix Bio Labs",
    plan: "Enterprise Pro (Monthly)",
    amount: 18000,
    subStatus: "paused" as SubscriptionState,
    invStatus: "overdue" as InvoiceState,
    date: "2026-09-30",
  },
  {
    id: "SUB-4210",
    customer: "Vanguard Cloud Inc",
    plan: "Growth Tier (Annual)",
    amount: 98000,
    subStatus: "closed" as SubscriptionState,
    invStatus: "cancelled" as InvoiceState,
    date: "2026-08-12",
  },
];

export function DesignPreviewClient() {
  const [dialogOpen, setDialogOpen] = React.useState(false);
  const [selectedDate, setSelectedDate] = React.useState<Date | undefined>(
    () => new Date(2026, 9, 31),
  );

  const form = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      planName: "Pro Subscription Tier",
      monthlyPrice: 4999,
      billingCycle: "monthly",
      autoRenew: true,
      notes: "Standard recurring contract terms apply.",
    },
  });

  const onSubmit = (values: FormValues) => {
    toast.success("Form validated successfully", {
      description: `Plan "${values.planName}" configured at ₹${values.monthlyPrice}/${values.billingCycle}`,
    });
  };

  return (
    <div className="space-y-10 pb-16">
      {/* Top Navigation & Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-border pb-6">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Button
              asChild
              variant="ghost"
              size="sm"
              className="h-7 px-2 text-text-muted hover:text-text"
            >
              <Link href="/dashboard">
                <ArrowLeft className="mr-1 h-3.5 w-3.5" />
                <span>Dashboard</span>
              </Link>
            </Button>
            <Badge variant="default" className="text-[10px]">
              Dev Preview
            </Badge>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-text">
            Brightloop Design System &amp; Tokens
          </h1>
          <p className="text-xs text-text-muted sm:text-sm">
            Interactive preview of design tokens, form controls, charts, and
            financial data density.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5 p-1 rounded-md bg-surface-raised border border-border">
            <span className="text-xs font-medium text-text px-2">
              Theme Mode:
            </span>
            <ThemeToggle />
          </div>
        </div>
      </div>

      {/* SECTION 1: Stat Cards */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-text">
              Financial Stat Cards
            </h2>
            <p className="text-xs text-text-muted">
              Compact metrics with tabular numerals and delta indicators
            </p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Monthly Recurring Revenue"
            value={<Money amount={452000.5} currency="INR" />}
            delta={{ value: "+14.8%", trend: "up", period: "vs last month" }}
            icon={<TrendingUp className="h-4 w-4" />}
          />
          <StatCard
            label="Active Subscriptions"
            value="3,842"
            delta={{ value: "+6.2%", trend: "up", period: "vs last month" }}
            icon={<Repeat className="h-4 w-4" />}
          />
          <StatCard
            label="Collected Invoices"
            value={<Money amount={512800} currency="INR" />}
            delta={{ value: "-2.1%", trend: "down", period: "vs last month" }}
            icon={<DollarSign className="h-4 w-4" />}
          />
          <StatCard
            label="Churn Rate (MRR)"
            value="1.24%"
            delta={{
              value: "0.0%",
              trend: "neutral",
              period: "flat vs target",
            }}
            icon={<Layers className="h-4 w-4" />}
          />
        </div>
      </section>

      {/* SECTION 2: Recharts Live Theming */}
      <section className="space-y-4">
        <div>
          <h2 className="text-base font-semibold text-text">
            Live Theme-Aware Recharts
          </h2>
          <p className="text-xs text-text-muted">
            Bound to <code className="font-mono text-primary">--chart-1</code>{" "}
            through <code className="font-mono text-primary">--chart-6</code>{" "}
            tokens. Toggle theme to verify live adaptation.
          </p>
        </div>

        <div className="grid gap-6 md:grid-cols-3">
          <ChartCard
            title="MRR Trajectory (Area)"
            description="Recurring revenue ramp"
          >
            <SampleAreaChart />
          </ChartCard>

          <ChartCard
            title="Invoiced vs Collected (Bar)"
            description="Cashflow volume by month"
          >
            <SampleBarChart />
          </ChartCard>

          <ChartCard
            title="Plan Distribution (Donut)"
            description="Active accounts by tier"
          >
            <SampleDonutChart />
          </ChartCard>
        </div>
      </section>

      {/* SECTION 3: Status Badges */}
      <section className="space-y-4">
        <div>
          <h2 className="text-base font-semibold text-text">
            Typed Status Badges
          </h2>
          <p className="text-xs text-text-muted">
            Strictly typed variants for subscription lifecycles and invoice
            workflows
          </p>
        </div>

        <Card>
          <CardContent className="p-5 space-y-4">
            <div>
              <p className="text-xs font-semibold text-text-muted uppercase tracking-wider mb-2">
                Subscription States
              </p>
              <div className="flex flex-wrap gap-2">
                <StatusBadge type="subscription" status="draft" />
                <StatusBadge type="subscription" status="quotation" />
                <StatusBadge type="subscription" status="confirmed" />
                <StatusBadge type="subscription" status="active" />
                <StatusBadge type="subscription" status="paused" />
                <StatusBadge type="subscription" status="closed" />
              </div>
            </div>

            <Separator />

            <div>
              <p className="text-xs font-semibold text-text-muted uppercase tracking-wider mb-2">
                Invoice States
              </p>
              <div className="flex flex-wrap gap-2">
                <StatusBadge type="invoice" status="draft" />
                <StatusBadge type="invoice" status="confirmed" />
                <StatusBadge type="invoice" status="paid" />
                <StatusBadge type="invoice" status="cancelled" />
                <StatusBadge type="invoice" status="overdue" />
              </div>
            </div>

            <Separator />

            <div>
              <p className="text-xs font-semibold text-text-muted uppercase tracking-wider mb-2">
                Standard Badges
              </p>
              <div className="flex flex-wrap gap-2">
                <Badge variant="default">Default</Badge>
                <Badge variant="secondary">Secondary</Badge>
                <Badge variant="outline">Outline</Badge>
                <Badge variant="success">Success</Badge>
                <Badge variant="warning">Warning</Badge>
                <Badge variant="danger">Danger</Badge>
                <Badge variant="info">Info</Badge>
              </div>
            </div>
          </CardContent>
        </Card>
      </section>

      {/* SECTION 4: Data Table Shell */}
      <section className="space-y-4">
        <div>
          <h2 className="text-base font-semibold text-text">
            Data Table Shell
          </h2>
          <p className="text-xs text-text-muted">
            High-density data presentation with search, status filters, and
            pagination
          </p>
        </div>

        <DataTableShell
          totalItems={sampleTableData.length}
          toolbar={
            <>
              <div className="flex flex-1 items-center gap-2 max-w-sm">
                <div className="relative w-full">
                  <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-text-muted" />
                  <Input
                    placeholder="Search by customer or contract ID..."
                    className="pl-8 h-9 text-xs"
                  />
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Button variant="outline" size="sm" className="h-9 text-xs">
                  <Filter className="mr-2 h-3.5 w-3.5" />
                  <span>Filter Status</span>
                </Button>
                <Button variant="outline" size="sm" className="h-9 text-xs">
                  <Download className="mr-2 h-3.5 w-3.5" />
                  <span>Export</span>
                </Button>
                <Button size="sm" className="h-9 text-xs">
                  <Plus className="mr-2 h-3.5 w-3.5" />
                  <span>New Contract</span>
                </Button>
              </div>
            </>
          }
          pagination={
            <Pagination>
              <PaginationContent>
                <PaginationItem>
                  <PaginationPrevious href="#" />
                </PaginationItem>
                <PaginationItem>
                  <PaginationLink href="#" isActive>
                    1
                  </PaginationLink>
                </PaginationItem>
                <PaginationItem>
                  <PaginationLink href="#">2</PaginationLink>
                </PaginationItem>
                <PaginationItem>
                  <PaginationNext href="#" />
                </PaginationItem>
              </PaginationContent>
            </Pagination>
          }
        >
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-[120px]">Reference</TableHead>
                <TableHead>Customer</TableHead>
                <TableHead>Plan</TableHead>
                <TableHead>Subscription</TableHead>
                <TableHead>Latest Invoice</TableHead>
                <TableHead className="text-right">Contract Value</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sampleTableData.map((row) => (
                <TableRow key={row.id}>
                  <TableCell className="font-mono text-xs font-semibold text-primary">
                    {row.id}
                  </TableCell>
                  <TableCell className="font-medium text-text">
                    {row.customer}
                  </TableCell>
                  <TableCell className="text-xs text-text-muted">
                    {row.plan}
                  </TableCell>
                  <TableCell>
                    <StatusBadge type="subscription" status={row.subStatus} />
                  </TableCell>
                  <TableCell>
                    <StatusBadge type="invoice" status={row.invStatus} />
                  </TableCell>
                  <TableCell className="text-right">
                    <Money amount={row.amount} currency="INR" />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </DataTableShell>
      </section>

      {/* SECTION 5: Form Controls & Validation */}
      <section className="space-y-4">
        <div>
          <h2 className="text-base font-semibold text-text">
            Form Controls &amp; Validation
          </h2>
          <p className="text-xs text-text-muted">
            Typed Zod schema validation, accessible focus rings, and restrained
            input surfaces
          </p>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          {/* Form Card */}
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Plan Configuration Form</CardTitle>
              <CardDescription className="text-xs">
                Trigger validation errors by submitting empty or invalid values
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Form {...form}>
                <form
                  onSubmit={form.handleSubmit(onSubmit)}
                  className="space-y-4"
                >
                  <FormField
                    control={form.control}
                    name="planName"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Plan Title</FormLabel>
                        <FormControl>
                          <Input
                            placeholder="e.g. Enterprise Tier"
                            {...field}
                          />
                        </FormControl>
                        <FormDescription>
                          Official customer-facing tier name
                        </FormDescription>
                        <FormMessage />
                      </FormItem>
                    )}
                  />

                  <div className="grid gap-4 sm:grid-cols-2">
                    <FormField
                      control={form.control}
                      name="monthlyPrice"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Recurring Price (INR)</FormLabel>
                          <FormControl>
                            <Input type="number" step="100" {...field} />
                          </FormControl>
                          <FormMessage />
                        </FormItem>
                      )}
                    />

                    <FormField
                      control={form.control}
                      name="billingCycle"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Billing Cycle</FormLabel>
                          <Select
                            onValueChange={field.onChange}
                            defaultValue={field.value}
                          >
                            <FormControl>
                              <SelectTrigger>
                                <SelectValue placeholder="Select cycle" />
                              </SelectTrigger>
                            </FormControl>
                            <SelectContent>
                              <SelectItem value="monthly">
                                Monthly Recurring
                              </SelectItem>
                              <SelectItem value="yearly">
                                Yearly (15% discount)
                              </SelectItem>
                            </SelectContent>
                          </Select>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                  </div>

                  <FormField
                    control={form.control}
                    name="autoRenew"
                    render={({ field }) => (
                      <FormItem className="flex flex-row items-center justify-between rounded-md border border-border p-3">
                        <div className="space-y-0.5">
                          <FormLabel className="cursor-pointer">
                            Automatic Renewal
                          </FormLabel>
                          <FormDescription>
                            Charge saved payment method on renewal date
                          </FormDescription>
                        </div>
                        <FormControl>
                          <Switch
                            checked={field.value}
                            onCheckedChange={field.onChange}
                          />
                        </FormControl>
                      </FormItem>
                    )}
                  />

                  <FormField
                    control={form.control}
                    name="notes"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Internal Billing Notes</FormLabel>
                        <FormControl>
                          <Textarea
                            placeholder="Add notes for accounting..."
                            {...field}
                          />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />

                  <div className="flex gap-2 pt-2">
                    <Button type="submit" size="sm">
                      Validate &amp; Submit
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        form.reset({
                          planName: "",
                          monthlyPrice: 0,
                          billingCycle: "monthly",
                          autoRenew: false,
                        })
                      }
                    >
                      Clear to Trigger Errors
                    </Button>
                  </div>
                </form>
              </Form>
            </CardContent>
          </Card>

          {/* Controls Showcase Card */}
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">
                Interactive Elements Showcase
              </CardTitle>
              <CardDescription className="text-xs">
                Buttons, Dialogs, Toast notifications, Tabs, and Date Pickers
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {/* Button Variants */}
              <div className="space-y-2">
                <Label>Button Variants</Label>
                <div className="flex flex-wrap gap-2">
                  <Button variant="default" size="sm">
                    Primary
                  </Button>
                  <Button variant="secondary" size="sm">
                    Secondary
                  </Button>
                  <Button variant="outline" size="sm">
                    Outline
                  </Button>
                  <Button variant="ghost" size="sm">
                    Ghost
                  </Button>
                  <Button variant="danger" size="sm">
                    Danger
                  </Button>
                  <Button variant="link" size="sm">
                    Link
                  </Button>
                  <Button variant="default" size="sm" disabled>
                    Disabled
                  </Button>
                </div>
              </div>

              {/* Toast Triggers */}
              <div className="space-y-2">
                <Label>Sonner Toast Notifications</Label>
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      toast.success("Payment Received", {
                        description:
                          "₹45,200 deposited via Stripe test checkout.",
                      })
                    }
                  >
                    Trigger Success Toast
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      toast.error("Billing Run Failed", {
                        description:
                          "Card was declined with insufficient funds.",
                      })
                    }
                  >
                    Trigger Error Toast
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      toast.info("Renewal Scheduled", {
                        description: "Invoice will generate in 3 days.",
                      })
                    }
                  >
                    Trigger Info Toast
                  </Button>
                </div>
              </div>

              {/* DatePicker & Dialog */}
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label>Date Picker</Label>
                  <DatePicker date={selectedDate} onSelect={setSelectedDate} />
                </div>

                <div className="space-y-2">
                  <Label>Interactive Dialog</Label>
                  <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
                    <DialogTrigger asChild>
                      <Button variant="outline" size="sm" className="w-full">
                        Open Modal Dialog
                      </Button>
                    </DialogTrigger>
                    <DialogContent>
                      <DialogHeader>
                        <DialogTitle>Confirm Contract Cancellation</DialogTitle>
                        <DialogDescription>
                          This will immediately stop automated invoicing for
                          Acme Cybernetics Ltd.
                        </DialogDescription>
                      </DialogHeader>
                      <div className="py-2 text-xs text-text-muted">
                        Are you sure you want to transition this contract from{" "}
                        <StatusBadge type="subscription" status="active" /> to{" "}
                        <StatusBadge type="subscription" status="closed" />?
                      </div>
                      <DialogFooter>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setDialogOpen(false)}
                        >
                          Cancel
                        </Button>
                        <Button
                          variant="danger"
                          size="sm"
                          onClick={() => {
                            setDialogOpen(false);
                            toast.error("Contract closed successfully");
                          }}
                        >
                          Confirm Cancellation
                        </Button>
                      </DialogFooter>
                    </DialogContent>
                  </Dialog>
                </div>
              </div>

              {/* Tabs Component */}
              <div className="space-y-2">
                <Label>Tabs Component</Label>
                <Tabs defaultValue="invoices" className="w-full">
                  <TabsList className="grid w-full grid-cols-3">
                    <TabsTrigger value="invoices">Invoices</TabsTrigger>
                    <TabsTrigger value="discounts">Discounts</TabsTrigger>
                    <TabsTrigger value="taxes">Tax Rules</TabsTrigger>
                  </TabsList>
                  <TabsContent
                    value="invoices"
                    className="p-3 border border-border rounded-md text-xs text-text-muted"
                  >
                    Invoices overview tab panel content.
                  </TabsContent>
                  <TabsContent
                    value="discounts"
                    className="p-3 border border-border rounded-md text-xs text-text-muted"
                  >
                    Coupon and promotional discounts tab panel content.
                  </TabsContent>
                  <TabsContent
                    value="taxes"
                    className="p-3 border border-border rounded-md text-xs text-text-muted"
                  >
                    Tax calculations &amp; compliance tab panel content.
                  </TabsContent>
                </Tabs>
              </div>
            </CardContent>
          </Card>
        </div>
      </section>

      {/* SECTION 6: Skeletons & Empty State */}
      <section className="space-y-4">
        <div>
          <h2 className="text-base font-semibold text-text">
            Skeletons &amp; Empty State
          </h2>
          <p className="text-xs text-text-muted">
            Loading placeholders and null states
          </p>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Loading Skeletons</CardTitle>
              <CardDescription className="text-xs">
                Skeleton placeholders for async data fetching
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Skeleton className="h-6 w-3/4" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-5/6" />
              <div className="flex gap-2 pt-2">
                <Skeleton className="h-9 w-24 rounded-md" />
                <Skeleton className="h-9 w-24 rounded-md" />
              </div>
            </CardContent>
          </Card>

          <EmptyState
            icon={<Sparkles className="h-6 w-6 text-primary" />}
            title="No Active Quotations"
            description="All draft quotes have been accepted or converted into active recurring subscriptions."
            action={
              <Button size="sm">
                <Plus className="mr-1.5 h-3.5 w-3.5" />
                Create New Quotation
              </Button>
            }
          />
        </div>
      </section>
    </div>
  );
}
