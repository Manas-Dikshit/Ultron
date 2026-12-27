/* Ultron - Status Badge Component */
import React from "react";

export const StatusBadge = ({
  status,
  className,
}: {
  status: "uploaded" | "analyzing" | "completed" | "failed";
  className?: string;
}) => {
  const statusClasses = {
    uploaded: "bg-gray-700 text-gray-300",
    analyzing: "bg-primary/20 text-primary",
    completed: "bg-positive/20 text-positive",
    failed: "bg-critical/20 text-critical",
  };
  return (
    <span className={`inline-flex items-center rounded px-2 py-1 text-xs ${statusClasses[status] || ""} ${className || ""}`}>
      {status}
    </span>
  );
};

export type { StatusBadgeProps } from "./types";