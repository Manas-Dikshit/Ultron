"""Shared feature extraction for ML training and inference (no train/serve skew)."""

from __future__ import annotations

from typing import Dict, List

import numpy as np

from ..analysis.spectral import FrequencyAnalysis
from ..analysis.statistics import StatisticalFeatures
from ..core.config import FREQUENCY_BANDS


def extract_features_from_array(data: np.ndarray, sf: float,
                                channel_names: List[str],
                                required_channels: List[str]) -> Dict[str, float]:
    """Compute documented spectral/statistical features for required channels."""
    fa = FrequencyAnalysis(np.asarray(data, dtype=np.float64), sf)
    names = list(channel_names)
    feats: Dict[str, float] = {}
    for ch in required_channels:
        if ch not in names:
            continue
        i = names.index(ch)
        f, psd = fa.channel_psd(i, max_bins=500)
        bp = fa.compute_all_band_powers(f, psd, FREQUENCY_BANDS)
        x = data[i]
        for band in FREQUENCY_BANDS:
            feats[f"{ch}_{band}_rel"] = bp.get(f"{band}_relative", 0.0)
            feats[f"{ch}_{band}_logpower"] = float(np.log10(max(bp.get(band, 0.0), 1e-6)))
        feats[f"{ch}_spectral_entropy"] = fa.compute_spectral_entropy(f, psd) or 0.0
        feats[f"{ch}_aperiodic_exponent"] = fa.compute_spectral_slope(f, psd) or 0.0
        hj = StatisticalFeatures.compute_hjorth_parameters(x)
        feats[f"{ch}_hjorth_mobility"] = hj["mobility"]
        feats[f"{ch}_hjorth_complexity"] = hj["complexity"]
        feats[f"{ch}_rms"] = StatisticalFeatures.compute_rms(x)
        feats[f"{ch}_permutation_entropy"] = StatisticalFeatures.compute_permutation_entropy(x) or 0.0
    return feats


def extract_epoch_features(rec, required_channels: List[str]) -> Dict[str, float]:
    data = rec.processed_data()
    sf = rec.active_sampling_rate()
    names = rec.active_channel_names()
    return extract_features_from_array(np.asarray(data, dtype=np.float64), sf, names, required_channels)
