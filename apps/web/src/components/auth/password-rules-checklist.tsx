"use client";

import React from "react";
import { Check } from "lucide-react";
import { checkPasswordRules } from "@/lib/password-policy";
import { cn } from "@/lib/utils";

interface PasswordRulesChecklistProps {
  password: string;
  className?: string;
}

export function PasswordRulesChecklist({
  password,
  className,
}: PasswordRulesChecklistProps) {
  const rules = checkPasswordRules(password);

  return (
    <div
      className={cn(
        "rounded-md border border-border bg-card p-3 text-xs shadow-xs space-y-1.5",
        className,
      )}
    >
      <div className="font-medium text-text-muted mb-1">
        Password requirements:
      </div>
      <ul className="space-y-1">
        {rules.map((rule) => (
          <li
            key={rule.id}
            className={cn(
              "flex items-center gap-2 transition-colors duration-150",
              rule.satisfied ? "text-success font-medium" : "text-text-muted",
            )}
          >
            {rule.satisfied ? (
              <Check className="h-3.5 w-3.5 text-success shrink-0" />
            ) : (
              <div className="h-1.5 w-1.5 rounded-full bg-border mx-1 shrink-0" />
            )}
            <span>{rule.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
