from __future__ import annotations

from typing import Dict

import numpy as np
from scipy.signal import savgol_filter

from .types import PreprocessResult, SpectrumRecord


class SpectrumPreprocessor:
    def __init__(
        self,
        poly_order: int,
        sg_window_length: int,
        sg_polyorder: int,
        reststrahlen_center_cm1: float,
        suppression_sigma_cm1: float,
    ):
        self.poly_order = int(poly_order)
        self.sg_window_length = int(sg_window_length)
        self.sg_polyorder = int(sg_polyorder)
        self.reststrahlen_center_cm1 = float(reststrahlen_center_cm1)
        self.suppression_sigma_cm1 = float(suppression_sigma_cm1)

    def check_monotonic_axis(self, wavenumber_cm1: np.ndarray) -> bool:
        diff = np.diff(wavenumber_cm1)
        return bool(np.all(diff > 0) or np.all(diff < 0))

    def detect_invalid_points(self, reflectance: np.ndarray) -> Dict[str, float]:
        arr = np.asarray(reflectance, dtype=float)
        non_finite = ~np.isfinite(arr)
        sat = (arr <= 0.0) | (arr >= 1.0)
        return {
            "nan_ratio": float(np.mean(np.isnan(arr))),
            "inf_ratio": float(np.mean(np.isinf(arr))),
            "non_finite_ratio": float(np.mean(non_finite)),
            "saturation_ratio": float(np.mean(sat)),
        }

    def interpolate_to_common_grid(
        self,
        wavenumber_cm1: np.ndarray,
        reflectance: np.ndarray,
        target_grid_cm1: np.ndarray,
    ) -> np.ndarray:
        return np.interp(target_grid_cm1, wavenumber_cm1, reflectance)

    def baseline_correction(
        self, wavenumber_cm1: np.ndarray, reflectance: np.ndarray
    ) -> np.ndarray:
        x = np.asarray(wavenumber_cm1, dtype=float)
        y = np.asarray(reflectance, dtype=float)
        if len(x) <= self.poly_order + 1:
            return y.copy()
        x_norm = (x - x.mean()) / (x.std() + 1e-12)
        coeff = np.polyfit(x_norm, y, deg=self.poly_order)
        trend = np.polyval(coeff, x_norm)
        return y - trend + np.mean(trend)

    def smooth_signal(self, signal: np.ndarray) -> np.ndarray:
        y = np.asarray(signal, dtype=float)
        n = len(y)
        if n < 7:
            return y.copy()
        win = min(self.sg_window_length, n - (1 - n % 2))
        if win % 2 == 0:
            win = max(3, win - 1)
        poly = min(self.sg_polyorder, win - 1)
        return savgol_filter(y, window_length=win, polyorder=poly, mode="interp")

    def build_suppression_mask(self, wavenumber_cm1: np.ndarray) -> np.ndarray:
        x = np.asarray(wavenumber_cm1, dtype=float)
        sigma = max(self.suppression_sigma_cm1, 1e-6)
        return 1.0 - np.exp(-((x - self.reststrahlen_center_cm1) ** 2) / (2.0 * sigma**2))

    def apply_mask(self, signal: np.ndarray, mask: np.ndarray) -> np.ndarray:
        return np.asarray(signal, dtype=float) * np.asarray(mask, dtype=float)

    def process(
        self, record: SpectrumRecord, target_grid_cm1: np.ndarray | None = None
    ) -> PreprocessResult:
        x = np.asarray(record.wavenumber_cm1, dtype=float)
        y = np.asarray(record.reflectance, dtype=float)

        order = np.argsort(x)
        x = x[order]
        y = y[order]
        finite = np.isfinite(x) & np.isfinite(y)
        x = x[finite]
        y = y[finite]

        if target_grid_cm1 is not None:
            y = self.interpolate_to_common_grid(x, y, target_grid_cm1)
            x = np.asarray(target_grid_cm1, dtype=float)

        y_detrended = self.baseline_correction(x, y)
        y_smooth = self.smooth_signal(y_detrended)
        mask = self.build_suppression_mask(x)
        y_masked = self.apply_mask(y_smooth, mask)

        qc = self.detect_invalid_points(y)
        qc["monotonic_axis"] = self.check_monotonic_axis(x)

        return PreprocessResult(
            sample_id=record.sample_id,
            incident_angle_deg=record.incident_angle_deg,
            wavenumber_cm1=x,
            reflectance_raw=y,
            reflectance_detrended=y_detrended,
            reflectance_smoothed=y_smooth,
            suppression_mask=mask,
            reflectance_masked=y_masked,
            qc_flags=qc,
        )


def batch_preprocess(
    records: list[SpectrumRecord],
    preprocessor: SpectrumPreprocessor,
    target_grid_cm1: np.ndarray | None = None,
) -> list[PreprocessResult]:
    return [preprocessor.process(r, target_grid_cm1=target_grid_cm1) for r in records]
