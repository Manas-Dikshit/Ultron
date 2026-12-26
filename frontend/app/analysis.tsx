/* Ultron - Analysis Page */
import {
  Zap,
  Lightning,
  Layout,
  BarChart2,
  Microscope,
  Palette,
  Brain,
  Mic,
  Folder,
  FileText,
  FolderOpen,
  Send,
} from "lucide-react";

export default function AnalysisPage() {
  return (
    <main className="min-h-screen bg-gray-900">
      {/* Sidebar navigation */}
      <aside className="fixed left-0 top-0 h-screen w-64 bg-gray-800 border-r border-gray-700 flex-shrink-0 flex flex-col p-4">
        <h2 className="text-xl font-bold mb-6">Ultron</h2>
        
        <nav className="flex flex-col space-y-2">
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Overview"
          >
            <Layout className="w-5 h-5 mr-2" />
            <span>Overview</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Signals"
          >
            <Zap className="w-5 h-5 mr-2" />
            <span>Signals</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Quality"
          >
            <Lightning className="w-5 h-5 mr-2" />
            <span>Quality</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Spectrum"
          >
            <BarChart2 className="w-5 h-5 mr-2" />
            <span>Spectrum</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Time-Frequency"
          >
            <Microscope className="w-5 h-5 mr-2" />
            <span>Time-Freq</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Brain Map"
          >
            <Palette className="w-5 h-5 mr-2" />
            <span>Brain Map</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Connectivity"
          >
            <Brain className="w-5 h-5 mr-2" />
            <span>Connectivity</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Statistics"
          >
            <BarChart2 className="w-5 h-5 mr-2" />
            <span>Statistics</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Events"
          >
            <FolderOpen className="w-5 h-5 mr-2" />
            <span>Events</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="ML Models"
          >
            <Mic className="w-5 h-5 mr-2" />
            <span>ML</span>
          </button>
          <button 
            className="flex items-center px-3 py-2 rounded-lg hover:bg-gray-700 text-left text-sm transition-colors"
            aria-label="Reports"
          >
            <FileText className="w-5 h-5 mr-2" />
            <span>Reports</span>
          </button>
        </nav>
      </aside>

      {/* Main content area */}
      <div className="ml-64 p-6 flex-1 overflow-x-hidden overflow-y-auto">
        <div className="max-w-7xl mx-auto">
          
          {/* Page header */}
          <header className="mb-8">
            <h1 className="text-3xl font-bold mb-2">Ultron Analysis</h1>
            <p className="text-muted-400">Brain signal intelligence platform</p>
          </header>

          {/* Recording info card */}
          <div className="card mb-8 p-6">
            <h2 className="text-lg font-medium mb-4">Recording Information</h2>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <p className="text-sm text-muted-400">Channels</p>
                <p className="text-xl font-medium" id="channels-display">8</p>
              </div>
              <div>
                <p className="text-sm text-muted-400">Sampling Rate</p>
                <p className="text-xl font-medium" id="fs-display">256 Hz</p>
              </div>
              <div>
                <p className="text-sm text-muted-400">Duration</p>
                <p className="text-xl font-medium" id="duration-display">30 s</p>
              </div>
              <div>
                <p className="text-sm text-muted-400">Format</p>
                <p className="text-xl font-medium" id="format-display">EDF</p>
              </div>
            </div>
          </div>

          {/* Analysis modules grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            
            {/* Frequency Analysis Module */}
            <div className="card p-6">
              <h3 className="text-lg font-medium mb-3">Frequency Analysis</h3>
              <p className="text-sm text-muted-400 mb-4">
                FFT, PSD, and band power analysis for all EEG frequency bands
              </p>
              <button 
                className="w-full bg-primary/10 text-primary hover:bg-primary/20 rounded-lg py-2 px-3 text-sm mb-3"
                aria-label="Run frequency analysis"
              >
                Run Analysis
              </button>
              <p className="text-xs text-muted-500">
                Requires completed preprocessing
              </p>
            </div>

            {/* Connectivity Module */}
            <div className="card p-6">
              <h3 className="text-lg font-medium mb-3">Functional Connectivity</h3>
              <p className="text-sm text-muted-400 mb-4">
                Pearson correlation, coherence, and PLV between channels
              </p>
              <button 
                className="w-full bg-primary/10 text-primary hover:bg-primary/20 rounded-lg py-2 px-3 text-sm mb-3"
                aria-label="Run connectivity analysis"
              >
                Run Analysis
              </button>
              <p className="text-xs text-muted-500">
                Requires frequency-selected data
              </p>
            </div>

            {/* Statistics Module */}
            <div className="card p-6">
              <h3 className="text-lg font-medium mb-3">Statistical Features</h3>
              <p className="text-sm text-muted-400 mb-4">
                Mean, median, variance, entropy, and Hjorth parameters
              </p>
              <button 
                className="w-full bg-primary/10 text-primary hover:bg-primary/20 rounded-lg py-2 px-3 text-sm mb-3"
                aria-label="Run statistical analysis"
              >
                Run Analysis
              </button>
              <p className="text-xs text-muted-500">
                Computed per channel
              </p>
            </div>

          </div>

        </div>
      </div>
    </main>
  );
}