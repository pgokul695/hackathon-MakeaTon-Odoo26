"use client";

import { useTheme } from "next-themes";
import { Toaster as Sonner, ToasterProps } from "sonner";

export function Toaster({ ...props }: ToasterProps) {
  const { theme = "system" } = useTheme();

  return (
    <Sonner
      theme={theme as ToasterProps["theme"]}
      className="toaster group"
      toastOptions={{
        classNames: {
          toast:
            "group toast group-[.toaster]:bg-surface group-[.toaster]:text-text group-[.toaster]:border-border group-[.toaster]:shadow-lg group-[.toaster]:rounded-md font-sans text-sm",
          description: "group-[.toast]:text-text-muted",
          actionButton:
            "group-[.toast]:bg-primary group-[.toast]:text-primary-foreground group-[.toast]:rounded-md",
          cancelButton:
            "group-[.toast]:bg-surface-raised group-[.toast]:text-text-muted group-[.toast]:rounded-md",
          success: "group-[.toaster]:border-success-border",
          error: "group-[.toaster]:border-danger-border",
          warning: "group-[.toaster]:border-warning-border",
          info: "group-[.toaster]:border-info-border",
        },
      }}
      {...props}
    />
  );
}
