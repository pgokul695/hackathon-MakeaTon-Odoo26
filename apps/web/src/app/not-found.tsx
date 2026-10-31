import Link from "next/link";
import { ArrowLeft, FileQuestion } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center p-6 text-center bg-background text-text">
      <div className="flex h-14 w-14 items-center justify-center rounded-full bg-surface-raised border border-border text-text-muted mb-4">
        <FileQuestion className="h-7 w-7 text-primary" />
      </div>
      <h1 className="text-2xl font-bold tracking-tight text-text">
        404 - Page Not Found
      </h1>
      <p className="mt-2 max-w-sm text-xs text-text-muted leading-relaxed">
        The requested resource or page does not exist or has been relocated.
      </p>
      <div className="mt-6">
        <Button asChild variant="outline" size="sm">
          <Link href="/dashboard">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Return to Dashboard
          </Link>
        </Button>
      </div>
    </div>
  );
}
