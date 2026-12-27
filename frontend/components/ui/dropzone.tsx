/* Ultron - File Upload Dropzone Component */
import React, { useState } from "react";

export const FileUploadDropzone = ({
  onFileSelect,
  acceptedTypes,
  children,
}: {
  onFileSelect: (file: File) => void;
  acceptedTypes?: string[];
  children: React.ReactNode;
}) => {
  const [dragover, setDragover] = useState(false);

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
      <div className="flex flex-col items-center gap-2">
        {children}
        <svg
          className="w-10 h-10 opacity-50 mx-auto"
          viewBox="0 0 24 24"
          fill="currentColor"
        >
          <path d="M17 2H3c-1 0-2 1-2 2v18l20-10 20 10v-18c0-1-1-2-2-2zm3 16c-2.2 0-4 1.8-4 4v2h16v-2c0-2-1.8-4-4-4zm0-4v2H5v-2h16zm-7-9c-2.2 0-4 1.8-4 4v2h10v-2c0-2-1.8-4-4-4zM3 7v2h2V7H3zm4 0v2h2V7H7zm4 0v2h4V7h-6zm13.5 7l1.9 3L17 16l-5 10L5 18l5 4 6.1-3.8L23 16l-4-10z" />
        </svg>
        <span>Drag & Drop EEG File</span>
        <span className="text-xs text-gray-500">EDF, BDF, CSV supported</span>
      </div>
    </div>
  );
};

export type { FileUploadDropzoneProps } from "./types";