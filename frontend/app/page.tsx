"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../lib/api";

type CsvPreview = {
  headers: string[];
  sample_rows: string[][];
  numeric_columns: string[];
  inferred_time_column: string | null;
  suggested_channel_columns: string[];
};

export default function HomePage() {
  const router = useRouter();
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [health, setHealth] = useState<any>(null);
  const [caps, setCaps] = useState<any>(null);
  const [csvPreview, setCsvPreview] = useState<CsvPreview | null>(null);
  const [csvConfig, setCsvConfig] = useState({
    sampling_rate: 256,
    units: "µV",
    delimiter: ",",
    has_header: true,
    time_column: "",
    event_column: "",
    channel_columns: [] as string[],
  });

  useEffect(() => { api.health().then(setHealth).catch(() => {}); api.capabilities().then(setCaps).catch(() => {}); }, []);

  async function onFilesSelected(list: FileList | null) {
    const arr = Array.from(list || []);
    setFiles(arr);
    setError(null);
    setCsvPreview(null);
    const csv = arr.find(f => f.name.toLowerCase().endsWith(".csv"));
    if (csv) {
      try {
        const p = await api.inspectCsv(csv, csvConfig.delimiter, csvConfig.has_header);
        setCsvPreview(p);
        setCsvConfig(c => ({
          ...c,
          channel_columns: (p.suggested_channel_columns || p.numeric_columns || []).slice(0, 64),
          time_column: p.inferred_time_column || "",
        }));
      } catch (e: any) {
        setError(e.detail || String(e));
      }
    }
  }

  async function upload() {
    if (!files.length) return;
    setBusy(true); setError(null);
    try {
      const isCsv = files.some(f => f.name.toLowerCase().endsWith(".csv"));
      const cfg = isCsv ? {
        ...csvConfig,
        sampling_rate: Number(csvConfig.sampling_rate),
        time_column: csvConfig.time_column || null,
        event_column: csvConfig.event_column || null,
        channel_columns: csvConfig.channel_columns.length ? csvConfig.channel_columns : null,
      } : undefined;
      const res = await api.upload(files, cfg, localStorage.getItem("ultron_session"));
      localStorage.setItem("ultron_session", res.session_id);
      localStorage.setItem("ultron_recording", res.recording.recording_id);
      router.push(`/workspace?recording=${encodeURIComponent(res.recording.recording_id)}`);
    } catch (e: any) {
      setError(e.detail || e.message || String(e));
    } finally { setBusy(false); }
  }

  const toggleChannel = (name: string) => {
    setCsvConfig(c => ({ ...c, channel_columns: c.channel_columns.includes(name) ? c.channel_columns.filter(x => x !== name) : [...c.channel_columns, name] }));
  };

  return (
    <main className="min-h-screen grid-bg">
      <div className="max-w-7xl mx-auto px-6 py-10">
        <header className="flex items-start justify-between gap-6 mb-10">
          <div>
            <div className="inline-flex items-center gap-2 pill mb-4"><span style={{width:8,height:8,borderRadius:99,background:"var(--teal)",display:"inline-block"}} />Scientific signal analysis</div>
            <h1 className="text-5xl font-semibold tracking-tight" style={{letterSpacing:"-0.03em"}}>Ultron</h1>
            <p className="mt-3 text-lg muted max-w-2xl">Decode the electrical language of the brain. Upload real EEG recordings, run transparent analyses, and export reproducible evidence.</p>
          </div>
          <div className="text-right text-sm muted">
            <div>API: {health ? <span style={{color:"var(--positive)"}}>healthy</span> : "checking..."}</div>
            <div>Native engine: {health?.native_engine?.backend || "—"}</div>
            <div>v{health?.version || "1.0.0"}</div>
          </div>
        </header>

        <div className="grid lg:grid-cols-[1.2fr_0.8fr] gap-6">
          <section className="card p-6">
            <h2 className="text-xl font-medium mb-1">Upload a recording</h2>
            <p className="muted text-sm mb-5">EDF / EDF+ / BDF / CSV (primary). FIF, BrainVision, EEGLAB SET, GDF and MAT are accepted when readable. Files are processed in memory and removed after ingestion.</p>

            <label className="block border border-dashed rounded-xl p-8 text-center cursor-pointer hover:border-[#5B8CFF] transition-colors" style={{borderColor:"#3a4a63", background:"#0c1320"}}>
              <input type="file" multiple className="hidden" onChange={e => onFilesSelected(e.target.files)} accept=".edf,.bdf,.csv,.fif,.vhdr,.vmrk,.eeg,.set,.gdf,.mat,.zip" />
              <div className="text-base font-medium">Drop EEG files here or click to select</div>
              <div className="muted text-sm mt-2">Include companion files for BrainVision (.vhdr/.vmrk/.eeg) or EEGLAB (.set/.fdt) when needed.</div>
            </label>

            {files.length > 0 && (
              <div className="mt-4 text-sm">
                <div className="muted mb-2">Selected files</div>
                <ul className="space-y-1">{files.map(f => <li key={f.name} className="mono flex justify-between"><span>{f.name}</span><span className="muted">{(f.size/1024).toFixed(1)} KB</span></li>)}</ul>
              </div>
            )}

            {csvPreview && (
              <div className="mt-6 border-t pt-5" style={{borderColor:"var(--border)"}}>
                <h3 className="font-medium mb-3">CSV configuration (required)</h3>
                <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
                  <label className="text-sm"><div className="muted mb-1">Sampling rate (Hz)</div>
                    <input type="number" min={0.1} step={0.1} value={csvConfig.sampling_rate} onChange={e=>setCsvConfig({...csvConfig, sampling_rate: Number(e.target.value)})} className="w-full" /></label>
                  <label className="text-sm"><div className="muted mb-1">Units</div>
                    <select value={csvConfig.units} onChange={e=>setCsvConfig({...csvConfig, units: e.target.value})} className="w-full">
                      <option value="µV">Microvolts (µV)</option><option value="mV">Millivolts (mV)</option><option value="V">Volts (V)</option><option value="nV">Nanovolts (nV)</option>
                    </select></label>
                  <label className="text-sm"><div className="muted mb-1">Time column (optional)</div>
                    <select value={csvConfig.time_column} onChange={e=>setCsvConfig({...csvConfig, time_column: e.target.value})} className="w-full">
                      <option value="">None (use row index)</option>
                      {csvPreview.headers.map(c => <option key={c} value={c}>{c}</option>)}
                    </select></label>
                  <label className="text-sm"><div className="muted mb-1">Event column (optional)</div>
                    <select value={csvConfig.event_column} onChange={e=>setCsvConfig({...csvConfig, event_column: e.target.value})} className="w-full">
                      <option value="">None</option>
                      {csvPreview.headers.map(c => <option key={c} value={c}>{c}</option>)}
                    </select></label>
                </div>
                <div className="text-sm muted mb-2">Signal channels ({csvConfig.channel_columns.length} selected)</div>
                <div className="flex flex-wrap gap-2 max-h-36 overflow-auto p-2 rounded" style={{background:"#0b1220"}}>
                  {csvPreview.numeric_columns?.filter(c => c !== csvConfig.time_column && c !== csvConfig.event_column).map(c => (
                    <button key={c} onClick={()=>toggleChannel(c)} className="pill" style={{borderColor: csvConfig.channel_columns.includes(c)?"var(--primary)":"var(--border)", color: csvConfig.channel_columns.includes(c)?"#cfe0ff":"var(--muted)"}}>{c}</button>
                  ))}
                </div>
                <div className="mt-4 overflow-auto text-xs mono">
                  <table className="w-full" style={{borderCollapse:"collapse"}}>
                    <thead><tr>{csvPreview.headers.slice(0,8).map((c,idx)=><th key={`${c}-${idx}`} className="text-left p-2 muted" style={{borderBottom:"1px solid var(--border)"}}>{c}</th>)}</tr></thead>
                    <tbody>{csvPreview.sample_rows.slice(1,5).map((row,i)=><tr key={i}>{csvPreview.headers.slice(0,8).map((c,idx)=><td key={`${c}-${idx}`} className="p-2" style={{borderBottom:"1px solid #182235"}}>{String(row[idx] ?? "")}</td>)}</tr>)}</tbody>
                  </table>
                </div>
              </div>
            )}

            {error && <div className="mt-4 p-3 rounded text-sm" style={{background:"#2a1216", border:"1px solid #6b2530", color:"#ffb4be"}}>{error}</div>}
            <div className="mt-6 flex items-center gap-3">
              <button className="btn btn-primary" onClick={upload} disabled={busy || !files.length}>{busy ? "Analyzing upload..." : "Upload and analyze"}</button>
              <span className="muted text-sm">No database. No external APIs. Local computation only.</span>
            </div>
          </section>

          <section className="space-y-6">
            <div className="card p-6">
              <h3 className="font-medium mb-3">What you get</h3>
              <ul className="space-y-2 text-sm muted">
                {["Raw signal validation and quality assessment","Configurable, non-destructive preprocessing","Spectral, time-frequency, connectivity and statistics","ERP and event analysis when markers exist","Evidence-typed findings (measured/computed/predicted/unavailable)","Reproducible JSON/PDF/CSV exports"].map(x=><li key={x} className="flex gap-2"><span style={{color:"var(--teal)"}}>▸</span><span>{x}</span></li>)}
              </ul>
            </div>
            <div className="card p-6">
              <h3 className="font-medium mb-3">Supported formats</h3>
              <div className="flex flex-wrap gap-2">{(caps?.supported_formats || [".edf",".bdf",".csv",".fif",".vhdr",".set",".gdf",".mat"]).map((f:string)=><span key={f} className="pill mono">{f}</span>)}</div>
              <p className="muted text-sm mt-4">CSV imports require explicit sampling rate and units. Ambiguous mappings are rejected rather than guessed.</p>
            </div>
            <div className="card p-6">
              <h3 className="font-medium mb-2">Scientific limits</h3>
              <p className="muted text-sm">Ultron is a research signal-analysis platform, not a diagnostic device. Scalp EEG has limited spatial resolution; connectivity is confounded by volume conduction and reference choice; model predictions are unavailable unless a validated compatible model is installed.</p>
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}

