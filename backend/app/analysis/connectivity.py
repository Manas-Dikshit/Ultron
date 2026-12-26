"""Functional connectivity and graph-theoretic network metrics.

Volume conduction, common referencing and artifactual synchronization are
confounds for all scalp EEG connectivity measures. These results describe
statistical dependencies between electrode time series, not anatomical or
causal connections.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy import signal as scipy_signal

from .spectral import finite


def bandpass(data: np.ndarray, sf: float, low: float, high: float, order: int = 4) -> np.ndarray:
    nyq = sf / 2.0
    if low <= 0 or high >= nyq or low >= high:
        raise ValueError(f"Frequency band ({low}, {high}) Hz invalid for sampling rate {sf} Hz")
    sos = scipy_signal.butter(order, [low / nyq, high / nyq], btype="bandpass", output="sos")
    return scipy_signal.sosfiltfilt(sos, data, axis=1)


class ConnectivityAnalysis:
    """Compute channel-by-channel functional connectivity matrices."""

    def __init__(self, signal_data: np.ndarray, sampling_rate: float,
                 channel_names: Optional[List[str]] = None):
        self.data = np.asarray(signal_data, dtype=np.float64)
        self.sf = float(sampling_rate)
        self.n_channels, self.n_samples = self.data.shape
        self.channel_names = channel_names or [f"Channel_{i+1}" for i in range(self.n_channels)]

    def _prepare(self, band: Optional[Tuple[float, float]]) -> np.ndarray:
        x = scipy_signal.detrend(self.data, axis=1)
        if band is not None:
            x = bandpass(x, self.sf, band[0], band[1])
        return x

    def pearson(self, band: Optional[Tuple[float, float]] = None) -> np.ndarray:
        x = self._prepare(band)
        std = x.std(axis=1, keepdims=True)
        safe = np.where(std > 0, std, 1.0)
        z = (x - x.mean(axis=1, keepdims=True)) / safe
        corr = (z @ z.T) / x.shape[1]
        np.fill_diagonal(corr, 1.0)
        return np.clip(corr, -1.0, 1.0)

    def _cross_spectra(self, x: np.ndarray, nperseg: int
                       ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return (frequencies, Pxx (ch, f), Sxy (ch, ch, f) complex)."""
        nperseg = max(32, min(int(nperseg), x.shape[1]))
        _, _, Z = scipy_signal.stft(x, fs=self.sf, window="hann",
                                    nperseg=nperseg, noverlap=nperseg // 2,
                                    axis=1, boundary=None, padded=False)
        # Z: (ch, f, t)
        n_ch, n_f, n_t = Z.shape
        Sxy = np.einsum("ift,jft->ijf", Z, np.conj(Z)) / n_t
        Pxx = np.real(np.diagonal(Sxy, axis1=0, axis2=1)).T  # (ch, f)
        return np.fft.rfftfreq(nperseg, 1.0 / self.sf)[:n_f], Pxx, Sxy

    def coherence(self, band: Optional[Tuple[float, float]] = None,
                  nperseg: Optional[int] = None) -> Tuple[np.ndarray, np.ndarray]:
        """Magnitude-squared coherence; returns (freqs, matrix of band-mean MSC)."""
        x = self._prepare(None)
        if nperseg is None:
            nperseg = int(min(x.shape[1], max(128, round(self.sf * 2))))
        f, Pxx, Sxy = self._cross_spectra(x, nperseg)
        lo, hi = (0.5, min(100.0, self.sf / 2 - 0.5)) if band is None else band
        mask = (f >= lo) & (f <= min(hi, self.sf / 2 - 0.5))
        if np.count_nonzero(mask) < 1:
            raise ValueError("Requested frequency band has no bins for this sampling rate")
        denom = Pxx[:, mask][:, None, :] * Pxx[:, mask][None, :, :]
        msc = (np.abs(Sxy[:, :, mask]) ** 2) / np.maximum(denom, 1e-20)
        mat = np.mean(msc, axis=2)
        np.fill_diagonal(mat, 1.0)
        return f[mask], np.clip(mat, 0.0, 1.0)

    def phase_based(self, method: str, band: Tuple[float, float],
                    nperseg: Optional[int] = None) -> np.ndarray:
        """PLV, PLI, wPLI or imaginary coherence in a frequency band."""
        if band is None:
            raise ValueError(f"{method} requires an explicit frequency band")
        x = bandpass(self._prepare(None), self.sf, band[0], band[1])
        if nperseg is None:
            nperseg = int(min(x.shape[1], max(128, round(self.sf * 2))))
        f, Pxx, Sxy = self._cross_spectra(x, nperseg)
        mask = (f >= band[0]) & (f <= min(band[1], self.sf / 2 - 0.5))
        if np.count_nonzero(mask) < 1:
            raise ValueError("Requested frequency band has no bins for this sampling rate")
        C = Sxy[:, :, mask]
        n = self.n_channels
        mat = np.eye(n)
        for i in range(n):
            for j in range(i + 1, n):
                z = C[i, j]
                if method == "plv":
                    v = float(np.abs(np.mean(z / np.maximum(np.abs(z), 1e-15))))
                elif method == "pli":
                    v = float(np.abs(np.mean(np.sign(np.imag(z)))))
                elif method == "wpli":
                    im = np.imag(z)
                    v = float(abs(np.sum(np.abs(im) * np.sign(im))) / np.maximum(np.sum(np.abs(im)), 1e-15))
                elif method == "imaginary_coherence":
                    denom = np.sqrt(Pxx[i, mask] * Pxx[j, mask])
                    v = float(np.abs(np.mean(np.imag(z) / np.maximum(denom, 1e-15))))
                else:
                    raise ValueError(f"Unknown phase method: {method}")
                mat[i, j] = mat[j, i] = float(np.clip(v, 0.0, 1.0))
        return mat

    def compute(self, method: str, band: Optional[Tuple[float, float]] = None,
                nperseg: Optional[int] = None) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        if method == "pearson":
            return self.pearson(band), None
        if method == "coherence":
            f, m = self.coherence(band, nperseg)
            return m, f
        if method in ("plv", "pli", "wpli", "imaginary_coherence"):
            if band is None:
                band = (8.0, 13.0)  # scientifically explicit default, reported in result
            return self.phase_based(method, band, nperseg), None
        raise ValueError(f"Unsupported connectivity method: {method}")


def _shortest_path_lengths(bin_adj: np.ndarray) -> List[Optional[int]]:
    """BFS shortest path lengths from every node; None if unreachable."""
    n = len(bin_adj)
    lengths: List[Optional[int]] = []
    for s in range(n):
        dist = [-1] * n
        dist[s] = 0
        queue = [s]
        for u in queue:
            for v in np.where(bin_adj[u])[0]:
                if dist[v] < 0:
                    dist[v] = dist[u] + 1
                    queue.append(int(v))
        lengths.extend([d if d > 0 else None for d in dist if d > 0])
    return lengths


def _clustering(bin_adj: np.ndarray, node: int) -> float:
    nbrs = np.where(bin_adj[node])[0]
    k = len(nbrs)
    if k < 2:
        return 0.0
    sub = bin_adj[np.ix_(nbrs, nbrs)]
    edges = int(np.count_nonzero(np.triu(sub, 1)))
    return edges / (k * (k - 1) / 2)


def graph_metrics(matrix: np.ndarray, channel_names: List[str], threshold: float = 0.3) -> Dict[str, Any]:
    """Weighted and binary graph metrics with explicit thresholding documentation."""
    n = len(channel_names)
    w = np.abs(np.asarray(matrix, dtype=float)).copy()
    np.fill_diagonal(w, 0.0)
    bin_adj = w > threshold
    density = float(np.count_nonzero(np.triu(bin_adj, 1)) / max(1, n * (n - 1) / 2))
    deg = bin_adj.sum(axis=1)
    strength = w.sum(axis=1)
    clustering = np.array([_clustering(bin_adj, i) for i in range(n)])
    paths = _shortest_path_lengths(bin_adj)
    reach = [p for p in paths if p is not None]
    global_eff = float(np.mean(1.0 / np.array(reach))) if reach else 0.0
    local_eff = []
    for i in range(n):
        nbrs = np.where(bin_adj[i])[0]
        if len(nbrs) < 2:
            local_eff.append(0.0)
            continue
        sub = bin_adj[np.ix_(nbrs, nbrs)]
        sp = _shortest_path_lengths(sub)
        r = [p for p in sp if p is not None]
        local_eff.append(float(np.mean(1.0 / np.array(r))) if r else 0.0)

    # Community structure via greedy modularity for modest channel counts
    if n <= 32:
        community = _greedy_modularity(w)
        community_method = "greedy modularity maximization"
    else:
        try:
            from sklearn.cluster import SpectralClustering
            labels = SpectralClustering(n_clusters=min(6, n // 4), affinity="precomputed",
                                        random_state=0, assign_labels="kmeans").fit_predict(
                np.clip(w + np.eye(n), 0, None))
            community = {channel_names[i]: int(labels[i]) for i in range(n)}
            community_method = "spectral clustering on weighted connectivity"
        except Exception:
            community = {name: 0 for name in channel_names}
            community_method = "unavailable"

    return {
        "threshold": threshold,
        "threshold_rule": f"binary edge if |weight| > {threshold}; diagonal excluded",
        "density": density,
        "node_degree": {channel_names[i]: int(deg[i]) for i in range(n)},
        "node_strength": {channel_names[i]: finite(strength[i]) for i in range(n)},
        "clustering_coefficient": {channel_names[i]: finite(clustering[i]) for i in range(n)},
        "mean_clustering": finite(float(np.mean(clustering))),
        "global_efficiency": global_eff,
        "local_efficiency": {channel_names[i]: finite(local_eff[i]) for i in range(n)},
        "communities": community,
        "community_method": community_method,
        "n_communities": len(set(community.values())),
    }


def _greedy_modularity(w: np.ndarray) -> Dict[str, int]:
    """Deterministic greedy modularity maximization on an undirected weighted graph."""
    n = len(w)
    total = float(w.sum())
    if total <= 0:
        return {f"Channel_{i+1}": 0 for i in range(n)}
    comm = list(range(n))

    def modularity(labels: List[int]) -> float:
        q = 0.0
        k = np.array([w[i].sum() for i in range(n)])
        for i in range(n):
            for j in range(n):
                if labels[i] == labels[j]:
                    q += w[i, j] - k[i] * k[j] / (2 * total)
        return q / (2 * total)

    best_q = modularity(comm)
    improved = True
    while improved and len(set(comm)) > 1:
        improved = False
        best_move = None
        for i in range(n):
            for c in set(comm):
                if c == comm[i]:
                    continue
                trial = list(comm)
                trial[i] = c
                q = modularity(trial)
                if q > best_q + 1e-10:
                    best_q = q
                    best_move = trial
        if best_move is not None:
            comm = best_move
            improved = True
    unique = sorted(set(comm))
    mapping = {c: k for k, c in enumerate(unique)}
    return {f"Channel_{i+1}": mapping[comm[i]] for i in range(n)}


def analyze_connectivity(
    data: np.ndarray, sf: float, channel_names: List[str],
    method: str = "pearson", band: Optional[Tuple[float, float]] = None,
    threshold: float = 0.3, channels: Optional[List[str]] = None,
    nperseg: Optional[int] = None,
) -> Dict[str, Any]:
    idxs = [channel_names.index(c) for c in channels if c in channel_names] if channels else list(range(len(channel_names)))
    if len(idxs) < 2:
        return {
            "available": False,
            "reason": "Functional connectivity requires at least 2 channels",
            "method": method,
        }
    sub = data[idxs]
    names = [channel_names[i] for i in idxs]
    ca = ConnectivityAnalysis(sub, sf, names)
    matrix, freqs = ca.compute(method, band, nperseg)
    graph = graph_metrics(matrix, names, threshold)
    # Strength ranking of unique edges
    edges = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            edges.append({"a": names[i], "b": names[j], "weight": finite(matrix[i, j])})
    edges.sort(key=lambda e: abs(e["weight"] or 0), reverse=True)
    return {
        "available": True,
        "method": method,
        "band_hz": list(band) if band else None,
        "channels": names,
        "matrix": [[finite(v) for v in row] for row in matrix],
        "frequencies": freqs.tolist() if freqs is not None else None,
        "threshold": threshold,
        "top_edges": edges[:30],
        "graph_metrics": graph,
        "units": "dimensionless ([-1, 1] for Pearson; [0, 1] for coherence/phase)",
        "limitations": [
            "Volume conduction and a common reference can inflate zero-lag connectivity.",
            "Functional connectivity is statistical dependence, not anatomical connectivity or causal communication.",
            "No clinical or diagnostic interpretation is implied.",
        ],
    }
