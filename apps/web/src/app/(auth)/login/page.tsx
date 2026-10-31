import Link from "next/link";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";

export default function LoginPage() {
  return (
    <Card className="shadow-md">
      <CardHeader className="space-y-1">
        <div className="flex items-center justify-between">
          <CardTitle className="text-lg">Staff Workspace Sign In</CardTitle>
          <Badge variant="secondary">Phase 1 Auth</Badge>
        </div>
        <CardDescription className="text-xs">
          Enter your staff credentials to access the workspace.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="email">Work Email</Label>
          <Input
            id="email"
            type="email"
            placeholder="staff@brightloop.io"
            defaultValue="admin@brightloop.software"
            readOnly
          />
        </div>
        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <Label htmlFor="password">Password</Label>
            <span className="text-[11px] text-text-muted">Phase 1 Feature</span>
          </div>
          <Input
            id="password"
            type="password"
            defaultValue="••••••••••••"
            readOnly
          />
        </div>
        <Button asChild className="w-full">
          <Link href="/dashboard">Enter Workspace (Demo Bypass)</Link>
        </Button>
      </CardContent>
      <CardFooter className="flex justify-center border-t border-border pt-4">
        <p className="text-xs text-text-muted">
          Auth, RBAC, and invite verification will be activated in Phase 1.
        </p>
      </CardFooter>
    </Card>
  );
}
