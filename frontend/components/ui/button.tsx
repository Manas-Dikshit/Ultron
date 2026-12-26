/* Ultron - UI Component Library */
import React from "react";
import { LuFileText, LuZap, LuBrain, LuLayout, LuMicroscope, LuPalette, LuSettings, LuShield } from "lucide-react";

export const Button = ({
  children,
  variant = "primary",
  size = "md",
  className,
  ...props
}: {
  children: React.ReactNode;
  variant?: "primary" | "secondary" | "ghost";
  size?: "sm" | "md" | "lg";
  className?: string;
}) => {
  const baseClasses = "inline-flex items-center justify-center rounded-lg font-medium transition-colors focus-outline-none";
  const variantClasses = {
    primary: "bg-primary text-white hover:bg-primary/90",
    secondary: "bg-gray-700 text-white hover:bg-gray-600",
    ghost: "text-primary hover:bg-primary/10";
  };
  const sizeClasses = {
    sm: "py-1.5 px-3 text-sm",
    md: "py-2 px-4",
    lg: "py-3 px-6 text-lg";
  };

  return (
    <button
      className={`${baseClasses} ${variantClasses[variant]} ${sizeClasses[size]} ${className || ""}`}
      {...props}
    />
  );
};

export const Card = ({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) => {
  return (
    <div
      className={`card border border-gray-700 rounded-lg p-6 ${className || ""}`}
    >
      {children}
    </div>
  );
};

export const Tab = ({
  children,
  active,
  onClick,
  className,
}: {
  children: React.ReactNode;
  active: boolean;
  onClick: () => void;
  className?: string;
}) => {
  return (
    <div
      className={`tab ${active ? "active" : ""} ${className || ""} cursor-pointer`}
      onClick={onClick}
    >
      {children}
    </div>
  );
};

export const SectionHeader = ({
  title,
  subtitle,
}: {
  title: string;
  subtitle?: string;
}) => {
  return (
    <div className="mb-6">
      <h2 className="text-xl font-bold mb-2">{title}</h2>
      {subtitle && <p className="text-muted-400 text-sm">{subtitle}</p>}
    </div>
  );
};

export const FileUploadDropzone = ({
  onFileSelect,
  acceptedTypes,
  children,
}: {
  onFileSelect: (file: File) => void;
  acceptedTypes?: string[];
  children: React.ReactNode;
}) => {
  const [dragover, setDragover] = React.useState(false);

  return (
    <div
      className={`border-2 border-dashed rounded-lg p-12 text-center cursor-pointer transition-colors ${dragover ? "bg-primary/5 border-primary" : "border-gray-600 hover:bg-gray-700 hover:text-primary"}`}
      onDragEnter={(e) => {
        e.preventDefault();
        setDragover(true);
      }}
      onDragLeave={(e) => {
        e.preventDefault();
        setDragover(false);
      }}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault();
        setDragover(false);
        const file = e.dataTransfer?.files?.[0];
        if (file && acceptedTypes.some((t) => file.name.endsWith(t))) {
          onFileSelect(file);
        }
      }}
    >
      {children}
    </div>
  );
};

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

export const ChannelInfo = ({
  name,
  channelType = "EEG",
  units = "µV",
}: {
  name: string;
  channelType?: string;
  units?: string;
}) => {
  return (
    <div className="flex items-center gap-2">
      <span className="w-3 h-3 rounded-full" style={{ background: "#5B8CFF" }} />
      <span className="text-sm text-muted-400">{name}</span>
      <span className="ml-auto text-xs text-gray-400">{channelType}</span>
      <span className="ml-2 text-xs text-gray-400">{units}</span>
    </div>
  );
};