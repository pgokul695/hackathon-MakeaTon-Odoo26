"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/providers/auth-provider";
import {
  QuotationTemplateItem,
  fetchQuotationTemplates,
  duplicateQuotationTemplate,
  archiveQuotationTemplate,
  restoreQuotationTemplate,
  fetchCatalogLookups,
} from "@/lib/catalog-api";
import { DataTable, DataTableColumn } from "@/components/catalog/data-table";
import { StateBadge } from "@/components/catalog/state-badge";
import { ArchiveConfirmDialog } from "@/components/catalog/archive-confirm-dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Plus, MoreHorizontal, FileText, Copy } from "lucide-react";
import { toast } from "sonner";

export default function QuotationTemplatesPage() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("template:write");
  const router = useRouter();

  // Filters & Search
  const [searchQuery, setSearchQuery] = React.useState("");
  const [activeFilter, setActiveFilter] = React.useState<string | undefined>(undefined);

  // Pagination
  const [cursor, setCursor] = React.useState<string | null>(null);
  const [cursorStack, setCursorStack] = React.useState<string[]>([]);

  // Keyset query with TanStack Query
  const {
    data: templatesData,
    isLoading,
    refetch,
  } = useQuery({
    queryKey: ["quotation-templates", cursor, searchQuery, activeFilter],
    queryFn: () =>
      fetchQuotationTemplates({
        cursor,
        limit: 25,
        q: searchQuery || undefined,
        is_active:
          activeFilter === undefined ? undefined : activeFilter === "true",
      }),
  });

  const templates = templatesData?.items ?? [];
  const nextCursor = templatesData?.next_cursor ?? null;
  const hasMore = templatesData?.has_more ?? false;

  // Lookups for Plan names
  const { data: lookups } = useQuery({
    queryKey: ["catalog", "lookups"],
    queryFn: fetchCatalogLookups,
  });

  // Archive Confirm
  const [confirmItem, setConfirmItem] = React.useState<{
    template: QuotationTemplateItem;
    isRestore: boolean;
  } | null>(null);
  const [confirmLoading, setConfirmLoading] = React.useState(false);

  const handleNextPage = () => {
    if (nextCursor) {
      setCursorStack((prev) => [...prev, cursor || ""]);
      setCursor(nextCursor);
    }
  };

  const handlePrevPage = () => {
    if (cursorStack.length > 0) {
      const prev = cursorStack[cursorStack.length - 1];
      setCursorStack((p) => p.slice(0, -1));
      setCursor(prev || null);
    }
  };

  const handleDuplicate = async (tmpl: QuotationTemplateItem) => {
    try {
      const dup = await duplicateQuotationTemplate(tmpl.id);
      toast.success(`Template duplicated as "${dup.name}".`);
      router.push(`/quotation-templates/${dup.id}`);
    } catch (err) {
      toast.error(
        "Failed to duplicate template: " +
          (err instanceof Error ? err.message : "Unknown error"),
      );
    }
  };

  const handleConfirmAction = async () => {
    if (!confirmItem) return;
    setConfirmLoading(true);
    try {
      if (confirmItem.isRestore) {
        await restoreQuotationTemplate(confirmItem.template.id);
        toast.success(`Template "${confirmItem.template.name}" restored.`);
      } else {
        await archiveQuotationTemplate(confirmItem.template.id);
        toast.success(`Template "${confirmItem.template.name}" archived.`);
      }
      setConfirmItem(null);
      refetch();
    } finally {
      setConfirmLoading(false);
    }
  };

  const columns: DataTableColumn<QuotationTemplateItem>[] = [
    {
      id: "name",
      header: "Template Name",
      cell: (t) => (
        <div>
          <Link
            href={`/quotation-templates/${t.id}`}
            className="font-semibold text-text hover:text-primary transition-colors flex items-center gap-1.5"
          >
            {t.name}
          </Link>
          {t.description && (
            <div className="text-[11px] text-text-muted line-clamp-1">
              {t.description}
            </div>
          )}
        </div>
      ),
    },
    {
      id: "plan",
      header: "Associated Plan",
      cell: (t) => {
        const plan = lookups?.active_plans.find((p) => p.id === t.plan_id);
        return (
          <div className="space-y-0.5">
            <span className="font-medium text-text text-xs">
              {plan ? (
                plan.name
              ) : (
                <span className="font-mono text-[11px]">
                  {t.plan_id.slice(0, 8)}...
                </span>
              )}
            </span>
            {plan && (
              <span className="text-[11px] text-text-muted block">
                {plan.billing_period} • Min {plan.min_quantity} qty
              </span>
            )}
          </div>
        );
      },
    },
    {
      id: "validity",
      header: "Validity",
      cell: (t) => (
        <span className="font-mono text-text text-xs">
          {t.validity_days} days
        </span>
      ),
    },
    {
      id: "lines",
      header: "Items",
      cell: (t) => (
        <Badge variant="secondary" className="font-mono text-[11px]">
          {t.lines?.length || 0} line{t.lines?.length === 1 ? "" : "s"}
        </Badge>
      ),
    },
    {
      id: "status",
      header: "Status",
      cell: (t) => <StateBadge state={t.is_active ? "active" : "archived"} />,
    },
    {
      id: "actions",
      header: "",
      className: "w-10 text-right",
      cell: (t) => (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8 text-text-muted hover:text-text"
            >
              <MoreHorizontal className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem asChild>
              <Link href={`/quotation-templates/${t.id}`}>
                {canWrite ? "Edit template" : "View template"}
              </Link>
            </DropdownMenuItem>
            {canWrite && (
              <DropdownMenuItem onClick={() => handleDuplicate(t)}>
                <Copy className="h-4 w-4 mr-2" /> Duplicate template
              </DropdownMenuItem>
            )}
            {canWrite && (
              <>
                {t.is_active ? (
                  <DropdownMenuItem
                    onClick={() =>
                      setConfirmItem({ template: t, isRestore: false })
                    }
                    className="text-[var(--danger)] focus:text-[var(--danger)]"
                  >
                    Archive template
                  </DropdownMenuItem>
                ) : (
                  <DropdownMenuItem
                    onClick={() =>
                      setConfirmItem({ template: t, isRestore: true })
                    }
                    className="text-[var(--success)] focus:text-[var(--success)]"
                  >
                    Restore template
                  </DropdownMenuItem>
                )}
              </>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      ),
    },
  ];

  return (
    <div className="space-y-6 p-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text flex items-center gap-2">
            <FileText className="h-5 w-5 text-primary" /> Quotation Templates
          </h1>
          <p className="text-xs text-text-muted mt-0.5">
            Standardized line item bundles, default plans, and live pricing
            breakdowns.
          </p>
        </div>

        {canWrite && (
          <Button asChild size="sm" className="gap-1.5 shadow-sm">
            <Link href="/quotation-templates/new">
              <Plus className="h-4 w-4" /> Create Template
            </Link>
          </Button>
        )}
      </div>

      <DataTable
        columns={columns}
        data={templates}
        isLoading={isLoading}
        searchQuery={searchQuery}
        onSearchChange={(q) => {
          setSearchQuery(q);
          setCursor(null);
          setCursorStack([]);
        }}
        searchPlaceholder="Search quotation templates..."
        filters={[
          {
            id: "status",
            label: "Status",
            options: [
              { label: "Active", value: "true" },
              { label: "Archived", value: "false" },
            ],
            selectedValue: activeFilter,
            onSelect: (val) => {
              setActiveFilter(val);
              setCursor(null);
              setCursorStack([]);
            },
          },
        ]}
        nextCursor={nextCursor}
        hasMore={hasMore}
        onNextPage={handleNextPage}
        onPrevPage={handlePrevPage}
        canPrevPage={cursorStack.length > 0}
        pageNumber={cursorStack.length + 1}
        emptyTitle="No quotation templates found"
        emptyDescription="Create standard quotation templates to streamline client proposals."
        emptyAction={
          canWrite ? (
            <Button asChild size="sm" className="gap-1.5 mt-2">
              <Link href="/quotation-templates/new">
                <Plus className="h-4 w-4" /> Add Template
              </Link>
            </Button>
          ) : null
        }
      />

      {/* Archive / Restore Confirmation Dialog */}
      {confirmItem && (
        <ArchiveConfirmDialog
          open={Boolean(confirmItem)}
          onOpenChange={(open) => !open && setConfirmItem(null)}
          title={
            confirmItem.isRestore
              ? `Restore Template: ${confirmItem.template.name}`
              : `Archive Template: ${confirmItem.template.name}`
          }
          description={
            confirmItem.isRestore
              ? "This quotation template will be reactivated and will become available for new customer proposals."
              : "This quotation template will be archived and hidden from new proposal workflows."
          }
          confirmLabel={
            confirmItem.isRestore ? "Restore Template" : "Archive Template"
          }
          isRestore={confirmItem.isRestore}
          isLoading={confirmLoading}
          onConfirm={handleConfirmAction}
        />
      )}
    </div>
  );
}
