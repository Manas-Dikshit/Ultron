"""Analytic validation of computed spectral, connectivity, quality, and evidence results."""

from __future__ import annotations

import numpy as np
import pytest

from tests.helpers import run_analysis


def test_welch_psd_recovers_known_analytic_sine(client, csv_upload):
    # 10 Hz sine at 12 uV amplitude -> PSD peak near 10 Hz, alpha band dominates.
    headers, _, rid = csv_upload(sf=256.0, duration=12.0, channels={
        "Fp1": 12.0 * np.sin(2 * np.pi * 10 * np.arange(0, 12, 1 / 256)),
        "C3": 12.0 * np.sin(2 * np.pi * 10 * np.arange(0, 12, 1 / 256) + 0.2),
        "O1": 12.0 * np.sin(2 * np.pi * 10 * np.arange(0, 12, 1 / 256) + 0.4),
    })
    st = run_analysis(client, headers, rid, "frequency")
    assert st["status"] == "completed", st.get("error")
    res = client.get(f"/api/v1/analysis/{st['analysis_id']}/results", headers=headers).json()
    psd = res["frequency"]
    assert psd["psd"]["Fp1"]["frequencies"]
    f = np.asarray(psd["psd"]["Fp1"]["frequencies"])
    p = np.asarray(psd["psd"]["Fp1"]["psd"])
    peak = float(f[np.argmax(p)])
    assert 9.5 <= peak <= 10.5
    # Parseval: variance of A*sin = A^2/2 ~= 72 uV^2; integrated PSD over all bands ~= 72.
    total_band = sum(psd["band_power"]["Fp1"][b] for b in ("delta", "theta", "alpha", "beta", "gamma"))
    assert 60.0 <= total_band <= 85.0
    assert psd["band_power"]["Fp1"]["alpha_relative"] > 0.85


def test_connectivity_recovers_exact_correlation(client, csv_upload):
    t = np.arange(0, 8, 1 / 256)
    s = 10 * np.sin(2 * np.pi * 10 * t)
    headers, _, rid = csv_upload(sf=256.0, duration=8.0, channels={
        "C3": s,
        "C4": s * 2.0,
        "O1": -s,
    })
    st = run_analysis(client, headers, rid, "connectivity", {"method": "pearson"})
    assert st["status"] == "completed", st.get("error")
    res = client.get(f"/api/v1/analysis/{st['analysis_id']}/results", headers=headers).json()
    conn = res["connectivity"]
    assert conn["available"]
    ch = conn["channels"]
    m = np.asarray(conn["matrix"])
    assert m[ch.index("C3"), ch.index("C4")] == pytest.approx(1.0, abs=1e-6)
    assert m[ch.index("C3"), ch.index("O1")] == pytest.approx(-1.0, abs=1e-6)


def test_quality_detects_flat_dead_channel(client, csv_upload):
    t = np.arange(0, 8, 1 / 256)
    headers, _, rid = csv_upload(sf=256.0, duration=8.0, channels={
        "C3": 10 * np.sin(2 * np.pi * 10 * t),
        "C4": 10 * np.sin(2 * np.pi * 10 * t + 0.3),
        "O1": np.zeros_like(t),
    })
    st = run_analysis(client, headers, rid, "quality")
    assert st["status"] == "completed", st.get("error")
    q = client.get(f"/api/v1/analysis/{st['analysis_id']}/results", headers=headers).json()["quality"]
    assert "O1" in q["bad_channels"]
    assert q["score_rule"]
    assert all(f.get("rule") for f in q["channel_flags"])


def test_full_suite_produces_real_evidence_typed_findings(client, csv_upload):
    headers, _, rid = csv_upload(sf=256.0, duration=10.0)
    st = run_analysis(client, headers, rid, "all")
    assert st["status"] == "completed", st.get("error")
    f = client.get(f"/api/v1/analysis/findings/{rid}", headers=headers).json()
    findings = f["findings"]
    assert len(findings) >= 8
    allowed = {"MEASURED", "COMPUTED", "PREDICTED", "HYPOTHESIS", "UNAVAILABLE"}
    for item in findings:
        assert item["evidence"] in allowed
        assert item["title"] and item["method"]
        assert item["evidence"] != "PREDICTED" or item["value"] is not None
    assert any(i["evidence"] == "MEASURED" for i in findings)
    assert any(i["evidence"] == "COMPUTED" for i in findings)


def test_unavailable_analyses_report_reason_not_fake_data(client, csv_upload):
    headers, _, rid = csv_upload(sf=256.0, duration=8.0)
    st = run_analysis(client, headers, rid, "erp")
    assert st["status"] == "completed", st.get("error")
    res = client.get(f"/api/v1/analysis/{st['analysis_id']}/results", headers=headers).json()
    assert res["erp"]["available"] is False
    assert res["erp"]["reason"]


def test_topography_with_standard_10_20_positions(client, csv_upload):
    t = np.arange(0, 6, 1 / 256)
    channels = {n: 10 * np.sin(2 * np.pi * 10 * t + i * 0.2)
                for i, n in enumerate(["Fp1", "Fp2", "C3", "C4", "O1", "O2"])}
    headers, _, rid = csv_upload(sf=256.0, duration=6.0, channels=channels)
    st = run_analysis(client, headers, rid, "topography", {"band": "alpha"})
    assert st["status"] == "completed", st.get("error")
    res = client.get(f"/api/v1/analysis/{st['analysis_id']}/results", headers=headers).json()
    alpha = res["topography"]["bands"]["alpha"]
    assert alpha["available"] is True
    assert len(alpha["electrodes_used"]) >= 3
    assert len(alpha["z"]) == 64 and len(alpha["z"][0]) == 64
