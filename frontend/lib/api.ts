export type ApiError = { status: number; detail: string };

const BASE = process.env.NEXT_PUBLIC_API_BASE || "";

async function request<T>(path: string, init: RequestInit = {}, sessionId?: string | null): Promise<T> {
  const headers = new Headers(init.headers || {});
  if (sessionId) headers.set("X-Session-Id", sessionId);
  const res = await fetch(`${BASE}${path}`, { ...init, headers });
  const text = await res.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const detail = (data && (data.detail || data.message)) || `Request failed (${res.status})`;
    throw { status: res.status, detail: String(detail) } as ApiError;
  }
  return data as T;
}

export const api = {
  health: () => request<any>("/api/v1/health"),
  capabilities: () => request<any>("/api/v1/capabilities"),
  inspectCsv: async (file: File, delimiter: string, hasHeader: boolean) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("delimiter", delimiter);
    fd.append("has_header", String(hasHeader));
    return request<any>("/api/v1/recordings/inspect-csv", { method: "POST", body: fd });
  },
  upload: async (files: File[], csvConfig?: any, sessionId?: string | null) => {
    const fd = new FormData();
    for (const f of files) fd.append("files", f);
    if (csvConfig) fd.append("csv_config", JSON.stringify(csvConfig));
    return request<any>("/api/v1/recordings/", { method: "POST", body: fd }, sessionId);
  },
  recording: (id: string, sid: string) => request<any>(`/api/v1/recordings/${id}`, {}, sid),
  quality: (id: string, sid: string) => request<any>(`/api/v1/recordings/${id}/quality`, {}, sid),
  signal: (id: string, sid: string, params: Record<string, string>) =>
    request<any>(`/api/v1/recordings/${id}/signal?${new URLSearchParams(params).toString()}`, {}, sid),
  events: (id: string, sid: string) => request<any>(`/api/v1/recordings/${id}/events`, {}, sid),
  preprocess: (id: string, sid: string, steps: any[]) =>
    request<any>(`/api/v1/recordings/${id}/preprocess`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ steps, preserve_original: true }) }, sid),
  resetPreprocess: (id: string, sid: string) => request<any>(`/api/v1/recordings/${id}/preprocess/reset`, { method: "POST" }, sid),
  startAnalysis: (sid: string, body: any) =>
    request<any>("/api/v1/analysis/", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }, sid),
  analysisStatus: (aid: string, sid: string) => request<any>(`/api/v1/analysis/${aid}/status`, {}, sid),
  analysisResults: (aid: string, sid: string) => request<any>(`/api/v1/analysis/${aid}/results`, {}, sid),
  findings: (id: string, sid: string) => request<any>(`/api/v1/analysis/findings/${id}`, {}, sid),
  models: () => request<any>("/api/v1/models"),
  predict: (model: string, id: string, sid: string) =>
    request<any>(`/api/v1/models/${model}/predict?recording_id=${encodeURIComponent(id)}`, { method: "POST" }, sid),
  report: async (id: string, sid: string, format: "json" | "pdf" | "csv") => {
    const res = await fetch(`${BASE}/api/v1/reports/?recording_id=${encodeURIComponent(id)}&format=${format}`, {
      method: "POST",
      headers: { "X-Session-Id": sid },
    });
    if (!res.ok) {
      const t = await res.text();
      throw new Error(t || `Report failed (${res.status})`);
    }
    const blob = await res.blob();
    const name = `ultron_${id}_report.${format}`;
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = name; a.click();
    URL.revokeObjectURL(url);
  },
  exportSignal: async (id: string, sid: string, processed: boolean) => {
    const res = await fetch(`${BASE}/api/v1/recordings/${id}/export/signal?format=csv&processed=${processed}`, {
      headers: { "X-Session-Id": sid },
    });
    if (!res.ok) throw new Error(await res.text());
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = `ultron_${id}_signal.csv`; a.click(); URL.revokeObjectURL(url);
  },
  deleteRecording: (id: string, sid: string) => request<any>(`/api/v1/recordings/${id}`, { method: "DELETE" }, sid),
};
