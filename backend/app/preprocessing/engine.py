"""Ultron - Brain Signal Intelligence Platform - Preprocessing Service"""

import numpy as np
from typing import Optional, List, Dict, Any
from ...core.types import (
    ProcessingStep, PreprocessingConfig, ChannelInfo,
    RecordingMetadata, QualityFlag, QualityAssessment
)


class PreprocessingEngine:
    """Configurable, reproducible preprocessing pipeline for EEG data."""
    
    def __init__(
        self,
        signal_data: np.ndarray,
        sampling_rate: float,
        config: Optional[PreprocessingConfig] = None,
        channel_names: Optional[List[str]] = None
    ):
        """Initialize the preprocessing engine.
        
        Args:
            signal_data: Array of shape (n_channels, n_samples)
            sampling_rate: Sampling frequency in Hz
            config: Preprocessing configuration steps
            channel_names: Names of the channels
        """
        self.original_data = signal_data.copy()
        self.current_data = signal_data.copy()
        self.sampling_rate = sampling_rate
        self.n_channels = signal_data.shape[0]
        self.n_samples = signal_data.shape[1]
        self.channel_names = channel_names or [f"Channel_{i+1}" for i in range(self.n_channels)]
        self.config = config or PreprocessingConfig()
        self.applied_steps: List[ProcessingStep] = []
        self.processing_history: List[Dict[str, Any]] = []
        
    def apply_pipeline(self) -> np.ndarray:
        """Apply all configured preprocessing steps in order."""
        steps = self.config.steps
        
        for i, step in enumerate(steps):
            step.order = i
            self._apply_step(step)
        
        return self.current_data
    
    def _apply_step(self, step: ProcessingStep) -> None:
        """Apply a single preprocessing step."""
        step_type = step.step_type
        parameters = step.parameters or {}
        
        applied = step.applied if step.applied else True
        
        if not applied:
            self.applied_steps.append(step)
            return
        
        if step_type == "dc_removal":
            self._remove_dc_offset()
        elif step_type == "detrend":
            self._detrend_signal(parameters)
        elif step_type == "bandpass":
            self._bandpass_filter(parameters)
        elif step_type == "highpass":
            self._highpass_filter(parameters)
        elif step_type == "lowpass":
            self._lowpass_filter(parameters)
        elif step_type == "notch":
            self._notch_filter(parameters)
        elif step_type == "resample":
            self._resample_signal(parameters)
        elif step_type == "channel_selection":
            self._select_channels(parameters)
        elif step_type == "average_reference":
            self._average_referencing(parameters)
        elif step_type == "link_reference":
            self._link_reference(parameters)
        elif step_type == "bad_channel_exclusion":
            self._exclude_bad_channels(parameters)
        elif step_type == "baseline_correction":
            self._baseline_correction(parameters)
        elif step_type == "epoch_segmentation":
            self._epoch_segmentation(parameters)
        elif step_type == "artifact_rejection":
            self._artifact_rejection(parameters)
        else:
            import warnings
            warnings.warn(f"Unknown preprocessing step: {step_type}")
        
        # Record in history
        self.processing_history.append({
            "step_type": step_type,
            "parameters": parameters,
            "order": step.order,
            "applied": applied,
            "data_shape": self.current_data.shape if hasattr(self, 'current_data') else None
        })
        
        self.applied_steps.append(step)
    
    def _remove_dc_offset(self) -> None:
        """Remove DC offset from all channels."""
        self.current_data = self.current_data - np.mean(self.current_data, axis=1, keepdims=True)
    
    def _detrend_signal(self, parameters: Dict[str, Any]) -> None:
        """Detrend the signal."""
        order = parameters.get('order', 1)
        try:
            from scipy.signal import detrend
            for ch in range(self.n_channels):
                self.current_data[ch] = detrend(self.current_data[ch], order=order)
        except ImportError:
            # Manual detrend fallback
            for ch in range(self.n_channels):
                self.current_data[ch] = self.current_data[ch] - np.polyval(
                    np.polyfit(np.arange(self.n_samples), self.current_data[ch], order), 
                    np.arange(self.n_samples)
        )
    
    def _bandpass_filter(self, parameters: Dict[str, Any]) -> None:
        """Apply band-pass filter."""
        lowcut = parameters.get('lowcut', 1.0)
        highcut = parameters.get('highcut', 50.0)
        order = parameters.get('order', 4)
        
        # Validate parameters
        nyquist = self.sampling_rate / 2.0
        if lowcut >= highcut:
            raise ValueError("lowcut must be less than highcut")
        if lowcut <= 0:
            lowcut = 0.1
        if highcut >= nyquist:
            highcut = nyquist * 0.9
        
        try:
            from scipy.signal import butter, lfilter, sosfilt
            
            low = lowcut / nyquist
            high = highcut / nyquist
            
            # Design Butterworth band-pass filter
            sos = butter(order, [low, high], btype='band', output='sos')
            
            # Apply filter to each channel
            for ch in range(self.n_channels):
                self.current_data[ch] = sosfilt(sos, self.current_data[ch])
        except ImportError:
            import warnings
            warnings.warn("Scipy not available for filtering, skipping bandpass")
    
    def _highpass_filter(self, parameters: Dict[str, Any]) -> None:
        """Apply high-pass filter."""
        lowcut = parameters.get('lowcut', 0.5)
        order = parameters.get('order', 4)
        
        nyquist = self.sampling_rate / 2.0
        if lowcut <= 0:
            lowcut = 0.1
        if lowcut >= nyquist:
            lowcut = nyquist * 0.9
        
        try:
            from scipy.signal import butter, sosfilt
            
            low = lowcut / nyquist
            sos = butter(order, low, btype='highpass', output='sos')
            
            for ch in range(self.n_channels):
                self.current_data[ch] = sosfilt(sos, self.current_data[ch])
        except ImportError:
            import warnings
            warnings.warn("Scipy not available for filtering, skipping highpass")
    
    def _lowpass_filter(self, parameters: Dict[str, Any]) -> None:
        """Apply low-pass filter."""
        highcut = parameters.get('highcut', 50.0)
        order = parameters.get('order', 4)
        
        nyquist = self.sampling_rate / 2.0
        if highcut >= nyquist:
            highcut = nyquist * 0.9
        if highcut <= 0:
            highcut = 1.0
        
        try:
            from scipy.signal import butter, sosfilt
            
            high = highcut / nyquist
            sos = butter(order, high, btype='lowpass', output='sos')
            
            for ch in range(self.n_channels):
                self.current_data[ch] = sosfilt(sos, self.current_data[ch])
        except ImportError:
            import warnings
            warnings.warn("Scipy not available for filtering, skipping lowpass")
    
    def _notch_filter(self, parameters: Dict[str, Any]) -> None:
        """Apply notch filter (power-line interference removal)."""
        freq = parameters.get('frequency', 50.0)  # 50 Hz or 60 Hz
        bandwidth = parameters.get('bandwidth', 1.0)  # Width around the notch
        order = parameters.get('order', 4)
        
        nyquist = self.sampling_rate / 2.0
        if freq >= nyquist:
            freq = nyquist * 0.9
        if freq <= 0:
            freq = 1.0
        if bandwidth <= 0:
            bandwidth = 1.0
        
        try:
            from scipy.signal import butter, sosfilt
            
            # Create notch filter by band-stop
            low = (freq - bandwidth / 2.0) / nyquist
            high = (freq + bandwidth / 2.0) / nyquist
            
            # Ensure valid range
            low = max(low, 0.001)
            high = min(high, 0.999)
            
            sos = butter(order, [low, high], btype='bandstop', output='sos')
            
            for ch in range(self.n_channels):
                self.current_data[ch] = sosfilt(sos, self.current_data[ch])
        except ImportError:
            import warnings
            warnings.warn("Scipy not available for filtering, skipping notch")
    
    def _resample_signal(self, parameters: Dict[str, Any]) -> None:
        """Resample the signal to a new sampling rate."""
        new_sr = parameters.get('new_sampling_rate', self.sampling_rate)
        
        if new_sr == self.sampling_rate:
            return
        
        try:
            from scipy.signal import resample
            from scipy.ndimage import gaussian_filter1d
            
            # Apply anti-aliasing filter then resample
            # Number of samples at new rate
            n_new = int(self.n_samples * self.sampling_rate / new_sr)
            
            # Apply Gaussian smoothing as simple anti-aliasing
            smoothed = gaussian_filter1d(self.current_data, sigma=1.0, axis=1)
            
            # Resample
            self.current_data = np.array([
                resample(self.current_data[ch], n_new) for ch in range(self.n_channels)
            ])
            
            self.sampling_rate = new_sr
            self.n_samples = n_new
        except ImportError:
            import warnings
            warnings.warn("Scipy not available for resampling, skipping")
    
    def _select_channels(self, parameters: Dict[str, Any]) -> None:
        """Select a subset of channels."""
        channel_names_to_keep = parameters.get('channel_names', [])
        
        if not channel_names_to_keep:
            return
        
        # Map channel names to indices
        keep_indices = []
        for name in channel_names_to_keep:
            try:
                idx = self.channel_names.index(name)
                keep_indices.append(idx)
            except ValueError:
                import warnings
                warnings.warn(f"Channel '{name}' not found, skipping")
        
        if keep_indices:
            self.current_data = self.current_data[keep_indices]
            self.n_channels = len(keep_indices)
            self.channel_names = [self.channel_names[i] for i in keep_indices]
    
    def _average_referencing(self, parameters: Dict[str, Any]) -> None:
        """Apply average referencing (CAR - Common Average Reference)."""
        # Compute mean across all channels and subtract
        if self.n_channels < 2:
            return
        
        try:
            # Calculate mean of all channels at each time point
            mean_signal = np.mean(self.current_data, axis=0, keepdims=True)
            
            # Subtract mean from each channel (CAR)
            self.current_data = self.current_data - mean_signal.T
        except Exception:
            import warnings
            warnings.warn("Average referencing failed")
    
    def _link_reference(self, parameters: Dict[str, Any]) -> None:
        """Set a linked average reference."""
        ref_channel = parameters.get('reference_channel')
        
        if ref_channel is None:
            # Use last channel as reference
            if self.n_channels > 0:
                ref_idx = self.n_channels - 1
                # Store reference and subtract
                ref_data = self.current_data[ref_idx]
                self.current_data = self.current_data - ref_data[np.newaxis, :]
                # Remove reference channel
                self.current_data = np.delete(self.current_data, ref_idx, axis=0)
                self.n_channels -= 1
                if self.n_channels > 0:
                    self.channel_names = self.channel_names[:-1]
        elif isinstance(ref_channel, str):
            # Find channel by name
            try:
                ref_idx = self.channel_names.index(ref_channel)
                ref_data = self.current_data[ref_idx]
                self.current_data = self.current_data - ref_data[np.newaxis, :]
                # Remove reference channel
                self.current_data = np.delete(self.current_data, ref_idx, axis=0)
                self.n_channels -= 1
                if self.n_channels > 0:
                    self.channel_names = [n for n in self.channel_names if n != ref_channel]
            except ValueError:
                import warnings
                warnings.warn(f"Reference channel '{ref_channel}' not found")
    
    def _exclude_bad_channels(self, parameters: Dict[str, Any]) -> None:
        """Exclude bad channels from analysis."""
        bad_indices = parameters.get('bad_indices', [])
        
        if not bad_indices:
            return
        
        # Sort and remove (in reverse order to maintain indices)
        for idx in sorted(bad_indices, reverse=True):
            if 0 <= idx < self.n_channels:
                self.current_data = np.delete(self.current_data, idx, axis=0)
                self.n_channels -= 1
        
        # Update channel names
        keep_names = [n for i, n in enumerate(self.channel_names) if i not in bad_indices]
        self.channel_names = keep_names
    
    def _baseline_correction(self, parameters: Dict[str, Any]) -> None:
        """Apply baseline correction."""
        baseline_window = parameters.get('baseline_window')  # [start, end] in seconds
        
        if baseline_window is None:
            return
        
        start_sec = baseline_window[0]
        end_sec = baseline_window[1]
        
        # Convert to sample indices
        start_sample = int(start_sec * self.sampling_rate)
        end_sample = int(end_sec * self.sampling_rate)
        
        # Clip to valid range
        start_sample = max(0, min(start_sample, self.n_samples - 1))
        end_sample = max(1, min(end_sample, self.n_samples))
        
        # Compute baseline mean
        baseline_segment = self.current_data[:, start_sample:end_sample]
        baseline_mean = np.mean(baseline_segment, axis=1, keepdims=True)
        
        # Subtract baseline
        self.current_data = self.current_data - baseline_mean
    
    def _epoch_segmentation(self, parameters: Dict[str, Any]) -> None:
        """Segment signal into epochs based on events or time windows."""
        epoch_duration = parameters.get('epoch_duration', 1.0)  # seconds in seconds
        overlap = parameters.get('overlap', 0.0)  # 0.0 to 1.0
        events = parameters.get('events', [])
        
        n_epochs_per_channel = []
        
        if events:
            # Event-based segmentation
            for ch in range(self.n_channels):
                ch_epochs = []
                for event in events:
                    event_sample = event.get('sample', 0)
                    start = event_sample - int(epoch_duration * self.sampling_rate / 2)
                    end = event_sample + int(epoch_duration * self.sampling_rate / 2)
                    
                    # Clip to valid range
                    start = max(0, start)
                    end = min(self.n_samples, end)
                    
                    if end > start:
                        epoch_data = self.current_data[ch, start:end]
                        ch_epochs.append({
                            "start_sample": start,
                            "end_sample": end,
                            "duration_sec": (end - start) / self.sampling_rate,
                            "data": epoch_data.copy()
                        })
                
                n_epochs_per_channel.append(ch_epochs)
        else:
            # Time-based segmentation
            epoch_samples = int(epoch_duration * self.sampling_rate)
            step_samples = int(epoch_samples * (1 - overlap))
            
            for ch in range(self.n_channels):
                ch_epochs = []
                start = 0
                
                while start + epoch_samples <= self.n_samples:
                    end = start + epoch_samples
                    epoch_data = self.current_data[ch, start:end]
                    ch_epochs.append({
                        "start_sample": start,
                        "end_sample": end,
                        "duration_sec": epoch_duration,
                        "data": epoch_data.copy()
                    })
                    start += step_samples
                
                n_epochs_per_channel.append(ch_epochs)
        
        # Store epochs
        self.processing_history.append({
            "step_type": "epoch_segmentation",
            "parameters": parameters,
            "epochs_per_channel": n_epochs_per_channel
        })
    
    def _artifact_rejection(self, parameters: Dict[str, Any]) -> None:
        """Reject or flag artifacts in the signal."""
        method = parameters.get('method', 'threshold')
        threshold = parameters.get('threshold', 100.0)  # µV peak-to-peak
        
        rejected_indices = []
        
        for ch in range(self.n_channels):
            ch_data = self.current_data[ch]
            
            if method == 'threshold':
                # Simple peak-to-peak threshold
                pp = np.max(ch_data) - np.min(ch_data)
                if pp > threshold:
                    rejected_indices.append(ch)
            elif method == 'peak':
                # Peak amplitude threshold
                peak_amp = np.max(np.abs(ch_data))
                if peak_amp > threshold:
                    rejected_indices.append(ch)
        
        # Mark channels as rejected (set to NaN or zero)
        for ch_idx in rejected_indices:
            self.current_data[ch_idx] = np.nan
        
        self.processing_history.append({
            "step_type": "artifact_rejection",
            "parameters": parameters,
            "rejected_channels": rejected_indices
        })