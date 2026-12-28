"use client";

import dynamic from "next/dynamic";
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { api } from "../../lib/api";

const Plot = dynamic(() => import("react-plotly.js"), { ssr: false });

type AnyObj = Record<string, any>;

const TABS = ["Overview","Signals","Quality","Spectrum","Time-Frequency","Brain Map","Connectivity","Statistics","Events","Models","Reports"] as const;

function Stat({label,value,sub}:{label:string;value:any;sub?:string}) {
  return <div className="card p-4"><div className="text-xs muted mb-1">{label}</div><div className="text-xl font-semibold">{value ?? "—"}</div>{sub && <div className="text-xs muted mt-1">{sub}</div>}</div>;
}

function EvidenceBadge({e}:{e:string}) {
  const color: any = {MEASURED:"#7aa2ff",COMPUTED:"#37C6D0",PREDICTED:"#E8B45A",HYPOTHESIS:"#d58cff",UNAVAILABLE:"#8b93a1"}[e] || "#8b93a1";
  return <span className="pill" style={{borderColor:color,color}}>{e}</span>;
}

function WorkspaceContent() {
  const sp = useSearchParams();
  const router = useRouter();
  const [sessionId, setSessionId] = useState<string>("");
  const [recordingId, setRecordingId] = useState<string>("");
  const [rec, setRec] = useState<AnyObj | null>(null);
  const [quality, setQuality] = useState<AnyObj | null>(null);
  const [tab, setTab] = useState<typeof TABS[number]>("Overview");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [showProcessed, setShowProcessed] = useState(true);
  const [signal, setSignal] = useState<AnyObj | null>(null);
  const [start, setStart] = useState(0);
  const [duration, setDuration] = useState(10);
  const [selectedChannels, setSelectedChannels] = useState<string[]>([]);
  const [findings, setFindings] = useState<any[]>([]);
  const [results, setResults] = useState<AnyObj>({});
  const [topoBand, setTopoBand] = useState("alpha");
  const [jobs, setJobs] = useState<Record<string, AnyObj>>({});
  const [models, setModels] = useState<AnyObj | null>(null);
  const pollRef = useRef<any>(null);

  useEffect(() => {
    const sid = localStorage.getItem("ultron_session") || "";
    const rid = sp.get("recording") || localStorage.getItem("ultron_recording") || "";
    setSessionId(sid); setRecordingId(rid);
    if (!sid || !rid) { router.push("/"); return; }
    (async () => {
      try {
        const [m,q,f,mods] = await Promise.all([api.recording(rid,sid), api.quality(rid,sid), api.findings(rid,sid), api.models()]);
        setRec(m); setQuality(q); setFindings(f.findings||[]); setModels(mods);
        const names = (m.channels||[]).map((c:any)=>c.name).slice(0,8);
        setSelectedChannels(names);
        setDuration(Math.min(10, m.recording_duration || 10));
      } catch (e:any) { setError(e.detail || String(e)); }
    })();
  }, [sp, router]);

  async function loadSignal() {
    if (!sessionId || !recordingId) return;
    setBusy("signal");
    try {
      const params: any = { start: String(start), duration: String(duration), max_points: "1500", processed: String(showProcessed) };
      if (selectedChannels.length) params.channels = selectedChannels.join(",");
      const s = await api.signal(recordingId, sessionId, params);
      setSignal(s);
    } catch (e:any) { setError(e.detail || String(e)); }
    finally { setBusy(null); }
  }

  useEffect(() => { if (rec && selectedChannels.length) loadSignal(); /* eslint-disable-next-line */ }, [rec]);

  async function runAnalysis(type: string, parameters: any = {}, tabAfter?: typeof TABS[number]) {
    if (!sessionId || !recordingId) return;
    setError(null); setBusy(type);
    try {
      const job = await api.startAnalysis(sessionId, { recording_id: recordingId, analysis_type: type, parameters });
      const aid = job.analysis_id;
      setJobs(j => ({...j, [aid]: job}));
      const poll = async () => {
        const st = await api.analysisStatus(aid, sessionId);
        setJobs(j => ({...j, [aid]: st}));
        if (st.status === "completed") {
          const res = await api.analysisResults(aid, sessionId);
          setResults(r => ({...r, ...res}));
          setFindings((await api.findings(recordingId, sessionId)).findings || []);
          setBusy(null);
          if (tabAfter) setTab(tabAfter);
          return true;
        }
        if (st.status === "failed" || st.status === "cancelled") { setError(st.error || `Analysis ${st.status}`); setBusy(null); return true; }
        return false;
      };
      if (await poll()) return;
      pollRef.current = setInterval(async () => { try { if (await poll()) { clearInterval(pollRef.current); pollRef.current=null; } } catch(e:any){ setError(String(e)); clearInterval(pollRef.current); setBusy(null);} }, 800);
    } catch (e:any) { setError(e.detail || String(e)); setBusy(null); }
  }

  useEffect(() => () => { if (pollRef.current) clearInterval(pollRef.current); }, []);

  const signalFig = useMemo(() => {
    if (!signal?.series) return null;
    const names = Object.keys(signal.series);
    const traces: any[] = [];
    const spacing = 120; // µV visual offset
    names.forEach((name, idx) => {
      const s = signal.series[name];
      const offset = (names.length - idx - 1) * spacing;
      traces.push({ x: s.times, y: s.values.map((v:number)=>v+offset), type:"scatter", mode:"lines", name, line:{width:1}, hovertemplate:`${name}<br>%{x:.3f}s<br>%{y:.2f} µV<extra></extra>` });
    });
    return {
      data: traces,
      layout: {
        paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"#0b1220", font:{color:"#c8d3e1", size:11},
        margin:{l:60,r:20,t:20,b:40}, height: Math.max(380, names.length*55),
        xaxis:{title:"Time (s)", gridcolor:"#1d2a3d", zeroline:false},
        yaxis:{title:"Amplitude (stacked µV offsets)", gridcolor:"#1d2a3d", zeroline:false, showticklabels:false},
        legend:{orientation:"h"}, showlegend:true,
      },
      config:{responsive:true, displaylogo:false}
    };
  }, [signal]);

  const psdFig = useMemo(() => {
    const f = results.frequency; if (!f?.psd) return null;
    const names = Object.keys(f.psd).slice(0,8);
    return {
      data: names.map((n) => ({ x: f.psd[n].frequencies, y: f.psd[n].psd, type:"scatter", mode:"lines", name:n, line:{width:1.5} })),
      layout: { paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"#0b1220", font:{color:"#c8d3e1",size:11}, margin:{l:60,r:20,t:20,b:45}, height:380,
        xaxis:{title:"Frequency (Hz)", gridcolor:"#1d2a3d"}, yaxis:{title:"PSD (µV²/Hz)", type:"log", gridcolor:"#1d2a3d"}, legend:{orientation:"h"} },
      config:{responsive:true, displaylogo:false}
    };
  }, [results.frequency]);

  const bandFig = useMemo(() => {
    const f = results.frequency; if (!f?.band_power) return null;
    const names = Object.keys(f.band_power);
    const bands = ["delta","theta","alpha","beta","gamma"];
    return {
      data: bands.map(b => ({ x:names, y:names.map(n=>f.band_power[n][`${b}_relative`] ?? 0), type:"bar", name:b })),
      layout: { barmode:"stack", paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"#0b1220", font:{color:"#c8d3e1",size:11}, margin:{l:50,r:20,t:20,b:60}, height:360,
        yaxis:{title:"Relative power (fraction)", gridcolor:"#1d2a3d"}, xaxis:{tickangle:-30} },
      config:{responsive:true, displaylogo:false}
    };
  }, [results.frequency]);

  const tf = results.time_frequency;
  const tfFig = useMemo(() => {
    if (!tf?.available || !tf?.frequencies?.length) return null;
    return {
      data: [{ z: tf.power, x: tf.times_sec, y: tf.frequencies, type:"heatmap", colorscale:"Viridis", colorbar:{title:tf.units || "Power"} }],
      layout: { paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"#0b1220", font:{color:"#c8d3e1",size:11}, margin:{l:60,r:20,t:20,b:45}, height:380,
        xaxis:{title:"Time (s)", gridcolor:"#1d2a3d"}, yaxis:{title:"Frequency (Hz)", gridcolor:"#1d2a3d"} },
      config:{responsive:true, displaylogo:false}
    };
  }, [tf]);

  const conn = results.connectivity;
  const connFig = useMemo(() => {
    if (!conn?.available || !conn?.matrix) return null;
    return {
      data: [{ z: conn.matrix, x: conn.channels, y: conn.channels, type:"heatmap", colorscale:"RdBu", reversescale:true, zmid:0, colorbar:{title:conn.method} }],
      layout: { paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"#0b1220", font:{color:"#c8d3e1",size:10}, margin:{l:80,r:20,t:20,b:80}, height:520,
        xaxis:{tickangle:-45}, yaxis:{autorange:"reversed"} },
      config:{responsive:true, displaylogo:false}
    };
  }, [conn]);

  const topoBandData = results.topography?.bands?.[topoBand];
  const topoFig = useMemo(() => {
    if (!topoBandData?.available || !topoBandData?.z) return null;
    const pts = topoBandData.electrode_points || [];
    return {
      data: [
        { z: topoBandData.z, x: topoBandData.x, y: topoBandData.y, type:"contour", colorscale:"RdBu", reversescale:true, contours:{coloring:"heatmap"}, colorbar:{title:`${topoBand} power`} },
        { x: pts.map((c:any)=>c.x), y: pts.map((c:any)=>c.y), text: pts.map((c:any)=>c.name), mode:"markers+text", type:"scatter", textposition:"top center", marker:{color:"#fff", size:6, line:{color:"#000",width:1}}, textfont:{color:"#fff",size:10}, name:"electrodes" }
      ],
      layout: { paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"#0b1220", font:{color:"#c8d3e1",size:11}, margin:{l:20,r:20,t:20,b:20}, height:520, xaxis:{visible:false, range:[-1.2,1.2]}, yaxis:{visible:false, range:[-1.2,1.2], scaleanchor:"x"}, showlegend:false,
        shapes:[{type:"circle", xref:"x",yref:"y",x0:-1,y0:-1,x1:1,y1:1,line:{color:"#6b7f99"}}] },
      config:{responsive:true, displaylogo:false}
    };
  }, [topoBandData, topoBand]);

  async function exportReport(format:"json"|"pdf"|"csv") {
    if (!sessionId||!recordingId) return;
    setBusy(`report-${format}`);
    try { await api.report(recordingId, sessionId, format); }
    catch(e:any){ setError(e.message||String(e)); }
    finally{ setBusy(null); }
  }

  const channels = rec?.channels || [];
  const toggleCh = (name:string) => setSelectedChannels(s => s.includes(name) ? s.filter(x=>x!==name) : [...s,name]);

  return (
    <main className="min-h-screen">
      <div className="border-b" style={{borderColor:"var(--border)", background:"#0a111b"}}>
        <div className="max-w-[1600px] mx-auto px-5 py-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <button onClick={()=>router.push("/")} className="text-xl font-semibold">Ultron</button>
            <span className="pill">workspace</span>
            {rec && <span className="muted text-sm mono">{rec.file_origin}</span>}
          </div>
          <div className="flex items-center gap-2">
            <button className="btn" onClick={()=>runAnalysis("all",{}, "Overview")} disabled={!!busy}>{busy==="all"?"Running...":"Run full analysis"}</button>
            <button className="btn" onClick={async()=>{ try{ setBusy("preprocess"); await api.preprocess(recordingId,sessionId,[{step_type:"bandpass",parameters:{lowcut:1,highcut:40,order:4}},{step_type:"notch",parameters:{frequency:50,bandwidth:2}}]); const m=await api.recording(recordingId,sessionId); setRec(m); await loadSignal(); } catch(e:any){ setError(e.detail||String(e)); } finally{ setBusy(null);} }} disabled={!!busy}>{busy==="preprocess"?"Applying...":"Quick preprocess"}</button>
            <button className="btn" onClick={()=>exportReport("pdf")} disabled={!!busy}>Export PDF</button>
          </div>
        </div>
      </div>

      <div className="max-w-[1600px] mx-auto px-5 py-5 grid grid-cols-[260px_1fr] gap-5">
        <aside className="card p-3 h-fit sticky top-4">
          <div className="text-xs muted px-2 mb-2">ANALYSIS</div>
          <div className="space-y-1">
            {TABS.map(t => (
              <button key={t} onClick={()=>setTab(t)} className="w-full text-left px-3 py-2 rounded-lg text-sm" style={{background: tab===t?"#18253a":"transparent", color: tab===t?"#e8edf5":"#a8b4c7"}}>{t}</button>
            ))}
          </div>
          <div className="border-t mt-4 pt-4 px-2 text-xs muted space-y-1" style={{borderColor:"var(--border)"}}>
            <div>Session <span className="mono">{sessionId.slice(0,8)}</span></div>
            <div>Recording <span className="mono">{recordingId.slice(0,8)}</span></div>
          </div>
        </aside>

        <section className="space-y-5">
          {error && <div className="p-3 rounded text-sm" style={{background:"#2a1216", border:"1px solid #6b2530", color:"#ffb4be"}}>{error}</div>}

          {rec && (
            <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
              <Stat label="Channels" value={rec.n_channels} />
              <Stat label="Sampling rate" value={`${rec.sampling_frequency} Hz`} />
              <Stat label="Duration" value={`${Number(rec.recording_duration).toFixed(2)} s`} />
              <Stat label="Samples" value={rec.n_samples?.toLocaleString?.() || rec.n_samples} />
              <Stat label="Quality" value={quality?.overall_score != null ? `${quality.overall_score}/100` : "—"} sub={quality?.score_rule ? "rule-based" : undefined} />
              <Stat label="Events" value={rec.event_count ?? 0} />
            </div>
          )}

          {tab === "Overview" && (
            <div className="grid lg:grid-cols-2 gap-5">
              <div className="card p-5">
                <div className="flex items-center justify-between mb-3"><h2 className="font-medium">Evidence-typed findings</h2><span className="muted text-xs">{findings.length} findings</span></div>
                <div className="space-y-3 max-h-[520px] overflow-auto pr-1">
                  {findings.map((f,i)=>(
                    <div key={i} className="p-3 rounded-lg" style={{background:"#0d1522", border:"1px solid #1e2b3f"}}>
                      <div className="flex items-center justify-between gap-3 mb-1"><div className="text-sm font-medium">{f.title}</div><EvidenceBadge e={f.evidence} /></div>
                      <div className="text-sm" style={{color:"#d7e2f2"}}>{f.value === null || f.value === undefined ? <span className="muted">{f.reason || "Unavailable"}</span> : (typeof f.value === "object" ? <span className="mono text-xs">{JSON.stringify(f.value)}</span> : String(f.value))}{f.units ? <span className="muted"> {f.units}</span> : null}</div>
                      <div className="text-xs muted mt-1">{f.method}</div>
                    </div>
                  ))}
                  {!findings.length && <div className="muted text-sm">No findings yet.</div>}
                </div>
              </div>
              <div className="card p-5">
                <h2 className="font-medium mb-3">Recording metadata</h2>
                <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
                  {rec && Object.entries({
                    Format: rec.file_format, "Sampling rate": `${rec.sampling_frequency} Hz`, Duration: `${Number(rec.recording_duration).toFixed(3)} s`, Channels: rec.n_channels, Samples: rec.n_samples,
                    Reference: rec.reference || "Not specified", Montage: rec.montage || "Not available", "Preprocessed": rec.preprocessed ? "Yes" : "No", Units: rec.units || "µV",
                  }).map(([k,v])=> <div key={k} className="contents"><div className="muted">{k}</div><div className="mono">{String(v)}</div></div>)}
                </div>
                {rec?.warnings?.length > 0 && <div className="mt-4"><div className="text-sm font-medium mb-2">Warnings</div><ul className="text-xs muted space-y-1">{(rec?.warnings||[]).map((w:string,i:number)=><li key={i}>• {w}</li>)}</ul></div>}
                <div className="mt-5 flex gap-2 flex-wrap">
                  <button className="btn" onClick={()=>runAnalysis("quality",{}, "Quality")} disabled={!!busy}>{busy==="quality"?"Computing...":"Run quality"}</button>
                  <button className="btn" onClick={()=>runAnalysis("frequency",{}, "Spectrum")} disabled={!!busy}>{busy==="frequency"?"Computing...":"Run spectrum"}</button>
                  <button className="btn" onClick={()=>runAnalysis("connectivity",{}, "Connectivity")} disabled={!!busy}>{busy==="connectivity"?"Computing...":"Run connectivity"}</button>
                </div>
              </div>
            </div>
          )}

          {tab === "Signals" && (
            <div className="card p-5">
              <div className="flex flex-wrap items-end gap-3 mb-4">
                <div><div className="text-xs muted mb-1">Start (s)</div><input type="number" min={0} step={0.5} value={start} onChange={e=>setStart(Number(e.target.value))} style={{width:110}} /></div>
                <div><div className="text-xs muted mb-1">Duration (s)</div><input type="number" min={0.5} step={0.5} value={duration} onChange={e=>setDuration(Number(e.target.value))} style={{width:110}} /></div>
                <button className="btn btn-primary" onClick={loadSignal} disabled={!!busy}>{busy==="signal"?"Loading...":"Load window"}</button>
                <label className="text-xs muted flex items-center gap-2"><input type="checkbox" checked={showProcessed} onChange={e=>setShowProcessed(e.target.checked)} /> processed</label>
                <button className="btn" onClick={()=>api.exportSignal(recordingId, sessionId, showProcessed).catch((e:any)=>setError(String(e)))}>Export signal CSV</button>
                <div className="muted text-xs ml-auto">Peak-preserving display downsampling; analysis uses full-resolution samples.</div>
              </div>
              <div className="mb-4 flex flex-wrap gap-2">
                {channels.map((c:any)=>(<button key={c.name} className="pill" onClick={()=>toggleCh(c.name)} style={{borderColor:selectedChannels.includes(c.name)?"var(--primary)":"var(--border)", color:selectedChannels.includes(c.name)?"#cfe0ff":"var(--muted)"}}>{c.name}</button>))}
              </div>
              {signalFig ? <Plot {...signalFig} style={{width:"100%"}} useResizeHandler /> : <div className="muted text-sm">Load a window to view signals.</div>}
            </div>
          )}

          {tab === "Quality" && (
            <div className="space-y-5">
              <div className="card p-5">
                <div className="flex items-center justify-between mb-3"><h2 className="font-medium">Signal quality assessment</h2><button className="btn" onClick={()=>runAnalysis("quality",{}, "Quality")} disabled={!!busy}>{busy==="quality"?"Computing...":"Recompute"}</button></div>
                {quality ? (
                  <>
                    <div className="grid md:grid-cols-4 gap-3 mb-4">
                      <Stat label="Overall score" value={quality.overall_score != null ? `${quality.overall_score}/100` : "N/A"} />
                      <Stat label="Bad channels" value={(quality.bad_channels||[]).length} />
                      <Stat label="Flags" value={(quality.channel_flags||[]).length} />
                      <Stat label="Missing data" value={`${Number(quality.missing_data_percentage||0).toFixed(3)}%`} />
                    </div>
                    <div className="text-xs muted mb-4">{quality.score_rule}</div>
                    <div className="overflow-auto">
                      <table className="w-full text-sm">
                        <thead><tr className="text-left muted">{["Channel","Flag","Severity","Rule","Value"].map(h=><th key={h} className="p-2 border-b" style={{borderColor:"var(--border)"}}>{h}</th>)}</tr></thead>
                        <tbody>
                          {(quality.channel_flags||[]).slice(0,80).map((f:any,i:number)=>(
                            <tr key={i}><td className="p-2 border-b" style={{borderColor:"#182235"}}>{f.channel||"—"}</td><td className="p-2 border-b" style={{borderColor:"#182235"}}>{f.flag_type}</td><td className="p-2 border-b" style={{borderColor:"#182235", color:f.severity==="critical"?"var(--critical)":f.severity==="warning"?"var(--warning)":"var(--muted)"}}>{f.severity}</td><td className="p-2 border-b muted" style={{borderColor:"#182235"}}>{f.rule}</td><td className="p-2 border-b mono" style={{borderColor:"#182235"}}>{f.value ?? "—"}</td></tr>
                          ))}
                          {(!quality.channel_flags || quality.channel_flags.length===0) && <tr><td className="p-3 muted" colSpan={5}>No quality flags raised by the configured rules.</td></tr>}
                        </tbody>
                      </table>
                    </div>
                  </>
                ) : <div className="muted">No quality data.</div>}
              </div>
            </div>
          )}

          {tab === "Spectrum" && (
            <div className="space-y-5">
              <div className="card p-5">
                <div className="flex items-center justify-between mb-3"><h2 className="font-medium">Power spectral density (Welch)</h2><button className="btn" onClick={()=>runAnalysis("frequency",{}, "Spectrum")} disabled={!!busy}>{busy==="frequency"?"Computing...":"Compute"}</button></div>
                {psdFig ? <Plot {...psdFig} style={{width:"100%"}} useResizeHandler /> : <div className="muted text-sm">Run frequency analysis to compute PSD and band powers from the real signal.</div>}
              </div>
              <div className="card p-5">
                <h2 className="font-medium mb-3">Relative band power</h2>
                {bandFig ? <Plot {...bandFig} style={{width:"100%"}} useResizeHandler /> : <div className="muted text-sm">No band power results yet.</div>}
                {results.frequency?.unsupported_bands?.length > 0 && <div className="text-xs muted mt-2">Unsupported bands for this sampling rate: {results.frequency.unsupported_bands.join(", ")}</div>}
              </div>
            </div>
          )}

          {tab === "Time-Frequency" && (
            <div className="card p-5">
              <div className="flex items-center justify-between mb-3"><h2 className="font-medium">Time-frequency (STFT)</h2><button className="btn" onClick={()=>runAnalysis("time_frequency",{method:"stft"}, "Time-Frequency")} disabled={!!busy}>{busy==="time_frequency"?"Computing...":"Compute"}</button></div>
              {tfFig ? <Plot {...tfFig} style={{width:"100%"}} useResizeHandler /> : <div className="muted text-sm">{tf && !tf.available ? tf.reason : "Compute a spectrogram to view frequency content over time."}</div>}
            </div>
          )}

          {tab === "Brain Map" && (
            <div className="card p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
                <h2 className="font-medium">Scalp topography</h2>
                <div className="flex items-center gap-2">
                  <select value={topoBand} onChange={e=>setTopoBand(e.target.value)}>
                    {["delta","theta","alpha","beta","gamma"].map(b=><option key={b} value={b}>{b}</option>)}
                  </select>
                  <button className="btn" onClick={()=>runAnalysis("topography",{}, "Brain Map")} disabled={!!busy}>{busy==="topography"?"Computing...":"Compute maps"}</button>
                </div>
              </div>
              {topoFig ? <Plot {...topoFig} style={{width:"100%"}} useResizeHandler /> : <div className="muted text-sm">{topoBandData && !topoBandData.available ? topoBandData.reason : "Topography requires electrode positions (10-20 or embedded positions). If unavailable, Ultron reports UNAVAILABLE rather than guessing."}</div>}
              {topoBandData?.note && <div className="text-xs muted mt-2">{topoBandData.note}</div>}
              <div className="text-xs muted mt-3">Interpolated scalp field for visualization only; not source-localized brain activity.</div>
            </div>
          )}

          {tab === "Connectivity" && (
            <div className="card p-5">
              <div className="flex items-center justify-between mb-3"><h2 className="font-medium">Functional connectivity</h2><button className="btn" onClick={()=>runAnalysis("connectivity",{method:"pearson"}, "Connectivity")} disabled={!!busy}>{busy==="connectivity"?"Computing...":"Compute Pearson"}</button></div>
              {connFig ? <Plot {...connFig} style={{width:"100%"}} useResizeHandler /> : <div className="muted text-sm">{conn && !conn.available ? conn.reason : "Compute connectivity to see a channel-by-channel matrix and graph metrics."}</div>}
              {conn?.graph_metrics && <div className="grid md:grid-cols-4 gap-3 mt-4">
                <Stat label="Density" value={conn.graph_metrics.density?.toFixed?.(4)} />
                <Stat label="Mean clustering" value={conn.graph_metrics.mean_clustering?.toFixed?.(4)} />
                <Stat label="Global efficiency" value={conn.graph_metrics.global_efficiency?.toFixed?.(4)} />
                <Stat label="Communities" value={conn.graph_metrics.n_communities} />
              </div>}
              <div className="text-xs muted mt-3">Connectivity is confounded by volume conduction and montage/reference choice. No causal inference.</div>
            </div>
          )}

          {tab === "Statistics" && (
            <div className="card p-5">
              <div className="flex items-center justify-between mb-3"><h2 className="font-medium">Statistical & complexity features</h2><button className="btn" onClick={()=>runAnalysis("statistics",{}, "Statistics")} disabled={!!busy}>{busy==="statistics"?"Computing...":"Compute"}</button></div>
              {results.statistics?.channels ? (
                <div className="overflow-auto">
                  <table className="w-full text-sm">
                    <thead><tr className="text-left muted">{["Channel","Mean","Std","RMS","Skewness","Kurtosis","Sample entropy","HFD"].map(h=><th key={h} className="p-2 border-b" style={{borderColor:"var(--border)"}}>{h}</th>)}</tr></thead>
                    <tbody>
                      {Object.entries(results.statistics.channels).slice(0,32).map(([name,v]:any)=>(
                        <tr key={name}><td className="p-2 border-b" style={{borderColor:"#182235"}}>{name}</td>
                        <td className="p-2 border-b mono">{v.mean?.toFixed?.(3)}</td><td className="p-2 border-b mono">{v.std?.toFixed?.(3)}</td><td className="p-2 border-b mono">{v.rms?.toFixed?.(3)}</td><td className="p-2 border-b mono">{v.skewness?.toFixed?.(3)}</td><td className="p-2 border-b mono">{v.kurtosis?.toFixed?.(3)}</td><td className="p-2 border-b mono">{v.sample_entropy?.toFixed?.(4) ?? "—"}</td><td className="p-2 border-b mono">{v.higuchi_fractal_dimension?.toFixed?.(4) ?? "—"}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <div className="muted text-sm">Run statistics to compute per-channel descriptive and complexity features.</div>}
            </div>
          )}

          {tab === "Events" && (
            <div className="card p-5">
              <div className="flex items-center justify-between mb-3"><h2 className="font-medium">Events / epochs</h2><button className="btn" onClick={()=>runAnalysis("erp",{}, "Events")} disabled={!!busy}>{busy==="erp"?"Computing...":"Compute ERP"}</button></div>
              {results.erp ? (
                results.erp.available ? <div className="text-sm muted">ERP computed for {Object.keys(results.erp.channels||{}).length} channels. Conditions: {Object.keys(results.erp.conditions||{}).join(", ") || "n/a"}.</div>
                : <div className="muted text-sm">{results.erp.reason}</div>
              ) : <div className="muted text-sm">No ERP results yet. ERP requires event markers in the recording.</div>}
              {results.events && <div className="text-sm muted mt-3">Event summary: {results.events.event_count} events.</div>}
            </div>
          )}

          {tab === "Models" && (
            <div className="card p-5">
              <h2 className="font-medium mb-3">Model predictions</h2>
              <p className="text-sm muted mb-4">Predictions are only shown for installed, validated, compatible models. Otherwise Ultron reports them as unavailable.</p>
              <div className="space-y-3">
                {(models?.models ? Object.values(models.models) : []).map((m:any)=>(
                  <div key={m.model_id} className="p-4 rounded-lg" style={{background:"#0d1522", border:"1px solid #1e2b3f"}}>
                    <div className="flex items-center justify-between gap-3"><div><div className="font-medium">{m.model_name} <span className="muted text-xs">v{m.version}</span></div><div className="text-xs muted mt-1">{m.description}</div></div>
                      <button className="btn" onClick={async()=>{ try{ const r=await api.predict(m.model_id, recordingId, sessionId); setResults((prev:any)=>({...prev, model_prediction:r})); } catch(e:any){ setError(e.detail||String(e)); } }}>Check / Predict</button>
                    </div>
                    <div className="text-xs muted mt-2">Installed: {m.available ? "Yes" : "No (specification only)"} · Task: {m.task} · Required channels: {(m.required_channels||[]).join(", ")} · Min duration: {m.min_duration_sec} s · Min sampling rate: {m.required_sampling_rate} Hz</div>
                  </div>
                ))}
              </div>
              {results.model_prediction && <div className="mt-4 p-3 rounded" style={{background:"#0b1220", border:"1px solid #22314a"}}>
                <div className="text-sm font-medium mb-1">Latest model result</div>
                <pre className="text-xs mono whitespace-pre-wrap muted">{JSON.stringify(results.model_prediction, null, 2)}</pre>
              </div>}
            </div>
          )}

          {tab === "Reports" && (
            <div className="card p-5">
              <h2 className="font-medium mb-3">Exports</h2>
              <p className="text-sm muted mb-4">Exports include only computed values, selected methods, and explicit limitations.</p>
              <div className="flex flex-wrap gap-3">
                <button className="btn btn-primary" onClick={()=>exportReport("pdf")}>Download PDF report</button>
                <button className="btn" onClick={()=>exportReport("json")}>Download JSON report</button>
                <button className="btn" onClick={()=>exportReport("csv")}>Download findings CSV</button>
                <button className="btn" onClick={()=>api.exportSignal(recordingId, sessionId, true).catch((e:any)=>setError(String(e)))}>Download processed signal CSV</button>
              </div>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}





export default function Workspace() {
  return <Suspense fallback={<main className="min-h-screen p-6 muted">Loading workspace...</main>}><WorkspaceContent /></Suspense>;
}
