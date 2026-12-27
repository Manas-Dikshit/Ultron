"""Reproducible reports, numerical exports, and honest model compatibility gating."""

from __future__ import annotations

import csv
import io
import json

from tests.helpers import run_analysis


def test_json_csv_pdf_reports_and_signal_export(client, csv_upload):
    headers, _, rid = csv_upload(sf=256.0, duration=8.0)
    run_analysis(client, headers, rid, "all")

    r_json = client.post("/api/v1/reports/", headers=headers,
                         params={"recording_id": rid, "format": "json"})
    assert r_json.status_code == 200
    rep = r_json.json()
    assert rep["ultron_version"]
    assert rep["disclaimer"]
    assert "not a medical diagnostic device" in rep["disclaimer"]
    assert len(rep["findings"]) >= 8
    assert rep["limitations"]
    assert rep["metadata"]["recording_id"] == rid

    r_csv = client.post("/api/v1/reports/", headers=headers,
                        params={"recording_id": rid, "format": "csv"})
    assert r_csv.status_code == 200
    rows = list(csv.reader(io.StringIO(r_csv.text)))
    assert rows[0][0] == "evidence"
    assert len(rows) > 1

    r_pdf = client.post("/api/v1/reports/", headers=headers,
                        params={"recording_id": rid, "format": "pdf"})
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")

    r_sig = client.get(f"/api/v1/recordings/{rid}/export/signal", headers=headers,
                       params={"processed": "false"})
    assert r_sig.status_code == 200
    sig_rows = list(csv.reader(io.StringIO(r_sig.text)))
    assert len(sig_rows) > 100
    assert sig_rows[0][0] == "time_s"
    assert "C3" in sig_rows[0]


def test_model_specs_never_fabricate_predictions(client, csv_upload):
    models = client.get("/api/v1/models/").json()["models"]
    assert set(models) == {"sleep_staging", "motor_imagery", "cognitive_workload"}
    headers, _, rid = csv_upload(duration=8.0)
    for model_id in models:
        p = client.post(f"/api/v1/models/{model_id}/predict", headers=headers,
                        params={"recording_id": rid})
        assert p.status_code == 200
        pred = p.json()
        if not models[model_id]["available"]:
            assert pred["prediction_unavailable"] is True
            assert "prediction" not in pred
            assert "Prediction unavailable" in pred["message"]
            assert pred["incompatibility_reasons"]

    assert client.get("/api/v1/models/does_not_exist").status_code == 404


def test_analysis_export_json_and_csv(client, csv_upload):
    headers, _, rid = csv_upload(duration=6.0)
    st = run_analysis(client, headers, rid, "frequency")
    aid = st["analysis_id"]
    j = client.get(f"/api/v1/analysis/{aid}/export", headers=headers, params={"format": "json"})
    assert j.status_code == 200
    assert "frequency" in json.loads(j.text)
    c = client.get(f"/api/v1/analysis/{aid}/export", headers=headers, params={"format": "csv"})
    assert c.status_code == 200
    assert "section,key,value" in c.text
