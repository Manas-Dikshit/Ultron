/* Ultron - Landing Page with Upload Flow */
import React, { useState } from "react";
import {
  Heartbeat,
  Brain,
  Upload,
  Search,
  Clipboard,
  FileText,
  Printer,
  Shield,
  Settings,
  Layout,
  Microscope,
  Palette,
  Mic,
  FolderOpen,
  Send,
  Zap,
  Lightning,
} from "lucide-react";

export default function HomePage() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const handleFileSelect = (file: File) => {
    setSelectedFile(file);
    setUploading(true);

    const formData = new FormData();
    formData.append("file", file);
    formData.append("session_id", "default");

    fetch("/api/v1/recordings", {
      method: "POST",
      body: formData,
    })
      .then((res) => res.json())
      .then((data) => {
        setUploading(false);
        if (data.message) {
          // Successfully uploaded, navigate to analysis
          window.location.href = "/analysis";
        } else {
          alert(data.detail || "Upload failed");
        }
      })
      .catch((err) => {
        setUploading(false);
        console.error("Upload failed:", err);
        alert("Upload failed. Please try again.");
      });
  };

  return (
    <main className="min-h-screen p-8 md:p-12 relative">
      {/* Decorative abstract brain waveform */}
      <div className="absolute top-0 right-0 opacity-5">
        <svg
          className="w-64 h-64 -rotate-6 opacity-20"
          viewBox="0 0 100 100"
          fill="none"
        >
          <path
            d="M50 10 C30 20 20 40 30 50 C20 60 30 80 50 90 C70 80 80 60 70 50 C80 40 70 20 50 10 Z"
            stroke="var(--primary)"
            strokeWidth="1"
            fill="var(--primary)"
          />
        </svg>
      </div>

      <div className="max-w-6xl mx-auto text-center">
        <div className="inline-block mb-6">
          <h1 className="text-5xl md:text-6xl font-bold tracking-tight">
            Ultron
          </h1>
          <p className="text-xl md:text-2xl text-muted-600 mt-2">
            Decode the electrical language of the brain.
          </p>
        </div>

        {/* Hero visual - sample EEG waveform placeholder */}
        <div className="relative mt-8 md:mt-12 h-64 md:h-96 rounded-lg overflow-hidden bg-gray-800">
          <svg
            className="w-full h-full"
            viewBox="0 0 800 200"
            fill="none"
            stroke="var(--primary)"
            strokeWidth="2"
          >
            <path
              d="M0 100 Q200 50,400 90 Q600 30,800 70"
              strokeWidth={2}
            />
          </svg>
          <div className="absolute bottom-2 left-2 text-sm text-muted-400">
            Sample EEG recording (8 channels, 256 Hz)
          </div>
        </div>

        {/* Supported formats section */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-8">
          <div className="card p-4 text-center">
            <svg
              className="w-6 h-6 mx-auto mb-2 opacity-50"
              viewBox="0 0 24 24"
              fill="currentColor"
            >
              <path d="M17 2H3c-1 0-2 1-2 2v18l20-10 20 10v-18c0-1-1-2-2-2zm3 16c-2.2 0-4 1.8-4 4v2h16v-2c0-2-1.8-4-4-4zm0-4v2H5v-2h16zm-7-9c-2.2 0-4 1.8-4 4v2h10v-2c0-2-1.8-4-4-4zM3 7v2h2V7H3zm4 0v2h2V7H7zm4 0v2h4V7h-6zm13.5 7l1.9 3L17 16l-5 10L5 18l5 4 6.1-3.8L23 16l-4-10z" />
            </svg>
            <span className="block text-sm font-medium">EDF/EDF+</span>
          </div>
          <div className="card p-4 text-center">
            <svg
              className="w-6 h-6 mx-auto mb-2 opacity-50"
              viewBox="0 0 24 24"
              fill="currentColor"
            >
              <path d="M12 2L2 7h3v10L12 20l8-5H15l1.4 7h4.2l1.4-7H15l-8.5-5zm0-8L2 7v2h20V7zm0 5.5l3.3 1.8c.6 1.1 1 2.5 1 4h-2c0-1.5.4-3 1-4L15 6.7zm0 7l3.3-1.8c.6-1.1 1-2.5 1-4h-2c0 1.5.4 3 1 4l3.3 1.8zm-6-3.86L7 9.9l-5 10h10l-5-10zm3.5 5.48l1.9 3L17 22l-5 4 1.6 7.7L23 22l-5.9-3.7L19 16z" />
            </svg>
            <span className="block text-sm font-medium">BDF</span>
          </div>
          <div className="card p-4 text-center">
            <svg
              className="w-6 h-6 mx-auto mb-2 opacity-50"
              viewBox="0 0 24 24"
              fill="currentColor"
            >
              <path d="M14 2H6a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h2v2h2v-2h2v-2h-2V6h2zm7 2l1-3h-1l-1 3H5l-1-3H2v2h20v-2zM5 9v2h14V9H5zm5-4h2v2h-2V9zM5 15v2h14v-2H5z" />
            </svg>
            <span className="block text-sm font-medium">CSV</span>
          </div>
          <div className="card p-4 text-center">
            <svg
              className="w-6 h-6 mx-auto mb-2 opacity-50"
              viewBox="0 0 24 24"
              fill="currentColor"
            >
              <path d="M12 2L2 7h20l.58 5.7A2 2 0 0 0 21 15.5v-9A4.5 4.5 0 0 0 16.5 5 4.5 4.5 0 0 0 12 10.5a4.5 4.5 0 0 0-3.88 1.36l-.48.39A2.5 2.5 0 0 0 5.5 7.5v9a2.5 2.5 0 0 0 1.06 2.45l.31.23.82.58c.67.27 1.14.77 1.43 1.38.3.65.54 1.36.62 2.12.1.08-.05.12-.16.08-.33zM2 15.5A2.5 2.5 0 0 1 4.5 11h6.34l1.35-1.06.82-.57a2.5 2.5 0 0 1 2.86 2.01l.43.35 1.72-1.36a2.5 2.5 0 0 1 1.26-.65.5.5 0 0 1 .32.15l.31.08c.53.11.95.5.9.99v5.25a2.5 2.5 0 0 1-1.66 2.4l-.29.18-1.56-1.19a4.5 4.5 0 0 1-1.26-2.36l-.37-.3A2.5 2.5 0 0 1 12 20.5v-5.5z" />
            </svg>
            <span className="block text-sm font-medium">FIF</span>
          </div>
        </div>

        {/* Get Started section */}
        <div className="mt-12 md:mt-16 pt-8 border-t border-gray-700">
          <h2 className="text-3xl font-bold mb-6">Get Started</h2>
          <p className="text-lg text-gray-400 mb-8 max-w-2xl mx-auto">
            Upload an EEG recording to begin your analysis. Ultron supports EDF, BDF, and CSV formats.
          </p>
          <div className="flex gap-3 flex-wrap justify-center">
            <Button
              onClick={() => setSelectedFile(new File([""], "example.edf"))}
              disabled={uploading}
              className="bg-primary text-white px-6 py-3 rounded-lg font-medium hover:bg-primary/90 transition-colors"
            >
              {uploading ? "Uploading..." : "Upload Recording"}
            </Button>
            <Button
              variant="outline"
              className="bg-gray-700 text-white px-6 py-3 rounded-lg font-medium hover:bg-gray-600 transition-colors"
            >
              Sample Recording
            </Button>
          </div>
        </div>
      </div>
    </main>
  );
}

/* Global CSS custom properties */
:root {
  --background: #080B12;
  --foreground: #E8EDF5;
  --muted: #69778E;
  --card: #151D2B;
  --border: #293548;
  --primary: #5B8CFF;
  --primary-surface: #37C6D0;
  --positive: #42C98B;
  --warning: #E8B45A;
  --critical: #EF6471;
}