"""Local file-based model registry, compatibility checks, training and inference.

No models are fabricated. Predictions are returned only for models actually
trained, evaluated and stored on disk, and only when the recording meets the
model's documented requirements.
"""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np

from ..core.config import FREQUENCY_BANDS, MAX_SAMPLING_RATE, MODELS_DIR
from ..core.store import Recording

# Documented model specifications. available=False until a real trained model
# is installed into MODELS_DIR/<id>/ with metadata.json, evaluation.json, model.joblib.
MODEL_SPECS: Dict[str, Dict[str, Any]] = {
    "sleep_staging": {
        "model_name": "Sleep Staging (feature-based classifier)",
        "version": "0.1.0",
        "task": "sleep_stage_classification",
        "description": "Classifies 30 s epochs into W / N1 / N2 / N3 / REM from spectral and statistical features.",
        "required_channels": ["Fp1", "Fp2", "C3", "C4", "O1", "O2"],
        "required_sampling_rate": 100.0,
        "min_duration_sec": 1800.0,
        "required_preprocessing": ["resample to 100 Hz", "bandpass 0.5–40 Hz"],
        "feature_definition": "per-channel relative band powers + spectral entropy + Hjorth mobility/complexity on 30 s epochs",
        "supported_conditions": "Overnight polysomnography-like scalp EEG with documented 10-20 electrodes",
        "limitations": [
            "Requires labels from an independent sleep scoring protocol for training.",
            "No clinical sleep diagnosis is implied.",
        ],
    },
    "motor_imagery": {
        "model_name": "Motor Imagery (feature-based classifier)",
        "version": "0.1.0",
        "task": "motor_imagery_classification",
        "description": "Classifies left vs right hand motor imagery epochs from sensorimotor rhythm features.",
        "required_channels": ["C3", "C4"],
        "required_sampling_rate": 250.0,
        "min_duration_sec": 30.0,
        "required_preprocessing": ["bandpass 8–30 Hz", "common average reference"],
        "feature_definition": "log band power (mu 8–13, beta 13–30) at C3/C4 + event-aligned ERD/ERS features",
        "supported_conditions": "Cued left/right hand motor imagery paradigms with event markers",
        "limitations": [
            "Cross-subject generalization requires subject-disjoint validation.",
            "Performance varies substantially across individuals and electrode montages.",
        ],
    },
    "cognitive_workload": {
        "model_name": "Cognitive Workload (feature-based regressor/classifier)",
        "version": "0.1.0",
        "task": "workload_classification",
        "description": "Classifies low vs high cognitive workload from frontal/central EEG features.",
        "required_channels": ["Fp1", "Fp2", "Cz"],
        "required_sampling_rate": 200.0,
        "min_duration_sec": 60.0,
        "required_preprocessing": ["bandpass 1–40 Hz", "power-line notch"],
        "feature_definition": "frontal theta/beta power ratio + relative band powers + spectral entropy",
        "supported_conditions": "Controlled task vs rest recordings with matched mounting and artifact rejection",
        "limitations": [
            "Workload is not directly observable; labels depend on the experimental protocol.",
            "No inference about intelligence, personality or clinical state is supported.",
        ],
    },
}


class ModelRegistry:
    def __init__(self, root: Path = MODELS_DIR):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def installed(self, model_id: str) -> Optional[Dict[str, Any]]:
        d = self.root / model_id
        meta_path, eval_path, model_path = d / "metadata.json", d / "evaluation.json", d / "model.joblib"
        if not (meta_path.exists() and eval_path.exists() and model_path.exists()):
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            evaluation = json.loads(eval_path.read_text(encoding="utf-8"))
            return {"metadata": meta, "evaluation": evaluation, "path": model_path}
        except Exception:
            return None

    def describe(self) -> Dict[str, Any]:
        out = {}
        for mid, spec in MODEL_SPECS.items():
            inst = self.installed(mid)
            out[mid] = {
                **spec,
                "model_id": mid,
                "available": inst is not None,
                "installed_metadata": inst["metadata"] if inst else None,
                "validation_metrics": inst["evaluation"] if inst else None,
            }
        return out

    def compatibility(self, rec: Recording, model_id: str) -> Dict[str, Any]:
        spec = MODEL_SPECS.get(model_id)
        if spec is None:
            return {
                "model_id": model_id, "available": False, "prediction_unavailable": True,
                "incompatibility_reasons": [f"Model '{model_id}' is not a registered model"],
            }
        inst = self.installed(model_id)
        reasons: List[str] = []
        if inst is None:
            reasons.append("No trained and evaluated model is installed (capability not installed)")
        ch_names = [c.name for c in rec.metadata.channels]
        missing = [c for c in spec["required_channels"] if c not in ch_names]
        if missing:
            reasons.append(f"Missing required channels: {', '.join(missing)}")
        if rec.active_sampling_rate() < spec["required_sampling_rate"]:
            reasons.append(f"Sampling rate {rec.active_sampling_rate():g} Hz < required "
                           f"{spec['required_sampling_rate']:g} Hz")
        if rec.metadata.recording_duration < spec["min_duration_sec"]:
            reasons.append(f"Recording duration {rec.metadata.recording_duration:.1f} s < required "
                           f"{spec['min_duration_sec']:.0f} s")
        if rec.quality and rec.quality.overall_score is not None and rec.quality.overall_score < 60:
            reasons.append(f"Signal quality score {rec.quality.overall_score}/100 below minimum 60")
        return {
            "model_id": model_id,
            "model_name": spec["model_name"],
            "model_version": spec["version"],
            "task": spec["task"],
            "available": inst is not None,
            "prediction_unavailable": bool(reasons),
            "incompatibility_reasons": reasons,
            "required_channels": spec["required_channels"],
            "required_sampling_rate": spec["required_sampling_rate"],
            "min_duration_sec": spec["min_duration_sec"],
            "required_preprocessing": spec["required_preprocessing"],
            "validation_metrics": inst["evaluation"] if inst else None,
            "limitations": spec["limitations"],
        }

    def compatibility_report(self, rec: Recording) -> List[Dict[str, Any]]:
        return [self.compatibility(rec, mid) for mid in MODEL_SPECS]

    def predict(self, rec: Recording, model_id: str) -> Dict[str, Any]:
        report = self.compatibility(rec, model_id)
        if report["prediction_unavailable"]:
            return {
                "model_name": report["model_name"], "model_version": report["model_version"],
                "prediction_unavailable": True,
                "message": "Prediction unavailable — recording does not meet model requirements.",
                "incompatibility_reasons": report["incompatibility_reasons"],
                "model_info": report,
            }
        inst = self.installed(model_id)
        assert inst is not None
        bundle = joblib.load(inst["path"])
        from .features import extract_epoch_features
        feats = extract_epoch_features(rec, MODEL_SPECS[model_id]["required_channels"])
        X = np.array([[feats[k] for k in bundle["feature_names"]]], dtype=np.float64)
        if not np.all(np.isfinite(X)):
            return {
                "model_name": report["model_name"], "model_version": report["model_version"],
                "prediction_unavailable": True,
                "message": "Prediction unavailable — recording does not meet model requirements.",
                "incompatibility_reasons": ["Extracted features contain non-finite values"],
            }
        Xs = bundle["scaler"].transform(X)
        clf = bundle["model"]
        pred = str(clf.predict(Xs)[0])
        probs = None
        if hasattr(clf, "predict_proba"):
            p = clf.predict_proba(Xs)[0]
            probs = {str(c): round(float(v), 4) for c, v in zip(clf.classes_, p)}
        calibrated = bool(bundle.get("calibrated", False))
        return {
            "model_name": report["model_name"], "model_version": report["model_version"],
            "model_id": model_id,
            "prediction": pred,
            "confidence": max(probs.values()) if probs else None,
            "confidence_calibrated": calibrated,
            "class_probabilities": probs or {},
            "input_features": {k: round(float(v), 5) for k, v in feats.items()},
            "validation_metrics": inst["evaluation"],
            "explanation": ("Model output on extracted features only; a class probability is not "
                            "certainty about a person's mental or neurological state."),
            "prediction_unavailable": False,
        }

    def install(self, model_id: str, model_dir: Path) -> Dict[str, Any]:
        """Validate and install a trained model bundle into the registry."""
        if model_id not in MODEL_SPECS:
            raise ValueError(f"Unknown model id '{model_id}'")
        meta = json.loads((model_dir / "metadata.json").read_text(encoding="utf-8"))
        eval_data = json.loads((model_dir / "evaluation.json").read_text(encoding="utf-8"))
        if not (model_dir / "model.joblib").exists():
            raise ValueError("Model bundle missing model.joblib")
        dest = self.root / model_id
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(model_dir / "metadata.json", dest / "metadata.json")
        shutil.copy2(model_dir / "evaluation.json", dest / "evaluation.json")
        shutil.copy2(model_dir / "model.joblib", dest / "model.joblib")
        return {"model_id": model_id, "installed": True, "evaluation": eval_data}

    def remove(self, model_id: str) -> bool:
        dest = self.root / model_id
        if not dest.exists():
            return False
        shutil.rmtree(dest)
        return True


registry = ModelRegistry()
