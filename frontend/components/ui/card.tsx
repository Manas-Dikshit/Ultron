/* Ultron - Card Component */
import React from "react";

export const Card = ({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) => {
  return (
    <div
      className={`rounded-lg border border-gray-700 bg-gray-900 p-6 ${className || ""}`}
    >
      {children}
    </div>
  );
};

export type { CardProps } from "./types";