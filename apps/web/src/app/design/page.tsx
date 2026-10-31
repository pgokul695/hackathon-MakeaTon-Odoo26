import { notFound } from "next/navigation";
import { DesignPreviewClient } from "./design-preview-client";

export const metadata = {
  title: "Design System & Component Showcase",
  description:
    "Dev-only interactive preview of Brightloop tokens, components, and charts.",
};

export default function DesignPage() {
  // Spec requirement: Dev-only route (404 in production)
  if (process.env.NODE_ENV === "production") {
    notFound();
  }

  return <DesignPreviewClient />;
}
