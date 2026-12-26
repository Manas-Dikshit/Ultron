"""Ultron - Brain Signal Intelligence Platform - Analysis Service"""

import numpy as np
from typing import Optional, List, Dict, Any, Tuple
from scipy import signal as scipy_signal
from scipy.fft import fft, ifft
from scipy.stats import skew, kurtosis
from mne.filter import filter_data as mne_filter
import warnings

from ...core.types import (
    AnalysisResult, QualityAssessment, SpectralAnalysis,
    ConnectivityMatrix, QualityFlag, ChannelInfo, RecordingMetadata,
    AnalysisRequest
)


class FrequencyAnalysis:
    """Frequency domain analysis including FFT, PSD, and band power."""
    
    def __init__(self, signal_data: np.ndarray, sampling_rate: float):
        self.signal_data = signal_data
        self.sampling_rate = sampling_rate
        self.n_channels = signal_data.shape[0]
        self.n_samples = signal_data.shape[1]
        self.nyquist = sampling_rate / 2.0
    
    def compute_fft(self, channel_idx: Optional[int] = None) -> Tuple[np.ndarray, np.ndarray]:
        """Compute Fast Fourier Transform.
        
        Returns:
            frequencies: Array of frequency bins
            fft_magnitude: Magnitude spectrum
        """
        if channel_idx is not None:
            data = self.signal_data[channel_idx]
        else:
            # Use first channel for single-channel analysis
            data = self.signal_data[0]
        
        # Compute FFT
        fft_result = fft(data - np.mean(data))
        
        # Compute magnitudes
        magnitude = np.abs(fft_result[:len(data)//2])
        
        # Frequency bins
        frequencies = np.fft.fftfreq(len(data), 1/self.sampling_rate)[:len(data)//2]
        
        return frequencies, magnitude
    
    def compute_psd_welch(self, 
                          channel_idx: Optional[int] = None,
                          window: str = 'hanning',
                          nperseg: Optional[int] = None) -> Tuple[np.ndarray, np.ndarray]:
        """Compute Power Spectral Density using Welch's method.
        
        Returns:
            frequencies: Frequency bins
            psd: Power spectral density
        """
        if channel_idx is not None:
            data = self.signal_data[channel_idx]
        else:
            data = self.signal_data[0]
        
        if nperseg is None:
            nperseg = min(self.n_samples // 2, 256)
        
        # Welch's method - simple implementation
        # Split into segments and compute averaged periodograms
        nperseg = min(nperseg, self.n_samples)
        step = nperseg // 2
        
        n_segments = (self.n_samples - nperseg) // step + 1
        
        psd_total = np.zeros(nperseg // 2 + 1)
        count = 0
        
        for i in range(n_segments):
            start = i * step
            end = start + nperseg
            segment = data[start:end]
            
            # Apply window
            if window == 'hanning':
                window_func = np.hanning(nperseg)
            elif window == 'hamming':
                window_func = np.hamming(nperseg)
            elif window == 'blackman':
                window_func = np.blackman(nperseg)
            else:
                window_func = np.hanning(nperseg)
            
            # FFT of windowed segment
            fft_seg = fft(segment * window_func)
            magnitude = np.abs(fft_seg[:len(fft_seg)//2])
            
            # Power spectral density
            psd = magnitude ** 2 / (self.sampling_rate * nperseg * 0.5)
            psd_total += psd
            count += 1
        
        if count > 0:
            psd_total /= count
        
        frequencies = np.fft.fftfreq(nperseg, 1/self.sampling_rate)[:nperseg//2 + 1]
        
        return frequencies, psd_total
    
    def compute_band_power(
        self,
        frequencies: np.ndarray,
        psd: np.ndarray,
        band: Tuple[float, float],
        relative: bool = False
    ) -> float:
        """Compute absolute or relative band power.
        
        Args:
            frequencies: Frequency bins
            psd: Power spectral density
            band: (low_freq, high_freq) tuple
            relative: If True, compute relative to total power
            
        Returns:
            Band power in units of the signal
        """
        low, high = band
        
        # Find frequency indices within band
        idx_band = np.where((frequencies >= low) & (frequencies <= high))[0]
        
        if len(idx_band) == 0:
            return 0.0
        
        band_power = np.trapz(psd[idx_band], frequencies[idx_band])
        
        if relative:
            # Compute total power across all frequencies
            total_power = np.trapz(psd, frequencies)
            if total_power > 0:
                return band_power / total_power
            return 0.0
        
        return band_power
    
    def compute_all_band_powers(
        self,
        frequencies: np.ndarray,
        psd: np.ndarray,
        bands: Optional[Dict[str, Tuple[float, float]]] = None
    ) -> Dict[str, float]:
        """Compute power for all standard EEG bands.
        
        Returns:
            Dict mapping band names to absolute band power
        """
        if bands is None:
            bands = {
                "delta": (0.5, 4.0),
                "theta": (4.0, 8.0),
                "alpha": (8.0, 13.0),
                "beta": (13.0, 30.0),
                "gamma": (30.0, 100.0),
            }
        
        band_powers = {}
        total_power = 0.0
        
        for band_name, band_range in bands.items():
            # Ensure frequencies are within range
            bp = self.compute_band_power(frequencies, psd, band_range, relative=False)
            band_powers[band_name] = bp
            total_power += bp
        
        # Compute relative powers
        if total_power > 0:
            for band_name in band_powers:
                band_powers[f"{band_name}_rel"] = band_powers[band_name] / total_power
        
        return band_powers
    
    def compute_dominant_frequency(
        self,
        frequencies: np.ndarray,
        psd: np.ndarray,
    ) -> float:
        """Compute the dominant frequency (frequency with highest power)."""
        idx = np.argmax(psd)
        return float(frequencies[idx])
    
    def compute_peak_frequency(
        self,
        frequencies: np.ndarray,
        psd: np.ndarray,
    ) -> float:
        """Compute the peak frequency - the frequency at the peak of the PSD.
        
        Uses parabolic interpolation for better precision.
        """
        idx = np.argmax(psd)
        
        if idx == 0 or idx >= len(psd) - 1:
            return float(frequencies[idx])
        
        # Parabolic interpolation
        y0 = psd[idx - 1]
        y1 = psd[idx]
        y2 = psd[idx + 1]
        
        if y1 <= y0 and y1 <= y2:
            # Peak at edge, use quadratic fit
            # f_peak = f + (y2 - y0) / (2 * (2*y1 - y2 - y0)) * df
            df = frequencies[1] - frequencies[0]
            if y0 + y2 - 2*y1 != 0:
                peak_offset = (y2 - y0) / (2 * (2*y1 - y2 - y0)) * df
            else:
                peak_offset = 0
        else:
            # Peak is at maximum
            peak_offset = (y2 - y0) / (4 * y1 - 2 * y0 - 2 * y2) * (frequencies[1] - frequencies[0])
        
        peak_freq = frequencies[idx] + peak_offset
        return float(peak_freq)
    
    def compute_spectral_centroid(
        self,
        frequencies: np.ndarray,
        psd: np.ndarray
    ) -> Optional[float]:
        """Compute spectral centroid - the 'center of mass' of the spectrum."""
        if np.sum(psd) == 0:
            return None
        
        centroid = np.sum(frequencies * psd) / np.sum(psd)
        return float(centroid)
    
    def compute_spectral_bandwidth(
        self,
        frequencies: np.ndarray,
        psd: np.ndarray,
        centroid: Optional[float] = None
    ) -> Optional[float]:
        """Compute spectral bandwidth - spread of the spectrum."""
        if centroid is None:
            centroid = self.compute_spectral_centroid(frequencies, psd)
        
        if centroid is None or np.sum(psd) == 0:
            return None
        
        bandwidth = np.sqrt(np.sum((frequencies - centroid) ** 2 * psd) / np.sum(psd))
        return float(bandwidth)
    
    def compute_spectral_entropy(
        self,
        frequencies: np.ndarray,
        psd: np.ndarray,
        n_bins: int = 10
    ) -> Optional[float]:
        """Compute spectral entropy - measures spectral uniformity."""
        if np.sum(psd) == 0:
            return None
        
        # Normalize PSD to get probability distribution
        p = psd / np.sum(psd)
        
        # Avoid log(0)
        p = np.where(p > 0, p, 1e-10)
        
        # Compute entropy: H = -sum(p * log(p))
        entropy = -np.sum(p * np.log(p))
        
        # Normalize by maximum possible entropy (log(n_bins))
        max_entropy = np.log(n_bins)
        
        if max_entropy > 0:
            entropy = entropy / max_entropy
        
        return float(entropy)
    
    def compute_spectral_slope(
        self,
        frequencies: np.ndarray,
        psd: np.ndarray
    ) -> Optional[float]:
        """Compute spectral slope - the slope of log(PSD) vs log(frequency).
        
        Returns the slope in dB/octave or dB/decade depending on frequency scaling.
        """
        # Filter out zero/negative PSD values
        mask = psd > 0
        if np.sum(mask) < 2:
            return None
        
        log_f = np.log(frequencies[mask])
        log_psd = np.log(psd[mask])
        
        # Linear regression: slope = (n*sum(xy) - sum(x)*sum(y)) / (n*sum(x^2) - (sum(x))^2)
        n = len(log_f)
        if n < 2:
            return None
        
        sum_x = np.sum(log_f)
        sum_y = np.sum(log_psd)
        sum_xy = np.sum(log_f * log_psd)
        sum_x2 = np.sum(log_f ** 2)
        
        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x ** 2)
        
        return float(slope)


class TimeFrequencyAnalysis:
    """Time-frequency analysis using STFT and wavelet transforms."""
    
    def __init__(self, signal_data: np.ndarray, sampling_rate: float):
        self.signal_data = signal_data
        self.sampling_rate = sampling_rate
        self.n_channels = signal_data.shape[0]
        self.n_samples = signal_data.shape[1]
    
    def compute_stft(
        self,
        channel_idx: Optional[int] = None,
        nperseg: int = 256,
        noverlap: Optional[int] = None,
        nfft: Optional[int] = None
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Compute Short-Time Fourier Transform.
        
        Returns:
            frequencies: Frequency bins
            times: Time bins
            Zxx: Complex STFT values (n_freqs x n_times)
        """
        if channel_idx is not None:
            data = self.signal_data[channel_idx]
        else:
            data = self.signal_data[0]
        
        if noverlap is None:
            noverlap = nperseg // 2
        
        # Use scipy's STFT
        frequencies, times, Zxx = scipy_signal.stft(
            data,
            fs=self.sampling_rate,
            window='hann',
            nperseg=nperseg,
            noverlap=noverlap,
            nfft=nfft
        )
        
        return frequencies, times, np.abs(Zxx)
    
    def compute_cwt(
        self,
        channel_idx: Optional[int] = None,
        wavelet: str = 'morlet',
        widths: Optional[List[float]] = None
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Continuous Wavelet Transform.
        
        Returns:
            frequencies: Equivalent frequency axis
            times: Time axis
            powers: Wavelet power spectrum
        """
        if channel_idx is not None:
            data = self.signal_data[channel_idx]
        else:
            data = self.signal_data[0]
        
        if widths is None:
            # Default widths for morlet wavelet
            widths = np.arange(2, 128, 2)
        
        try:
            from scipy.signal import cwt
            from scipy.morlet import morlet
            
            # Compute CWT
            powers = np.zeros((len(widths), len(data)))
            for i, width in enumerate(widths):
                wavelet_func = morlet(self.n_samples, omega=width)
                # Convolution approach
                from scipy.signal import convolve
                # Actually use scipy.signal.cwt
                result = cwt(data, morlet, widths[i])
                powers[i] = np.abs(result)
            
            # Convert widths to frequencies
            # For morlet wavelet: center frequency f = center / width
            # With omega=width, the center freq is approximately 1/(2*pi*width) * fs
            # Simplified: frequencies proportional to 1/widths
            frequencies = self.sampling_rate / (2 * np.pi * widths)
            
            return frequencies, np.arange(len(data)) / self.sampling_rate, powers
            
        except ImportError:
            import warnings
            warnings.warn("Wavelet transform requires additional dependencies")
            return np.array([]), np.array([]), np.array([])


class StatisticalFeatures:
    """Statistical feature extraction from EEG signals."""
    
    @staticmethod
    def compute_mean(signal_data: np.ndarray) -> float:
        """Compute mean amplitude."""
        return float(np.mean(signal_data))
    
    @staticmethod
    def compute_median(signal_data: np.ndarray) -> float:
        """Compute median amplitude."""
        return float(np.median(signal_data))
    
    @staticmethod
    def compute_variance(signal_data: np.ndarray) -> float:
        """Compute variance."""
        return float(np.var(signal_data))
    
    @staticmethod
    def compute_std(signal_data: np.ndarray) -> float:
        """Compute standard deviation."""
        return float(np.std(signal_data))
    
    @staticmethod
    def compute_rms(signal_data: np.ndarray) -> float:
        """Compute root mean square."""
        return float(np.sqrt(np.mean(signal_data ** 2)))
    
    @staticmethod
    def compute_peak_to_peak(signal_data: np.ndarray) -> float:
        """Compute peak-to-peak amplitude."""
        return float(np.ptp(signal_data))
    
    @staticmethod
    def compute_skewness(signal_data: np.ndarray) -> float:
        """Compute skewness."""
        return float(skew(signal_data))
    
    @staticmethod
    def compute_kurtosis(signal_data: np.ndarray) -> float:
        """Compute kurtosis."""
        return float(kurtosis(signal_data))
    
    @staticmethod
    def compute_zero_crossing_rate(signal_data: np.ndarray, 
                                   normalize: bool = True) -> float:
        """Compute zero-crossing rate.
        
        Counts how many times the signal crosses zero.
        """
        # Differentiate signal
        diff = np.diff(signal_data)
        
        # Count sign changes
        sign_changes = np.where(np.diff(np.signbit(diff)))[0]
        
        n_zc = len(sign_changes)
        
        if normalize and len(signal_data) > 0:
            # Normalize by number of samples
            n_zc = n_zc / len(signal_data)
        
        return float(n_zc)
    
    @staticmethod
    def compute_hjorth_parameters(signal_data: np.ndarray) -> Dict[str, float]:
        """Compute Hjorth mobility and complexity parameters.
        
        Hjorth parameters describe the signal in terms of:
        - Activity (variance)
        - Mobility (derivative variance ratio)
        - Complexity (mobility ratio of derivative vs second derivative)
        """
        # Activity
        activity = np.var(signal_data)
        
        # First derivative
        if len(signal_data) > 1:
            derivative = np.diff(signal_data)
        else:
            derivative = signal_data
        
        mobility = np.sqrt(np.var(derivative) / activity) if activity > 0 else 0
        
        # Second derivative
        if len(signal_data) > 2:
            second_derivative = np.diff(np.diff(signal_data))
        else:
            second_derivative = derivative
        
        # Complexity
        if np.var(second_derivative) > 0:
            complexity = np.sqrt(np.var(derivative) / np.var(second_derivative))
        else:
            complexity = 0
        
        return {
            "activity": activity,
            "mobility": mobility,
            "complexity": complexity
        }
    
    @staticmethod
    def compute_approximate_entropy(
        signal_data: np.ndarray,
        m: int = 2,
        r: Optional[float] = None
    ) -> Optional[float]:
        """Compute Approximate Entropy (ApEn).
        
        Measures the regularity/complexity of time series data.
        Higher ApEn = more complex/less predictable signal.
        """
        try:
            n = len(signal_data)
            if n < 2 * m + 2:
                return None
            
            if r is None:
                # Default: 0.2 * standard deviation
                r = 0.2 * np.std(signal_data)
            
            # Build comparison vectors
            xm = []
            for i in range(n - m + 1):
                xm.append(signal_data[i:i+m])
            
            # Count matches for length m
            def _maxdist(x, y):
                return max([abs(a-b) for a,b in zip(x,y)])
            
            # Count patterns of length m
            cx = 0  # count of patterns within r
            for i in range(n - m + 1):
                matches = 0
                for j in range(n - m + 1):
                    if i != j and _maxdist(xm[i], xm[j]) <= r:
                        matches += 1
                cx += matches / (n - m + 1)
            
            # Count patterns of length m+1
            xm1 = []
            for i in range(n - m):
                xm1.append(signal_data[i:i+m+1])
            
            cy = 0
            for i in range(n - m):
                matches = 0
                for j in range(n - m):
                    if i != j and _maxdist(xm1[i], xm1[j]) <= r:
                        matches += 1
                cy += matches / (n - m)
            
            # Avoid log(0)
            if cx > 0 and cy > 0:
                apen = np.log(cx / cy)
            else:
                apen = 0
            
            return float(apen)
            
        except Exception:
            import warnings
            warnings.warn("Approximate entropy computation failed")
            return None
    
    @staticmethod
    def compute_sample_entropy(
        signal_data: np.ndarray,
        m: int = 2,
        r: Optional[float] = None
    ) -> Optional[float]:
        """Compute Sample Entropy (SEn).
        
        Similar to Approximate Entropy but with stricter criteria.
        Lower Sample Entropy = more regular/ predictable signal.
        """
        try:
            n = len(signal_data)
            if n < 2 * m + 2:
                return None
            
            if r is None:
                r = 0.2 * np.std(signal_data)
            
            # Build comparison vectors for length m
            def _maxdist(x, y):
                return max([abs(a-b) for a,b in zip(x,y)])
            
            # Count patterns
            b = 0  # count of matches for m+1
            a = 0  # count of matches for m
            
            for i in range(n - m):
                # Count matches for length m+1
                matches_m1 = 0
                for j in range(n - m):
                    if i != j:
                        if _maxdist(signal_data[i:i+m+1], signal_data[j:j+m+1]) <= r:
                            matches_m1 += 1
                
                # Count matches for length m
                matches_m = 0
                for j in range(n - m + 1):
                    if i != j:
                        if _maxdist(signal_data[i:i+m], signal_data[j:j+m]) <= r:
                            matches_m += 1
                
                if matches_m > 0:
                    a += np.log(matches_m / (n - m + 1))
                if matches_m1 > 0:
                    b += np.log(matches_m1 / (n - m))
            
            if a > 0 and b > 0:
                s_en = -np.log(b / a)
            else:
                s_en = 0
            
            return float(s_en)
            
        except Exception:
            import warnings
            warnings.warn("Sample entropy computation failed")
            return None


class ConnectivityAnalysis:
    """Functional connectivity analysis between EEG channels."""
    
    def __init__(self, signal_data: np.ndarray, sampling_rate: float):
        self.signal_data = signal_data
        self.sampling_rate = sampling_rate
        self.n_channels = signal_data.shape[0]
        self.n_samples = signal_data.shape[1]
    
    def compute_pearson_correlation(
        self,
        frequency_band: Optional[Tuple[float, float]] = None
    ) -> Tuple[np.ndarray, List[str]]:
        """Compute Pearson correlation matrix between channels.
        
        Returns:
            correlation_matrix: n_channels x n_channels matrix
            channel_names: List of channel names
        """
        # If frequency band specified, filter first
        if frequency_band is not None:
            low, high = frequency_band
            nyquist = self.sampling_rate / 2.0
            
            # Design bandpass filter
            from scipy.signal import butter, sosfilt
            low_norm = low / nyquist
            high_norm = min(high / nyquist, 0.99)
            
            if low_norm >= high_norm:
                # Return identity matrix if band is invalid
                import warnings
                warnings.warn("Invalid frequency band for correlation")
                identity = np.eye(self.n_channels)
                return identity, [f"Channel_{i+1}" for i in range(self.n_channels)]
            
            sos = butter(4, [low_norm, high_norm], btype='band', output='sos')
            filtered_data = np.zeros_like(self.signal_data)
            
            for ch in range(self.n_channels):
                filtered_data[ch] = sosfilt(sos, self.signal_data[ch])
            analysis_data = filtered_data
        else:
            analysis_data = self.signal_data
        
        # Compute Pearson correlation
        # np.corrcoef expects (n_variables, n_observations) shape
        # So we transpose: channels x samples -> samples x channels
        correlation_matrix = np.corrcoef(analysis_data.T)
        
        channel_names = [f"Channel_{i+1}" for i in range(self.n_channels)]
        
        return correlation_matrix, channel_names
    
    def compute_coherence(
        self,
        frequency_band: Optional[Tuple[float, float]] = None,
        method: str = 'magnitude_squared',
        nperseg: int = 256,
        noverlap: Optional[int] = None
    ) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """Compute magnitude-squared coherence between channels.
        
        Coherence measures the linear relationship between two signals in 
        the frequency domain. Range: 0 to 1.
        """
        if noverlap is None:
            noverlap = nperseg // 2
        
        # If frequency band specified, we'll compute PSD and derive coherence
        if frequency_band is not None:
            low, high = frequency_band
            
            # Compute PSD for all channels using Welch
            freqs, psds = [], []
            for ch in range(self.n_channels):
                freqs_ch, psd_ch = self._welch_psd(self.signal_data[ch], nperseg, noverlap)
                freqs.append(freqs_ch)
                psds.append(psd_ch)
            
            # Find frequency indices within band
            freq_mask = [(f >= low) & (f <= high) for f in freqs]
            
            # Compute coherence matrix
            coherence_matrix = np.eye(self.n_channels)
            
            for ch1 in range(self.n_channels):
                for ch2 in range(ch1 + 1, self.n_channels):
                    # Get intersecting frequencies
                    common_mask = freq_mask[ch1] & freq_mask[ch2]
                    if np.sum(common_mask) > 2:
                        # Magnitude-squared coherence
                        p1 = psds[ch1][common_mask]
                        p2 = psds[ch2][common_mask]
                        
                        # Need cross-spectrum - simplified approximation
                        # In practice, use csd (cross-spectral density)
                        # Here we use magnitude-squared coherence formula
                        p12 = np.sqrt(p1 * p2)  # approximate
                        
                        if np.sum(p1 * p2) > 0:
                            coh = np.abs(p12) ** 2 / (p1 * p2 + 1e-10)
                            coherence_matrix[ch1, ch2] = np.mean(coh)
                            coherence_matrix[ch2, ch1] = np.mean(coh)
            
            channel_names = [f"Channel_{i+1}" for i in range(self.n_channels)]
            return coherence_matrix, channel_names
        else:
            # Full spectrum coherence - simplified
            # Compute CSD-based coherence for all frequency pairs
            # This is a placeholder for full implementation
            freqs = np.fft.fftfreq(self.n_samples, 1/self.sampling_rate)[:self.n_samples//2]
            
            coherence_matrix = np.eye(self.n_channels)
            channel_names = [f"Channel_{i+1}" for i in range(self.n_channels)]
            
            return coherence_matrix, channel_names
    
    def _welch_psd(self, data: np.ndarray, nperseg: int, noverlap: int) -> Tuple[np.ndarray, np.ndarray]:
        """Compute Welch PSD for a single channel."""
        from scipy.signal import welch
        
        freqs, psd = welch(
            data,
            fs=self.sampling_rate,
            window='hann',
            nperseg=nperseg,
            noverlap=noverlap,
            scaling='density'
        )
        
        return freqs, psd
    
    def compute_phase_locking_value(
        self,
        frequency_band: Optional[Tuple[float, float]] = None
    ) -> np.ndarray:
        """Compute Phase-Locking Value (PLV) between channels.
        
        PLV measures the consistency of phase differences between signals.
        Range: 0 to 1, where 1 means perfectly locked phases.
        """
        # Use full signal or filtered
        if frequency_band is not None:
            low, high = frequency_band
            nyquist = self.sampling_rate / 2.0
            
            if low >= high or low <= 0:
                # Return identity
                import warnings
                warnings.warn("Invalid frequency band for PLV")
                return np.eye(self.n_channels)
            
            # Bandpass filter
            from scipy.signal import butter, sosfilt, hilbert
            
            low_norm = max(low / nyquist, 0.001)
            high_norm = min(high / nyquist, 0.999)
            
            sos = butter(4, [low_norm, high_norm], btype='band', output='sos')
            
            # Filter signals
            filtered = np.zeros_like(self.signal_data)
            for ch in range(self.n_channels):
                filtered[ch] = sosfilt(sos, self.signal_data[ch])
        else:
            filtered = self.signal_data
        
        # Compute Hilbert transform to get instantaneous phases
        from scipy.signal import hilbert
        
        phases = np.angle(hilbert(filtered, axis=1))
        
        # Compute phase differences between all channel pairs
        plv_matrix = np.eye(self.n_channels)
        
        for ch1 in range(self.n_channels):
            for ch2 in range(ch1 + 1, self.n_channels):
                # Phase difference
                phase_diff = phases[ch1] - phases[ch2]
                
                # PLV = |mean(exp(i * phase_diff))|
                plv = np.abs(np.mean(np.exp(1j * phase_diff)))
                
                plv_matrix[ch1, ch2] = plv
                plv_matrix[ch2, ch1] = plv
        
        return plv_matrix


class AnalysisEngine:
    """Main analysis engine that orchestrates various analyses."""
    
    def __init__(self, signal_data: np.ndarray, sampling_rate: float,
                 channel_names: List[str], metadata: RecordingMetadata):
        self.signal_data = signal_data
        self.sampling_rate = sampling_rate
        self.n_channels = signal_data.shape[0]
        self.n_samples = signal_data.shape[1]
        self.channel_names = channel_names
        self.metadata = metadata
        
        # Initialize sub-analyzers
        self.freq_analysis = FrequencyAnalysis(signal_data, sampling_rate)
        self.time_freq_analysis = TimeFrequencyAnalysis(signal_data, sampling_rate)
        self.stats = StatisticalFeatures()
        self.connectivity = ConnectivityAnalysis(signal_data, sampling_rate)
    
    def run_frequency_analysis(self, 
                               channels: Optional[List[int]] = None,
                               bands: Optional[Dict[str, Tuple[float, float]]] = None) -> Dict[str, Any]:
        """Run complete frequency domain analysis."""
        if channels is None:
            channels = list(range(self.n_channels))
        
        if bands is None:
            bands = {
                "delta": (0.5, 4.0),
                "theta": (4.0, 8.0),
                "alpha": (8.0, 13.0),
                "beta": (13.0, 30.0),
                "gamma": (30.0, 100.0),
            }
        
        results = {
            "spectral_analyses": {},
            "band_powers": {},
            "dominant_frequencies": {},
            "peak_frequencies": {},
        }
        
        for ch_idx in channels:
            ch_name = self.channel_names[ch_idx] if ch_idx < len(self.channel_names) else f"Channel_{ch_idx+1}"
            
            # Compute PSD for this channel
            frequencies, psd = self.freq_analysis.compute_psd_welch(
                channel_idx=ch_idx
            )
            
            # Compute band powers
            band_powers = self.freq_analysis.compute_all_band_powers(frequencies, psd, bands)
            results["band_powers"][ch_name] = band_powers
            
            # Compute dominant and peak frequencies
            dom_freq = self.freq_analysis.compute_dominant_frequency(frequencies, psd)
            peak_freq = self.freq_analysis.compute_peak_frequency(frequencies, psd)
            
            results["dominant_frequencies"][ch_name] = dom_freq
            results["peak_frequencies"][ch_name] = peak_freq
            
            # Compute spectral features
            centroid = self.freq_analysis.compute_spectral_centroid(frequencies, psd)
            bandwidth = self.freq_analysis.compute_spectral_bandwidth(frequencies, psd)
            entropy = self.freq_analysis.compute_spectral_entropy(frequencies, psd)
            slope = self.freq_analysis.compute_spectral_slope(frequencies, psd)
            
            results["spectral_analyses"][ch_name] = {
                "spectral_centroid": centroid,
                "spectral_bandwidth": bandwidth,
                "spectral_entropy": entropy,
                "spectral_slope": slope,
            }
        
        return results
    
    def run_connectivity_analysis(
        self,
        method: str = "pearson",
        frequency_band: Optional[Tuple[float, float]] = None
    ) -> Dict[str, Any]:
        """Run functional connectivity analysis."""
        if method == "pearson":
            corr_matrix, channel_names = self.connectivity.compute_pearson_correlation(frequency_band)
            return {
                "method": "pearson_correlation",
                "correlation_matrix": corr_matrix.tolist(),
                "channel_names": channel_names,
            }
        elif method == "coherence":
            coh_matrix, channel_names = self.connectivity.compute_coherence(frequency_band)
            return {
                "method": "magnitude_squared_coherence",
                "coherence_matrix": coh_matrix.tolist(),
                "channel_names": channel_names,
            }
        elif method == "plv":
            plv_matrix = self.connectivity.compute_phase_locking_value(frequency_band)
            return {
                "method": "phase_locking_value",
                "plv_matrix": plv_matrix.tolist(),
                "channel_names": self.channel_names,
            }
        else:
            return {"method": method, "error": f"Unknown connectivity method: {method}"}
    
    def run_statistical_features(self, 
                                  channels: Optional[List[int]] = None) -> Dict[str, Any]:
        """Run statistical feature extraction."""
        if channels is None:
            channels = list(range(self.n_channels))
        
        results = {}
        for ch_idx in channels:
            ch_name = self.channel_names[ch_idx] if ch_idx < len(self.channel_names) else f"Channel_{ch_idx+1}"
            ch_data = self.signal_data[ch_idx]
            
            features = {
                "mean": self.stats.compute_mean(ch_data),
                "median": self.stats.compute_median(ch_data),
                "variance": self.stats.compute_variance(ch_data),
                "std": self.stats.compute_std(ch_data),
                "rms": self.stats.compute_rms(ch_data),
                "peak_to_peak": self.stats.compute_peak_to_peak(ch_data),
                "skewness": self.stats.compute_skewness(ch_data),
                "kurtosis": self.stats.compute_kurtosis(ch_data),
                "zero_crossing_rate": self.stats.compute_zero_crossing_rate(ch_data),
                "hjorth": self.stats.compute_hjorth_parameters(ch_data),
            }
            
            # Entropies
            features["sample_entropy"] = self.stats.compute_sample_entropy(ch_data)
            features["approximate_entropy"] = self.stats.compute_approximate_entropy(ch_data)
            
            results[ch_name] = features
        
        return results