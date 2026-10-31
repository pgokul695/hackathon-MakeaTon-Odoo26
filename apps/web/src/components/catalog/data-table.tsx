"use client";

import * as React from "react";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import {
  ChevronLeft,
  ChevronRight,
  Search,
  X,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  Filter,
} from "lucide-react";
import { cn } from "@/lib/utils";

export interface DataTableColumn<T> {
  id: string;
  header: React.ReactNode;
  cell: (item: T) => React.ReactNode;
  sortable?: boolean;
  className?: string;
}

export interface DataTableFilterOption {
  label: string;
  value: string;
}

export interface DataTableFilter {
  id: string;
  label: string;
  options: DataTableFilterOption[];
  selectedValue?: string;
  onSelect: (value: string | undefined) => void;
}

interface DataTableProps<T> {
  columns: DataTableColumn<T>[];
  data: T[];
  isLoading?: boolean;
  searchQuery?: string;
  onSearchChange?: (q: string) => void;
  searchPlaceholder?: string;
  filters?: DataTableFilter[];
  // Keyset pagination props
  nextCursor?: string | null;
  hasMore?: boolean;
  onNextPage?: () => void;
  onPrevPage?: () => void;
  canPrevPage?: boolean;
  pageNumber?: number;
  // Sort
  sortBy?: string;
  sortDesc?: boolean;
  onSortChange?: (columnId: string) => void;
  // Empty State
  emptyTitle?: string;
  emptyDescription?: string;
  emptyAction?: React.ReactNode;
  headerAction?: React.ReactNode;
}

export function DataTable<T extends { id: string }>({
  columns,
  data,
  isLoading = false,
  searchQuery = "",
  onSearchChange,
  searchPlaceholder = "Search catalog items...",
  filters = [],
  nextCursor,
  hasMore = false,
  onNextPage,
  onPrevPage,
  canPrevPage = false,
  pageNumber = 1,
  sortBy,
  sortDesc,
  onSortChange,
  emptyTitle = "No items found",
  emptyDescription = "Try adjusting your search query or filter options.",
  emptyAction,
  headerAction,
}: DataTableProps<T>) {
  const [localSearch, setLocalSearch] = React.useState(searchQuery);

  // Debounce search by 300ms
  React.useEffect(() => {
    const timer = setTimeout(() => {
      if (onSearchChange && localSearch !== searchQuery) {
        onSearchChange(localSearch);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [localSearch, onSearchChange, searchQuery]);

  // Active filter chips
  const activeChips = filters
    .filter(
      (f) =>
        f.selectedValue !== undefined &&
        f.selectedValue !== "" &&
        f.selectedValue !== "all",
    )
    .map((f) => {
      const opt = f.options.find((o) => o.value === f.selectedValue);
      return {
        id: f.id,
        label: f.label,
        valueLabel: opt?.label || f.selectedValue,
        onRemove: () => f.onSelect(undefined),
      };
    });

  return (
    <div className="space-y-4">
      {/* Top Toolbar: Search + Filters + Header Action */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
        <div className="flex flex-1 flex-wrap items-center gap-2">
          {onSearchChange && (
            <div className="relative w-full sm:w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-text-muted" />
              <Input
                type="text"
                placeholder={searchPlaceholder}
                value={localSearch}
                onChange={(e) => setLocalSearch(e.target.value)}
                className="pl-8 text-xs h-9 bg-surface"
              />
              {localSearch && (
                <button
                  type="button"
                  onClick={() => {
                    setLocalSearch("");
                    onSearchChange("");
                  }}
                  className="absolute right-2.5 top-2.5 text-text-muted hover:text-text"
                  aria-label="Clear search"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>
          )}

          {/* Filters */}
          {filters.map((filter) => (
            <div key={filter.id} className="relative">
              <select
                value={filter.selectedValue || ""}
                onChange={(e) => filter.onSelect(e.target.value || undefined)}
                className="h-9 text-xs rounded-md border border-border bg-surface px-3 py-1 font-medium text-text hover:bg-surface-raised focus:outline-none focus:ring-1 focus:ring-primary cursor-pointer"
                aria-label={filter.label}
              >
                <option value="">{filter.label}: All</option>
                {filter.options.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          ))}
        </div>

        {headerAction && <div className="shrink-0">{headerAction}</div>}
      </div>

      {/* Active Filter Chips */}
      {activeChips.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 pt-1">
          <span className="text-[11px] font-medium text-text-muted mr-1 flex items-center gap-1">
            <Filter className="h-3 w-3" /> Filters:
          </span>
          {activeChips.map((chip) => (
            <Badge
              key={chip.id}
              variant="outline"
              className="text-[11px] px-2 py-0.5 bg-surface gap-1.5 font-normal border-border hover:bg-muted"
            >
              <span className="text-text-muted">{chip.label}:</span>
              <span className="font-semibold text-text">{chip.valueLabel}</span>
              <button
                type="button"
                onClick={chip.onRemove}
                className="hover:text-[var(--danger)] focus:outline-none ml-0.5"
                aria-label={`Remove filter ${chip.label}`}
              >
                <X className="h-3 w-3" />
              </button>
            </Badge>
          ))}
          <Button
            variant="ghost"
            size="sm"
            onClick={() => filters.forEach((f) => f.onSelect(undefined))}
            className="h-6 px-2 text-[11px] text-text-muted hover:text-text"
          >
            Clear all
          </Button>
        </div>
      )}

      {/* Table Container */}
      <div className="rounded-lg border border-border bg-surface shadow-sm overflow-hidden">
        <Table>
          <TableHeader className="bg-muted/40">
            <TableRow className="hover:bg-transparent">
              {columns.map((col) => {
                const isSorted = sortBy === col.id;
                return (
                  <TableHead
                    key={col.id}
                    className={cn(
                      "text-xs font-semibold text-text py-3 select-none",
                      col.className,
                    )}
                  >
                    {col.sortable && onSortChange ? (
                      <button
                        type="button"
                        onClick={() => onSortChange(col.id)}
                        className="flex items-center gap-1.5 hover:text-primary transition-colors focus:outline-none"
                      >
                        {col.header}
                        {isSorted ? (
                          sortDesc ? (
                            <ArrowDown className="h-3.5 w-3.5 text-primary" />
                          ) : (
                            <ArrowUp className="h-3.5 w-3.5 text-primary" />
                          )
                        ) : (
                          <ArrowUpDown className="h-3.5 w-3.5 text-text-muted/60" />
                        )}
                      </button>
                    ) : (
                      col.header
                    )}
                  </TableHead>
                );
              })}
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading ? (
              // Loading Skeleton Rows
              Array.from({ length: 5 }).map((_, rIdx) => (
                <TableRow key={`skeleton-row-${rIdx}`}>
                  {columns.map((col, cIdx) => (
                    <TableCell
                      key={`skeleton-cell-${rIdx}-${cIdx}`}
                      className="py-3"
                    >
                      <Skeleton className="h-4 w-full max-w-[120px]" />
                    </TableCell>
                  ))}
                </TableRow>
              ))
            ) : data.length === 0 ? (
              // Empty State Row
              <TableRow>
                <TableCell
                  colSpan={columns.length}
                  className="h-56 text-center"
                >
                  <div className="flex flex-col items-center justify-center space-y-2.5 max-w-sm mx-auto">
                    <p className="text-sm font-semibold text-text">
                      {emptyTitle}
                    </p>
                    <p className="text-xs text-text-muted">
                      {emptyDescription}
                    </p>
                    {emptyAction && <div className="pt-2">{emptyAction}</div>}
                  </div>
                </TableCell>
              </TableRow>
            ) : (
              // Data Rows
              data.map((item) => (
                <TableRow
                  key={item.id}
                  className="hover:bg-surface-raised/80 transition-colors border-b border-border/60"
                >
                  {columns.map((col) => (
                    <TableCell
                      key={`${item.id}-${col.id}`}
                      className={cn("text-xs py-3", col.className)}
                    >
                      {col.cell(item)}
                    </TableCell>
                  ))}
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>

      {/* Keyset Pagination Bar */}
      <div className="flex items-center justify-between text-xs text-text-muted px-1">
        <div>
          Showing page{" "}
          <span className="font-semibold text-text">{pageNumber}</span>
          {data.length > 0 &&
            ` (${data.length} item${data.length === 1 ? "" : "s"})`}
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={onPrevPage}
            disabled={!canPrevPage || isLoading}
            className="h-8 px-2.5 text-xs gap-1"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={onNextPage}
            disabled={!hasMore || !nextCursor || isLoading}
            className="h-8 px-2.5 text-xs gap-1"
          >
            Next
            <ChevronRight className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>
    </div>
  );
}
