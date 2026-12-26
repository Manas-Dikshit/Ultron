/* Ultron - UI Component Library (continued) */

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

export const AnalysisCard = ({
  title,
  icon,
  children,
  onClick,
}: {
  title: string;
  icon: React.ReactNode;
  children: React.ReactNode;
  onClick?: () => void;
}) => {
  return (
    <div className="card p-6 cursor-pointer hover:bg-gray-700 transition-colors" onClick={onClick}>
      <div className="flex items-start gap-3">
        <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0" style={{ background: "var(--primary-surface)", color: "var(--primary)" }}>
          {icon}
        </div>
        <div>
          <h3 className="font-medium mb-1">{title}</h3>
          {children}
        </div>
      </div>
    </div>
  );
};

export const ModuleToggle = ({
  activeModules,
  onToggle,
}: {
  activeModules: Set<string>;
  onToggle: (module: string) => void;
}) => {
  const modules = ["frequency", "connectivity", "statistics", "time-freq", "brain-map"];
  const moduleData = {
    frequency: { icon: "Zap", label: "Frequency" },
    connectivity: { icon: "Brain", label: "Connectivity" },
    statistics: { icon: "BarChart2", label: "Statistics" },
    "time-freq": { icon: "Microscope", label: "Time-Freq" },
    "brain-map": { icon: "Palette", label: "Brain Map" },
  };

  return (
    <div className="grid grid-cols-2 gap-2 mb-4">
      {modules.map((mod) => {
        const data = moduleData[mod];
        const isActive = activeModules.has(mod);
        return (
          <button
            key={mod}
            className={`w-full rounded-lg px-3 py-2 text-sm font-medium transition-colors ${isActive ? "bg-primary text-white" : "text-gray-300 hover:bg-gray-700"} ${isActive ? "shadow-lg" : ""}`}
            onClick={() => onToggle(mod)}
          >
            <data.icon>{data.label}</data.icon>
          </button>
        );
      })}
    </div>
  );
};

export const RecordingMetadataDisplay = ({
  metadata,
}: {
  metadata: any;
}) => {
  if (!metadata) {
    return <p className="text-muted-400">No recording loaded</p>;
  }

  return (
    <div className="grid grid-cols-2 gap-4 text-sm">
      <div>
        <span className="text-gray-400 text-xs">Channels</span>
        <p className="font-medium"">{metadata.n_channels || 0}</p>
      </div>
      <div>
        <span className="text-gray-400 text-xs">Sampling Rate</span>
        <p className="font-medium">{metadata.sampling_frequency || 0} Hz</p>
      </div>
      <div>
        <span className="text-gray-400 text-xs">Duration</span>
        <p className="font-medium">{metadata.recording_duration ? `${metadata.recording_duration.toFixed(1)} s` : "0 s"}</p>
      </div>
      <div>
        <span className="text-gray-400 text-xs">Format</span>
        <p className="font-medium">{metadata.file_origin?.split(".").pop() || "Unknown"}</p>
      </div>
    </div>
  );
};