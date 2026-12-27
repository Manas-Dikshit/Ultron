/* Ultron - Select Component */
import React from "react";

export const Select = ({
  label,
  options,
  value,
  onChange,
  placeholder,
  disabled,
  ...props
}: {
  label: string;
  options: { value: any; label: string }[];
  value?: any;
  onChange?: (value: any) => void;
  placeholder?: string;
  disabled?: boolean;
}) => {
  return (
    <div className="mb-4">
      <label className="block text-sm font-medium mb-1">{label}</label>
      <select
        value={value as any}
        onChange={(e) => onChange?.(e.target.value)}
        disabled={disabled}
        className="w-full rounded-lg border border-gray-600 bg-gray-900 text-white py-2 px-3 focus:outline-none focus:border-primary"
      >
        <option value="" disabled>{placeholder || "Select..."}</option>
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </div>
  );
};

export type { SelectProps } from "./types";