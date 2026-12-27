/* Ultron - Main Analysis Page with Complete UI */
import React from "react";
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
  Microscope2,
} from "lucide-react";

import {
  Button,
  Card,
  Input,
  Select,
  AnalysisCard,
  ModuleToggle,
  RecordingMetadataDisplay,
  FileUploadDropzone,
  StatusBadge,
  ChannelInfo,
} from "./components/ui";

export default function AnalysisPage() {
  const [recording, setRecording] = React.useState(null);
  const [sessionId, setSessionId] = React.useState("default");
  const [activeModule, setActiveModule] = React.useState("frequency");
  const [models, setModels] = React.useState<
    | "sleep_staging"
    | "motor_imagery"
    | "cognitive_workload"
    | null
  >(null);
  const [modelResult, setModelResult] = React.useState<
    | { prediction: string; confidence: number }
    | null
  >(null);

  const handleFileSelect = (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("session_id", sessionId);

    fetch("/api/v1/recordings", {
      method: "POST",
      body: formData,
    })
      .then((res) => res.json())
      .then((data) => {
        if (data.message) {
          setRecording(data);
          setActiveModule("frequency");
        } else {
          alert(data.detail || "Upload failed");
        }
      })
      .catch((err) => {
        console.error("Upload failed:", err);
        alert("Upload failed. Please try again.");
      });
  };

  const handleModelPredict = () => {
    if (!recording) return;
    fetch(`/api/v1/models/${models}/predict`, {
      method: "POST",
      body: JSON.stringify({ recording_id: recording.recording_id }),
      headers: { "Content-Type": "application/json" },
    })
      .then((res) => res.json())
      .then((data) => {
        if (data.prediction_unavailable) {
          alert(
            `Prediction unavailable — recording does not meet model requirements.\n${data.incompatibility_reasons?.join("\n")}`
          );
        } else {
          setModelResult({
            prediction: data.prediction,
            confidence: data.confidence,
          });
        }
      })
      .catch((err) => console.error("Prediction failed:", err));
  };

  // Module content based on active module
  const moduleContent = {
    frequency: (
      <AnalysisCard
        title="Frequency Analysis"
        icon={<Zap />}
        onClick={() => alert("Running frequency analysis...")}
      >
        <p className="text-sm text-gray-400 mb-4">
          FFT, PSD, and band power analysis for all EEG frequency bands
        </p>
        <div className="grid grid-cols-2 gap-2 mb-3">
          <span className="text-xs text-gray-500">Delta: 0.5-4 Hz</span>
          <span className="text-xs text-gray-500">Theta: 4-8 Hz</span>
          <span className="text-xs text-gray-500">Alpha: 8-13 Hz</span>
          <span className="text-xs text-gray-500">Beta: 13-30 Hz</span>
          <span className="text-xs text-gray-500">Gamma: 30-100 Hz</span>
        </div>
        <p className="text-xs text-gray-500">
          Requires completed preprocessing
        </p>
      </AnalysisCard>
    ),
    connectivity: (
      <AnalysisCard
        title="Functional Connectivity"
        icon={<Brain />}
        onClick={() => alert("Running connectivity analysis...")}
      >
        <p className="text-sm text-gray-400 mb-4">
          Pearson correlation, coherence, and PLV between channels
        </p>
        <p className="text-xs text-gray-500">
          Frequency-selected data required
        </p>
      </AnalysisCard>
    ),
    statistics: (
      <AnalysisCard
        title="Statistical Features"
        icon={<BarChart2 />}
        onClick={() => alert("Running statistical analysis...")}
      >
        <p className="text-sm text-gray-400 mb-4">
          Mean, median, variance, entropy, and Hjorth parameters
        </p>
        <p className="text-xs text-gray-500">
          Computed per channel
        </p>
      </AnalysisCard>
    ),
    timefreq: (
      <AnalysisCard
        title="Time-Frequency"
        icon={<Microscope2 />}
        onClick={() => alert("Running time-frequency analysis...")}
      >
        <p className="text-sm text-gray-400 mb-4">
          STFT and wavelet transform analysis
        </p>
        <p className="text-xs text-gray-500">
          Configurable window and overlap
        </p>
      </AnalysisCard>
    ),
    brainmap: (
      <AnalysisCard
        title="Brain Map"
        icon={<Palette />}
        onClick={() => alert("Running topographic analysis...")}
      >
        <p className="text-sm text-gray-400 mb-4">
          Electrode mapping and scalp power distributions
        </p>
        <p className="text-xs text-gray-500">
          Standard 10-20 system
        </p>
      </AnalysisCard>
    ),
    ml: (
      <AnalysisCard
        title="ML Models"
        icon={<Mic />}
        onClick={() => setModelModalOpen(!modelModalOpen)}
      >
        <p className="text-sm text-gray-400 mb-4">
          Validated ML model predictions
        </p>
        <p className="text-xs text-gray-500">
          Models require compatible recording conditions
        </p>
        {modelModalOpen && (
          <>
            <p className="text-xs text-primary cursor-pointer mb-2" onClick={() => alert("Model picker opened")}>
              Available models: sleep_staging, motor_imagery, cognitive_workload
            </p>
            {modelResult && (
              <div className="mt-3 p-3 bg-gray-800 rounded-lg">
                <strong>Prediction:</strong> {modelResult.prediction}{" "}
                <strong>Confidence:</strong> {(modelResult.confidence * 100).toFixed(
                  1
                )}%
              </div>
            )}
            <Button onClick={handleModelPredict} disabled={!models}>
              Run Prediction
            </Button>
          </>
        )}
      </AnalysisCard>
    ),
  };

  return (
    <main className="min-h-screen bg-gray-900">
      {/* Sidebar Navigation */}
      <aside className="fixed left-0 top-0 h-screen w-64 bg-gray-800 border-r border-gray-700 flex flex-col p-4">
        <div className="mb-8">
          <h2 className="text-xl font-bold mb-3">Ultron</h2>
          <p className="text-sm text-gray-400">Brain Signal Intelligence</p>
        </div>

        <nav className="flex-1 space-y-2">
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Overview"
          >
            <Layout className="w-5 h-5 mr-2" />
            <span>Overview</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Signals"
          >
            <Zap className="w-5 h-5 mr-2" />
            <span>Signals</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Quality"
          >
            <Lightning className="w-5 h-5 mr-2" />
            <span>Quality</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Spectrum"
          >
            <BarChart2 className="w-5 h-5 mr-2" />
            <span>Spectrum</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Time-Frequency"
          >
            <Microscope className="w-5 h-5 mr-2" />
            <span>Time-Freq</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Brain Map"
          >
            <Palette className="w-5 h-5 mr-2" />
            <span>Brain Map</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Connectivity"
          >
            <Brain className="w-5 h-5 mr-2" />
            <span>Connectivity</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Statistics"
          >
            <BarChart2 className="w-5 h-5 mr-2" />
            <span>Statistics</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Events"
          >
            <FolderOpen className="w-5 h-5 mr-2" />
            <span>Events</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="ML Models"
          >
            <Mic className="w-5 h-5 mr-2" />
            <span>ML Models</span>
          </Button>
          <Button
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Reports"
          >
            <FileText className="w-5 h-5 mr-2" />
            <span>Reports</span>
          </Button>
        </nav>
      </aside>

      {/* Main Content */}
      <div className="ml-64 p-6 flex-1 overflow-x-hidden overflow-y-auto">
        <div className="max-w-7xl mx-auto">

          {/* Upload Area */}
          {recording ? null : (
            <div className="mb-8 rounded-2xl p-8 text-center bg-gray-900 border border-gray-700">
              <div className="w-16 h-16 rounded-xl flex items-center justify-center mx-auto mb-4 bg-gray-800">
                <Upload className="w-8 h-8 text-gray-400" />
              </div>
              <h1 className="text-3xl font-bold mb-2">Ultron</h1>
              <p className="text-lg text-gray-400 mb-4">
                Decode the electrical language of the brain.
              </p>
              <p className="text-gray-500 text-sm mb-6">
                Upload an EEG recording to begin analysis. Supported formats: EDF, BDF, CSV
              </p>
              <FileUploadDropzone
                acceptedTypes={[".edf", ".edf+", ".bdf", ".csv"]}
                onFileSelect={handleFileSelect}
              >
                <div className="flex flex-col items-center gap-2">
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
              </FileUploadDropzone>
              <div className="mt-4">
                <Button variant="secondary" onClick={() => alert("Sample recordings coming soon")}>
                  Sample Recording
                </Button>
                <Button>Upload Recording</Button>
              </div>
            </div>
          )}

          {/* Recording Metadata Panel */}
          {recording && (
            <div className="card mb-6 p-4">
              <h3 className="font-medium mb-3">Recording Information</h3>
              <RecordingMetadataDisplay metadata={recording} />
            </div>
          )}

          {/* Analysis Modules */}
          {recording && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
              {Object.values(moduleContent)}
            </div>
          )}

        </div>
      </div>
    </main>
  );
}

/* Model modal state */
const [modelModalOpen, setModelModalOpen] = React.useState(false);