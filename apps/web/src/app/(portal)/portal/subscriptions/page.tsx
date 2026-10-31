"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Repeat, Calendar, ArrowRight, AlertCircle } from "lucide-react";

import { fetchApi } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface SubscriptionItem {
  id: string;
  number: string;
  status: string;
  plan_name: string;
  start_date: string;
  expiry_date: string;
  grand_total: string;
  currency: string;
  is_paused?: boolean;
}

interface SubscriptionListResponse {
  items: SubscriptionItem[];
}

export default function PortalSubscriptionsPage() {
  const { data, isLoading, isError } = useQuery<SubscriptionListResponse>({
    queryKey: ["me", "subscriptions"],
    queryFn: () => fetchApi<SubscriptionListResponse>("/api/v1/me/subscriptions"),
  });

  const getStatusBadge = (status: string, isPaused?: boolean) => {
    if (isPaused) {
      return (
        <Badge variant="outline" className="bg-amber-500/10 text-amber-600 border-amber-500/20 text-xs">
          Paused
        </Badge>
      );
    }
    if (status === "active") {
      return (
        <Badge variant="outline" className="bg-emerald-500/10 text-emerald-600 border-emerald-500/20 text-xs">
          Active
        </Badge>
      );
    }
    if (status === "quotation") {
      return (
        <Badge variant="outline" className="bg-blue-500/10 text-blue-600 border-blue-500/20 text-xs">
          Quotation Ready
        </Badge>
      );
    }
    if (status === "closed") {
      return (
        <Badge variant="outline" className="text-text-muted border-border text-xs">
          Closed
        </Badge>
      );
    }
    return (
      <Badge variant="outline" className="border-border text-text-muted text-xs">
        {status}
      </Badge>
    );
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-border pb-5">
        <h1 className="text-2xl font-bold tracking-tight text-text">Subscriptions</h1>
        <p className="text-xs text-text-muted mt-1">
          Review your software licenses, service renewals, and self-service lifecycle settings.
        </p>
      </div>

      <div className="rounded-lg border border-border bg-surface overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow className="border-border">
              <TableHead className="text-xs font-semibold">Subscription #</TableHead>
              <TableHead className="text-xs font-semibold">Plan</TableHead>
              <TableHead className="text-xs font-semibold">Status</TableHead>
              <TableHead className="text-xs font-semibold">Start Date</TableHead>
              <TableHead className="text-xs font-semibold">Expiry Date</TableHead>
              <TableHead className="text-xs font-semibold text-right">Recurring Total</TableHead>
              <TableHead className="w-12"></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading ? (
              Array.from({ length: 4 }).map((_, i) => (
                <TableRow key={i} className="border-border">
                  <TableCell><Skeleton className="h-4 w-28" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-32" /></TableCell>
                  <TableCell><Skeleton className="h-5 w-16 rounded-full" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-20" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-20" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-16 ml-auto" /></TableCell>
                  <TableCell><Skeleton className="h-4 w-6" /></TableCell>
                </TableRow>
              ))
            ) : isError ? (
              <TableRow>
                <TableCell colSpan={7} className="h-28 text-center text-xs text-destructive">
                  <AlertCircle className="h-5 w-5 mx-auto mb-1.5" />
                  Failed to load subscriptions.
                </TableCell>
              </TableRow>
            ) : !data?.items?.length ? (
              <TableRow>
                <TableCell colSpan={7} className="h-32 text-center text-xs text-text-muted">
                  <Repeat className="h-6 w-6 mx-auto mb-2 text-text-muted" />
                  No subscriptions found on your account.
                </TableCell>
              </TableRow>
            ) : (
              data.items.map((sub) => (
                <TableRow key={sub.id} className="border-border hover:bg-surface-elevated/40 text-xs group">
                  <TableCell className="font-mono font-medium text-text">
                    <Link href={`/portal/subscriptions/${sub.id}`} className="hover:text-primary hover:underline">
                      {sub.number}
                    </Link>
                  </TableCell>
                  <TableCell className="font-medium text-text">{sub.plan_name}</TableCell>
                  <TableCell>{getStatusBadge(sub.status, sub.is_paused)}</TableCell>
                  <TableCell className="text-text-muted">{sub.start_date}</TableCell>
                  <TableCell className="text-text-muted">{sub.expiry_date}</TableCell>
                  <TableCell className="text-right font-semibold text-text">
                    ₹{sub.grand_total}
                  </TableCell>
                  <TableCell className="text-right">
                    <Button asChild variant="ghost" size="sm" className="h-7 w-7 p-0 opacity-0 group-hover:opacity-100 transition-opacity">
                      <Link href={`/portal/subscriptions/${sub.id}`}>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </Button>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
