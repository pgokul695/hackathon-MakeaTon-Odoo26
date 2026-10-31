import * as React from "react";
import Link from "next/link";
import { ArrowRight, Clock } from "lucide-react";
import { PageHeader } from "@/components/app/page-header";
import { EmptyState } from "@/components/app/empty-state";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

interface ComingSoonPlaceholderProps {
  title: string;
  description: string;
  phase: string;
  details: string;
}

export function ComingSoonPlaceholder({
  title,
  description,
  phase,
  details,
}: ComingSoonPlaceholderProps) {
  return (
    <div className="space-y-6">
      <PageHeader
        title={title}
        description={description}
        badge={<Badge variant="secondary">{phase}</Badge>}
        actions={
          <Button asChild variant="outline" size="sm">
            <Link href="/design">
              <span>View Design System</span>
              <ArrowRight className="ml-2 h-3.5 w-3.5" />
            </Link>
          </Button>
        }
      />

      <EmptyState
        icon={<Clock className="h-6 w-6 text-primary" />}
        title={`${title} Module`}
        description={details}
        action={
          <Button asChild size="sm">
            <Link href="/dashboard">Return to Dashboard</Link>
          </Button>
        }
      />
    </div>
  );
}
