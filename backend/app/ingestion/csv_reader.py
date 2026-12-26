"""Ultron - Brain Signal Intelligence Platform - CSV File Reader"""

import csv
import io
import os
import numpy as np
from typing import Optional, Tuple, List, Dict, Any
from ...core.types import ChannelInfo, RecordingMetadata


def is_valid_csv(filepath: str) -> bool:
    """Check if a file is a valid CSV format with EEG data."""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
            # Read first few lines to check structure
            reader = csv.reader(f)
            rows = []
            for i, row in enumerate(reader):
                if i >= 5:
                    break
                rows.append(row)
            
            # Check if we have at least 2 columns (time + one channel)
            if not rows or len(rows[0]) < 2:
                return False
            
            # Check if first row looks like headers or data
            return True
    except Exception:
        return False


def read_csv_recording(
    filepath: str,
    filename: str = "recording.csv"
) -> Tuple[Optional[Dict], List[ChannelInfo], Optional[np.ndarray]]:
    """Read a CSV file with EEG recording data.
    
    Expected format:
    time,channel1,channel2,...
    
    Or with headers:
    time,Fp1,Fp2,C3,C4
    
    Returns:
        Tuple of (metadata_dict, channel_info_list, signal_data_array)
        signal_data shape: (n_channels, n_samples)
    """
    channels = []
    channel_names = []
    signal_data = None
    metadata = None
    
    try:
        # Read the file
        with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
            # Read all lines
            lines = f.readlines()
            
            if not lines:
                return None, [], None
            
            # Parse header line (first line)
            first_line = lines[0].strip()
            
            # Determine if first line is headers or data
            # Try to detect if first line contains column names
            if first_line.startswith('time,') or first_line.startswith('Time,'):
                # First line is headers
                headers = [h.strip() for h in first_line.split(',')]
                
                # Find time column
                time_idx = None
                channel_indices = []
                
                for i, h in enumerate(headers):
                    h_lower = h.lower()
                    if h_lower in ('time', 'timestamp', 't'):
                        time_idx = i
                    else:
                        channel_indices.append(i)
                
                if time_idx is None:
                    # No time column found, assume uniform sampling
                    time_idx = 0
                    channel_indices = list(range(1, len(headers)))
                
                # Determine sampling rate
                sampling_rate = 256.0  # default
                
                # Read data
                n_samples = 0
                all_data = []
                
                for line in lines[1:]:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split(',')
                    if len(parts) < len(headers):
                        continue
                    
                    try:
                        # Parse time
                        time_val = float(parts[time_idx])
                        
                        # Parse channel values
                        row_data = []
                        for idx in channel_indices:
                            val = float(parts[idx])
                            row_data.append(val)
                        
                        all_data.append(row_data)
                        n_samples += 1
                    except (ValueError, IndexError):
                        continue
                
                if all_data:
                    signal_data = np.array(all_data).T  # (n_channels, n_samples)
                    n_channels = len(channel_indices)
                    
                    # Create channel info
                    for i, idx in enumerate(channel_indices):
                        ch_name = headers[idx] if idx < len(headers) else f"Channel_{i+1}"
                        channels.append(ChannelInfo(
                            name=ch_name,
                            channel_type="EEG",
                            units="uV" if "uV" in filename or "micro" in filename.lower() else "uV",
                            physical_min=-1e-4,
                            physical_max=1e-4
                        ))
                        channel_names.append(ch_name)
                    
                    # Calculate duration
                    if n_samples > 0 and time_idx is not None:
                        # Get time values
                        times = []
                        for line in lines[1:]:
                            line = line.strip()
                            if not line:
                                continue
                            parts = line.split(',')
                            if len(parts) > time_idx:
                                try:
                                    times.append(float(parts[time_idx]))
                                except ValueError:
                                    pass
                        
                        if len(times) > 1:
                            sampling_rate = (n_samples - 1) / (times[-1] - times[0]) if times[-1] != times[0] else 256.0
                            recording_duration = times[-1] - times[0]
                        else:
                            recording_duration = 0.0
                            sampling_rate = 256.0
                    else:
                        recording_duration = 0.0
                        sampling_rate = 256.0
                    
                    metadata = {
                        "file_format": "CSV",
                        "signals_in_file": n_channels,
                        "records_in_file": n_samples,
                        "sampling_frequency": sampling_rate,
                        "recording_duration": recording_duration,
                    }
                
            else:
                # First line is data, no headers
                # Assume format: time,channel1,channel2,...
                n_samples = 0
                all_data = []
                
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split(',')
                    if len(parts) < 2:
                        continue
                    
                    try:
                        time_val = float(parts[0])
                        row_data = [float(p) for p in parts[1:]]
                        all_data.append(row_data)
                        n_samples += 1
                    except ValueError:
                        continue
                
                if all_data:
                    signal_data = np.array(all_data).T  # (n_channels, n_samples)
                    n_channels = len(all_data[0]) if all_data else 0
                    
                    # Create channel info
                    for i in range(n_channels):
                        channels.append(ChannelInfo(
                            name=f"Channel_{i+1}",
                            channel_type="EEG",
                            units="uV",
                            physical_min=-1e-4,
                            physical_max=1e-4
                        ))
                    
                    # Estimate sampling rate from time column
                    if n_samples > 1 and len(parts) > 1:
                        try:
                            first_time = float(parts[0])
                            # Need to get last time - read last line
                            last_line = lines[-1].strip()
                            last_parts = last_line.split(',')
                            last_time = float(last_parts[0])
                            recording_duration = last_time - first_time
                            if recording_duration > 0:
                                sampling_rate = (n_samples - 1) / recording_duration
                            else:
                                sampling_rate = 256.0
                                recording_duration = 0.0
                        except (ValueError, IndexError):
                            sampling_rate = 256.0
                            recording_duration = 0.0
                    else:
                        sampling_rate = 256.0
                        recording_duration = 0.0
                    
                    metadata = {
                        "file_format": "CSV",
                        "signals_in_file": n_channels,
                        "records_in_file": n_samples,
                        "sampling_frequency": sampling_rate,
                        "recording_duration": recording_duration,
                    }
    
    except Exception as e:
        import warnings
        warnings.warn(f"Error reading CSV file: {e}")
    
    # Build metadata dict if not created
    if metadata is None:
        metadata = {
            "file_format": "CSV",
            "signals_in_file": len(channels),
            "records_in_file": 0,
            "sampling_frequency": 256.0,
            "recording_duration": 0.0,
        }
    
    return metadata, channels, signal_data