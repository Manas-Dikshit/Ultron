/* Ultron - Input Component */
import React from "react";

export const Input = ({
  label,
  type = "text",
  value,
  onChange,
  disabled,
  placeholder,
  ...props
}: {
  label: string;
  type?: "text" | "number" | "select";
  value?: any;
  onChange?: (value: any) => void;
  disabled?: boolean;
  placeholder?: string;
}) => {
  return (
    <div className="mb-4">
      <label className="block text-sm font-medium mb-1">{label}</label>
      <input
        type={type}
        value={value as string}
        onChange={(e) => onChange?.(e.target.value)}
        disabled={disabled}
        placeholder={placeholder}
        className="w-full rounded-lg border border-gray-600 bg-gray-900 text-white placeholder-gray-500 py-2 px-3 focus:outline-none focus:border-primary"
      />
    </div>
  );
};

export type { InputProps } from "./types";