from __future__ import annotations

from typing import Tuple

import numpy as np
from scipy.interpolate import interp1d
from scipy.signal import find_peaks, peak_widths

from .types import DispersionResult, FFTFeatureResult, PreprocessResult


class KSpaceResampler:
    def __init__(self, num_points: int = 4096):
        self.num_points = int(num_points)

    def build_uniform_grid(self, k_space: np.ndarray) -> np.ndarray:
        k = np.asarray(k_space, dtype=float)
        return np.linspace(np.min(k), np.max(k), self.num_points)

    def resample(self, k_space: np.ndarray, signal: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        k = np.asarray(k_space, dtype=float)
        y = np.asarray(signal, dtype=float)
        order = np.argsort(k)
        k = k[order]
        y = y[order]
        unique_k, unique_idx = np.unique(k, return_index=True)
        y = y[unique_idx]
        grid = self.build_uniform_grid(unique_k)
        f = interp1d(unique_k, y, kind="linear", bounds_error=False, fill_value="extrapolate")
        return grid, f(grid)


class FFTThicknessEstimator:
    def __init__(self):
        pass

    def compute_fft(
        self, uniform_k_grid: np.ndarray, signal: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        y = np.asarray(signal, dtype=float)
        y = y - np.mean(y)
        y = y * np.hanning(len(y))
        dk = np.mean(np.diff(uniform_k_grid))
        amp = np.abs(np.fft.rfft(y))
        freq = np.fft.rfftfreq(len(y), d=dk)
        return freq, amp

    def find_primary_peak(
        self, fft_freq: np.ndarray, fft_amp: np.ndarray
    ) -> Tuple[int, float, float]:
        if len(fft_amp) < 3:
            return 0, 0.0, 0.0
        peaks, _ = find_peaks(fft_amp[1:])
        if len(peaks) == 0:
            idx = int(np.argmax(fft_amp[1:])) + 1
        else:
            best = peaks[np.argmax(fft_amp[1:][peaks])]
            idx = int(best + 1)
        return idx, float(fft_freq[idx]), float(fft_amp[idx])

    def estimate_peak_width(self, fft_amp: np.ndarray, peak_index: int) -> float:
        if peak_index <= 0 or peak_index >= len(fft_amp):
            return 0.0
        widths, _, _, _ = peak_widths(fft_amp, [peak_index], rel_height=0.5)
        return float(widths[0]) if len(widths) else 0.0

    def estimate_single_beam_thickness(
        self, peak_freq: float, correction_factor: float = 0.5
    ) -> float:
        # Following the framework convention d ~ f_peak / 2.
        return float(max(0.0, correction_factor * peak_freq))


class FeatureExtractor:
    def __init__(self):
        pass

    def compute_visibility(self, signal: np.ndarray, window_size: int = 21) -> float:
        y = np.asarray(signal, dtype=float)
        if len(y) < 8:
            return 0.0
        pmax = np.percentile(y, 95)
        pmin = np.percentile(y, 5)
        denom = max(abs(pmax) + abs(pmin), 1e-12)
        return float(np.clip((pmax - pmin) / denom, 0.0, 1.0))

    def compute_finesse(
        self,
        fft_freq: np.ndarray,
        fft_amp: np.ndarray,
        peak_index: int,
        peak_width: float,
    ) -> float:
        if peak_index <= 0 or peak_index >= len(fft_freq):
            return 0.0
        if peak_width <= 0:
            return float(fft_freq[peak_index])
        df = np.mean(np.diff(fft_freq)) if len(fft_freq) > 2 else 1.0
        width_freq = max(peak_width * df, 1e-12)
        return float(max(0.0, fft_freq[peak_index] / width_freq))

    def extract(
        self,
        preprocess_result: PreprocessResult,
        dispersion_result: DispersionResult,
        resampler: KSpaceResampler,
        fft_estimator: FFTThicknessEstimator,
    ) -> FFTFeatureResult:
        uniform_k, resampled_signal = resampler.resample(
            dispersion_result.k_space, preprocess_result.reflectance_masked
        )
        fft_freq, fft_amp = fft_estimator.compute_fft(uniform_k, resampled_signal)
        peak_index, peak_freq, peak_amp = fft_estimator.find_primary_peak(fft_freq, fft_amp)
        peak_width = fft_estimator.estimate_peak_width(fft_amp, peak_index)
        thickness = fft_estimator.estimate_single_beam_thickness(peak_freq)
        visibility = self.compute_visibility(preprocess_result.reflectance_masked)
        finesse = self.compute_finesse(fft_freq, fft_amp, peak_index, peak_width)

        return FFTFeatureResult(
            sample_id=preprocess_result.sample_id,
            incident_angle_deg=preprocess_result.incident_angle_deg,
            uniform_k_grid=uniform_k,
            resampled_signal=resampled_signal,
            fft_freq=fft_freq,
            fft_amp=fft_amp,
            peak_index=peak_index,
            peak_freq=peak_freq,
            peak_amp=peak_amp,
            peak_width=peak_width,
            single_beam_thickness_um=thickness,
            visibility=visibility,
            finesse=finesse,
            quality_metadata={},
        )
