"""Reproducible report generation and numerical data export."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from ..core.config import ULTRON_VERSION
from ..core.http import get_recording_or_404, get_session
from ..core.types import EvidenceFinding
from ..analysis.evidence import build_findings
from ..models.registry import registry

router = APIRouter(prefix="/reports", tags=["reports"])

DEFAULT_SECTIONS = {
    "metadata": True, "quality": True, "preprocessing": True,
    "findings": True, "frequency": True, "connectivity": True,
    "statistics": True, "events": True, "models": True, "limitations": True,
}


def generate_report_data(rec, sections: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
    sel = {**DEFAULT_SECTIONS, **(sections or {})}
    results: Dict[str, Any] = dict(rec.results_cache)
    if rec.quality:
        results["quality"] = rec.quality.model_dump()
    findings = build_findings(rec.metadata, rec.quality, results, registry.compatibility_report(rec))
    report: Dict[str, Any] = {
        "report_id": f"ultron_report_{rec.metadata.recording_id}",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ultron_version": ULTRON_VERSION,
        "sections_selected": sel,
        "disclaimer": ("Ultron is a research signal-analysis platform, not a medical diagnostic device. "
                       "No clinical diagnosis or neurological conclusion is inferred from these results."),
    }
    if sel["metadata"]:
        report["metadata"] = rec.metadata.model_dump()
    if sel["quality"]:
        report["quality_assessment"] = rec.quality.model_dump() if rec.quality else None
    if sel["preprocessing"]:
        report["preprocessing_history"] = rec.processing_history
    if sel["findings"]:
        report["findings"] = findings
    for key in ("frequency", "connectivity", "statistics", "events", "time_frequency",
                "anomalies", "erp", "pac", "microstates", "topography", "comparison"):
        if sel.get(key, True) and key in results:
            report[key] = results[key]
    if sel["models"]:
        report["models"] = registry.compatibility_report(rec)
    if sel["limitations"]:
        report["limitations"] = [
            "Scalp EEG has limited spatial resolution; scalp power maps are not source-localized brain activation.",
            "Volume conduction and the recording reference affect all functional connectivity measures.",
            "Artifacts (ocular, muscle, movement, line interference) can bias spectral and connectivity estimates.",
            "Model predictions are only available for installed, subject-wise validated models and apply "
            "solely to their documented input conditions.",
            "Signal anomalies are statistical observations and must not be interpreted as disease markers.",
        ]
    return report


def _build_pdf(report: Dict[str, Any]) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="Ultron Analysis Report",
                            leftMargin=42, rightMargin=42, topMargin=42, bottomMargin=42)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], textColor=colors.HexColor("#101621"), fontSize=18)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=colors.HexColor("#293548"), fontSize=12)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=8.5, leading=11)
    small = ParagraphStyle("small", parent=styles["BodyText"], fontSize=7.5, leading=9.5)
    story = []

    def txt(s: Any, st=body):
        return Paragraph(str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), st)

    story.append(txt("ULTRON — Brain Signal Intelligence Platform", h1))
    story.append(txt(f"Report {report['report_id']} | Generated {report['generated_at']} | Ultron {report['ultron_version']}", small))
    story.append(Spacer(1, 8))
    story.append(txt(report["disclaimer"], small))
    story.append(Spacer(1, 12))

    meta = report.get("metadata") or {}
    if meta:
        story.append(txt("1. Recording Summary", h2))
        rows = [
            ["File", meta.get("file_origin", "")],
            ["Format", meta.get("file_format", "")],
            ["Channels", meta.get("n_channels", "")],
            ["Sampling rate", f"{meta.get('sampling_frequency', 0):.2f} Hz"],
            ["Duration", f"{meta.get('recording_duration', 0):.2f} s"],
            ["Units", meta.get("units", "µV")],
            ["Events", meta.get("event_count", 0)],
            ["Electrode positions", meta.get("montage") or "Not available"],
        ]
        t = Table(rows, colWidths=[140, 360])
        t.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8EDF5")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(t)
        story.append(Spacer(1, 10))

    q = report.get("quality_assessment")
    if q:
        story.append(txt("2. Signal Quality", h2))
        story.append(txt(f"Score: {q.get('overall_score')} / 100 — {q.get('score_rule')}", small))
        flags = q.get("channel_flags", [])[:40]
        if flags:
            rows = [["Channel", "Flag", "Severity", "Rule"]]
            for f in flags:
                rows.append([f.get("channel", ""), f.get("flag_type", ""),
                             f.get("severity", ""), (f.get("rule") or "")[:90]])
            t = Table(rows, colWidths=[70, 130, 60, 240])
            t.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EDF5")),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
            ]))
            story.append(t)
        story.append(Spacer(1, 10))

    hist = report.get("preprocessing_history") or []
    if hist:
        story.append(txt("3. Preprocessing History", h2))
        rows = [["Order", "Step", "Parameters"]]
        for h in hist:
            rows.append([h.get("order"), h.get("step_type"), json.dumps(h.get("parameters", {}))[:120]])
        t = Table(rows, colWidths=[45, 130, 325])
        t.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EDF5")),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
        ]))
        story.append(t)
        story.append(Spacer(1, 10))

    findings = report.get("findings") or []
    if findings:
        story.append(txt("4. Evidence-Classified Findings", h2))
        rows = [["Evidence", "Finding", "Value", "Method"]]
        for f in findings:
            rows.append([f.get("evidence"), f.get("title"),
                         str(f.get("value"))[:80] if f.get("reason") is None else (f.get("reason") or "")[:80],
                         (f.get("method") or "")[:90]])
        t = Table(rows, colWidths=[70, 140, 150, 140])
        t.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EDF5")),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(t)
        story.append(Spacer(1, 10))

    for title, key in [("5. Frequency Analysis", "frequency"), ("6. Functional Connectivity", "connectivity")]:
        sec = report.get(key)
        if sec:
            story.append(txt(title, h2))
            story.append(txt(json.dumps({k: v for k, v in sec.items()
                                         if k not in ("psd", "matrix", "time_varying_band_power")},
                                        default=str)[:2200], small))
            story.append(Spacer(1, 8))

    lims = report.get("limitations") or []
    if lims:
        story.append(txt("7. Scientific Limitations", h2))
        for l in lims:
            story.append(txt("• " + str(l), small))
    doc.build(story)
    return buf.getvalue()


@router.post("/")
async def create_report(
    recording_id: str = Query(...),
    format: str = Query(default="json", pattern="^(json|pdf|csv)$"),
    sections: Optional[Dict[str, bool]] = None,
    session=Depends(get_session),
):
    rec = get_recording_or_404(recording_id, session)
    report = generate_report_data(rec, sections)
    session.reports[report["report_id"]] = report
    if format == "pdf":
        try:
            pdf = _build_pdf(report)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"PDF generation failed: {exc}")
        return Response(content=pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{report["report_id"]}.pdf"'})
    if format == "csv":
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["evidence", "title", "value", "units", "method", "reason"])
        for f in report.get("findings", []):
            w.writerow([f.get("evidence"), f.get("title"), f.get("value"),
                        f.get("units"), f.get("method"), f.get("reason")])
        return Response(content=out.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{report["report_id"]}.csv"'})
    return report


@router.get("/{report_id}")
async def get_report(report_id: str, session=Depends(get_session)):
    report = session.reports.get(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found in this session")
    return report


@router.get("/{report_id}/download")
async def download_report(
    report_id: str,
    format: str = Query(default="pdf", pattern="^(pdf|json|csv)$"),
    session=Depends(get_session),
):
    report = session.reports.get(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found in this session")
    if format == "json":
        return Response(content=json.dumps(report, indent=2, default=str), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="{report_id}.json"'})
    if format == "csv":
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["evidence", "title", "value", "units", "method", "reason"])
        for f in report.get("findings", []):
            w.writerow([f.get("evidence"), f.get("title"), f.get("value"),
                        f.get("units"), f.get("method"), f.get("reason")])
        return Response(content=out.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{report_id}.csv"'})
    return Response(content=_build_pdf(report), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{report_id}.pdf"'})
