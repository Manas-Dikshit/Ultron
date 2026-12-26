"""Reproducible, subject-wise validated ML training pipeline (scikit-learn)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, balanced_accuracy_score, cohen_kappa_score,
    confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score,
)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from ..core.config import ULTRON_VERSION
from .registry import MODEL_SPECS, ModelRegistry


def build_classifier(kind: str, random_state: int = 42):
    if kind == "logistic_regression":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=random_state))
    if kind == "svm":
        return make_pipeline(StandardScaler(), SVC(kernel="rbf", probability=True, random_state=random_state))
    if kind == "random_forest":
        return RandomForestClassifier(n_estimators=200, random_state=random_state, n_jobs=1)
    if kind == "gradient_boosting":
        return GradientBoostingClassifier(n_estimators=100, random_state=random_state)
    if kind == "lda":
        return make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
    raise ValueError(f"Unsupported model kind '{kind}'")


def evaluate_predictions(y_true, y_pred, y_prob=None) -> Dict[str, Any]:
    labels = sorted(set(map(str, y_true)))
    out: Dict[str, Any] = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "f1_macro": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "precision_macro": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        "cohens_kappa": float(cohen_kappa_score(y_true, y_pred)),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        "labels": labels,
        "n_samples": int(len(y_true)),
    }
    if y_prob is not None and len(labels) == 2:
        try:
            pos = list(y_prob.shape)[1] - 1
            out["roc_auc"] = float(roc_auc_score((np.asarray(y_true) == labels[1]).astype(int), y_prob[:, pos]))
        except Exception:
            pass
    return out


def train_from_csv(
    csv_path: Path,
    model_id: str,
    classifier: str = "logistic_regression",
    subject_column: str = "subject",
    label_column: str = "label",
    seed: int = 42,
    test_fraction: float = 0.25,
    registry: Optional[ModelRegistry] = None,
) -> Dict[str, Any]:
    """Train and evaluate on a feature CSV with explicit subject identifiers.

    Prevents leakage: train/test split and cross-validation are grouped by subject.
    """
    if model_id not in MODEL_SPECS:
        raise ValueError(f"Unknown model id '{model_id}'")
    df = pd.read_csv(csv_path)
    if subject_column not in df.columns or label_column not in df.columns:
        raise ValueError(f"Dataset must include '{subject_column}' and '{label_column}' columns")
    feature_cols = [c for c in df.columns if c not in (subject_column, label_column)]
    if len(feature_cols) < 2:
        raise ValueError("Dataset has fewer than 2 feature columns")
    df = df.dropna(subset=[subject_column, label_column] + feature_cols)
    if df[label_column].nunique() < 2:
        raise ValueError("Dataset requires at least 2 distinct class labels")
    n_subjects = df[subject_column].nunique()
    if n_subjects < 2:
        raise ValueError("Subject-wise validation requires at least 2 distinct subjects")

    X = df[feature_cols].to_numpy(dtype=np.float64)
    y = df[label_column].astype(str).to_numpy()
    groups = df[subject_column].astype(str).to_numpy()

    splitter = GroupShuffleSplit(n_splits=1, test_size=test_fraction, random_state=seed)
    train_idx, test_idx = next(splitter.split(X, y, groups))
    # Verify no subject overlap
    if set(groups[train_idx]) & set(groups[test_idx]):
        raise RuntimeError("Subject-disjoint split failed")
    X_tr, y_tr, g_tr = X[train_idx], y[train_idx], groups[train_idx]
    X_te, y_te = X[test_idx], y[test_idx]

    # Subject-wise cross-validation on training subjects
    n_splits = min(5, len(set(g_tr)))
    cv_pred, cv_true, cv_prob = [], [], []
    if n_splits >= 2:
        gkf = GroupKFold(n_splits=n_splits)
        for a, b in gkf.split(X_tr, y_tr, g_tr):
            clf = build_classifier(classifier, seed)
            clf.fit(X_tr[a], y_tr[a])
            cv_pred.extend(clf.predict(X_tr[b]))
            cv_true.extend(y_tr[b])
    cv_metrics = evaluate_predictions(cv_true, cv_pred) if cv_true else None

    final_scaler = StandardScaler().fit(X_tr)
    final_clf = build_classifier(classifier, seed)
    final_clf.fit(final_scaler.transform(X_tr), y_tr)
    y_pred = final_clf.predict(final_scaler.transform(X_te))
    y_prob = final_clf.predict_proba(final_scaler.transform(X_te)) if hasattr(final_clf, "predict_proba") else None
    test_metrics = evaluate_predictions(y_te, y_pred, y_prob)

    spec = MODEL_SPECS[model_id]
    model_dir = (registry.root / "_staging" / uuid.uuid4().hex) if registry else Path("temp/model_staging")
    model_dir.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model": final_clf,
        "scaler": final_scaler,
        "feature_names": feature_cols,
        "classifier": classifier,
        "trained_at": __import__("datetime").datetime.now().isoformat(),
    }
    joblib.dump(bundle, model_dir / "model.joblib")
    metadata = {
        "model_name": spec["model_name"],
        "model_version": spec["version"],
        "model_id": model_id,
        "task": spec["task"],
        "classifier": classifier,
        "feature_names": feature_cols,
        "required_channels": spec["required_channels"],
        "required_sampling_rate": spec["required_sampling_rate"],
        "required_preprocessing": spec["required_preprocessing"],
        "training_dataset": Path(csv_path).name,
        "n_subjects": int(n_subjects),
        "n_samples": int(len(X)),
        "supported_conditions": spec["supported_conditions"],
        "known_limitations": spec["limitations"] + [
            "Trained on the supplied labeled feature dataset; generalization outside its "
            "recording conditions, subjects and preprocessing is unverified.",
        ],
        "ultron_version": ULTRON_VERSION,
        "random_seed": seed,
    }
    evaluation = {
        "validation_scheme": f"Subject-disjoint held-out test ({len(set(groups[test_idx]))} subjects) "
                             f"+ {n_splits}-fold GroupKFold CV on training subjects",
        "subject_overlap_between_train_and_test": False,
        "cross_validation": cv_metrics,
        "held_out_test": test_metrics,
        "calibrated": classifier in ("logistic_regression", "svm"),
    }
    (model_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (model_dir / "evaluation.json").write_text(json.dumps(evaluation, indent=2), encoding="utf-8")
    if registry:
        registry.install(model_id, model_dir)
    return {"metadata": metadata, "evaluation": evaluation, "model_dir": str(model_dir)}
