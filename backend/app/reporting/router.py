"""Ultron - Brain Signal Intelligence Platform - Reporting Router"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from typing import Optional, Dict, Any
import json
import os
from pathlib import Path

from ...core.types import (
    RecordingMetadata, QualityAssessment, SpectralAnalysis,
    ConnectivityMatrix, QualityFlag, AnalysisResult
)

router = APIRouter(prefix="/reports", tags=["reports"])


def generate_report_data(analysis_results: Dict[str, Any],
                        recording_metadata: RecordingMetadata,
                        quality_assessment: Optional[QualityAssessment] = None) -> Dict[str, Any]:
    """Generate a comprehensive report data structure."""
    
    report = {
        "report_id": f"report_{recording_metadata.recording_id}_{os.environ.get('SESSION_ID', 'default')}",
        "generated_at": __import__('datetime').datetime.now().isoformat(),
        "recording_summary": {
            "recording_id": recording_metadata.recording_id,
            "file_origin": recording_metadata.file_origin,
            "session_id": recording_metadata.session_id,
            "n_channels": recording_metadata.n_channels,
            "sampling_frequency": recording_metadata.sampling_frequency,
            "recording_duration": recording_metadata.recording_duration,
        },
        "quality_assessment": None,
        "frequency_analysis": None,
        "statistical_features": None,
        "connectivity": None,
        "preprocessing_history": getattr(recording_metadata, 'processing_history', []),
        "limitations": [],
    }
    
    # Add quality assessment if available
    if quality_assessment:
        report["quality_assessment"] = {
            "overall_score": quality_assessment.overall_score,
            "channel_flags": [
                {
                    "flag_type": f.flag_type,
                    "severity": f.severity,
                    "channel": f.channel,
                    "description": f.description,
                    "value": f.value,
                }
                for f in quality_assessment.channel_flags
            ],
            "artifact_timeline": quality_assessment.artifact_timeline,
            "noise_characteristics": quality_assessment.noise_characteristics,
            "missing_data_percentage": quality_assessment.missing_data_percentage,
        }
    
    # Add frequency analysis if available
    if analysis_results and "frequency_analysis" in analysis_results:
        freq = analysis_results["frequency_analysis"]
        report["frequency_analysis"] = {
            "band_powers": freq.get("band_powers", {}),
            "dominant_frequencies": freq.get("dominant_frequencies", {}),
            "peak_frequencies": freq.get("peak_frequencies", {}),
        }
    
    # Add statistical features if available
    if analysis_results and "statistical_features" in analysis_results:
        stats = analysis_results["statistical_features"]
        # Summarize key stats
        summary = {}
        for ch_name, ch_stats in stats.items():
            summary[ch_name] = {
                "mean": ch_stats.get("mean"),
                "rms": ch_stats.get("rms"),
                "skewness": ch_stats.get("skewness"),
                "kurtosis": ch_stats.get("kurtosis"),
            }
        report["statistical_features"] = summary
    
    # Add connectivity if available
    if analysis_results and "connectivity" in analysis_results:
        conn = analysis_results["connectivity"]
        if conn.get("method") == "pearson_correlation":
            report["connectivity"] = {
                "method": "pearson_correlation",
                "correlation_matrix": conn.get("correlation_matrix"),
                "channel_names": conn.get("channel_names"),
            }
    
    # Add limitations based on available data
    limitations = []
    if recording_metadata.recording_duration < 1.0:
        limitations.append("Short recording duration may limit analysis validity")
    if recording_metadata.n_channels < 2:
        limitations.append("Single channel recording limits connectivity analysis")
    if recording_metadata.sampling_frequency < 100:
        limitations.append("Low sampling rate limits frequency range analysis")
    
    report["limitations"] = limitations
    
    return report


@router.post("/generate/{analysis_id}")
async def generate_report(
    analysis_id: int,
    include_sections: Optional[Dict[str, str]] = None,
):
    """Generate a PDF/JSON report for an analysis."""
    from ...ingestion.router import recordings_db
    from ...analysis.router import analysis_states
    
    # Find the analysis state
    state = analysis_states.get(analysis_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    
    # Find the recording
    recording = None
    for sid, rec in recordings_db.items():
        if rec.recording_id == state["recording_id"]:
            recording = rec
            break
    
    if recording is None:
        raise HTTPException(status_code=404, detail="Recording not found")
    
    # Get analysis results
    results = state.get("results", {})
    
    # Generate report data
    report_data = generate_report_data(
        analysis_results=results,
        recording_metadata=recording,
    )
    
    # In a full implementation, this would generate a PDF
    # For now, return the report data as JSON
    return {
        "report_id": report_data["report_id"],
        "format": "json",  # or "pdf" in full implementation
        "report_data": report_data,
        "message": "Report generated successfully",
        "download_url": f"/api/reports/download/{report_data['report_id']}",
    }


@router.get("/{report_id}/download")
async def download_report(
    report_id: str,
):
    """Download a generated report."""
    # In a full implementation, this would serve a PDF file
    # For now, return a message
    return {
        "report_id": report_id,
        "message": "Report download endpoint - PDF generation coming soon",
        "format": "pdf",
    }