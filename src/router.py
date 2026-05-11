from __future__ import annotations

from dataclasses import replace
from typing import List, Literal, Tuple

import numpy as np

from .types import CalibrationResult, FFTFeatureResult, RoutingDecision


class FeatureNormalizer:
    def __init__(self, percentile_low: float, percentile_high: float):
        self.percentile_low = float(percentile_low)
        self.percentile_high = float(percentile_high)
        self.f_low = 0.0
        self.f_high = 1.0
        self.v_low = 0.0
        self.v_high = 1.0

    def fit(self, f_values: np.ndarray, v_values: np.ndarray) -> None:
        f = np.asarray(f_values, dtype=float)
        v = np.asarray(v_values, dtype=float)
        self.f_low, self.f_high = np.percentile(
            f, [self.percentile_low, self.percentile_high]
        )
        self.v_low, self.v_high = np.percentile(
            v, [self.percentile_low, self.percentile_high]
        )
        if self.f_high <= self.f_low:
            self.f_high = self.f_low + 1e-8
        if self.v_high <= self.v_low:
            self.v_high = self.v_low + 1e-8

    def transform_f(self, f_value: float) -> float:
        x = (f_value - self.f_low) / (self.f_high - self.f_low)
        return float(np.clip(x, 0.0, 1.0))

    def transform_v(self, v_value: float) -> float:
        x = (v_value - self.v_low) / (self.v_high - self.v_low)
        return float(np.clip(x, 0.0, 1.0))

    def transform(self, f_value: float, v_value: float) -> Tuple[float, float]:
        return self.transform_f(f_value), self.transform_v(v_value)


class QualityScoreRouter:
    def __init__(
        self,
        w_f: float,
        w_v: float,
        lambda_fp: float,
        lambda_fn: float,
        mode: Literal["routing", "always_single", "always_multi"] = "routing",
    ):
        w_f = float(w_f)
        w_v = float(w_v)
        s = max(w_f + w_v, 1e-12)
        self.w_f = w_f / s
        self.w_v = w_v / s
        self.lambda_fp = float(lambda_fp)
        self.lambda_fn = float(lambda_fn)
        self.mode = mode

    def compute_q(self, f_norm: float, v_norm: float) -> float:
        return float(self.w_f * f_norm + self.w_v * v_norm)

    def route(
        self,
        feature: FFTFeatureResult,
        normalizer: FeatureNormalizer,
        threshold: float,
    ) -> RoutingDecision:
        f_norm, v_norm = normalizer.transform(feature.finesse, feature.visibility)
        q = self.compute_q(f_norm, v_norm)

        if self.mode == "always_single":
            label = "single"
        elif self.mode == "always_multi":
            label = "multi"
        else:
            label = "multi" if q >= threshold else "single"

        return RoutingDecision(
            sample_id=feature.sample_id,
            q_value=q,
            f_norm=f_norm,
            v_norm=v_norm,
            route_label=label,  # type: ignore[arg-type]
            threshold=float(threshold),
            reason={"mode": self.mode},
        )

    def route_batch(
        self,
        features: List[FFTFeatureResult],
        normalizer: FeatureNormalizer,
        threshold: float,
    ) -> List[RoutingDecision]:
        return [self.route(feat, normalizer, threshold) for feat in features]


class ThresholdCalibrator:
    def __init__(self, threshold_grid_size: int = 201):
        self.threshold_grid_size = int(threshold_grid_size)

    def compute_fp_fn(
        self,
        q_values: np.ndarray,
        labels_should_use_multi: np.ndarray,
        threshold: float,
    ) -> Tuple[float, float]:
        q = np.asarray(q_values, dtype=float)
        y = np.asarray(labels_should_use_multi, dtype=np.int64)
        pred = (q >= threshold).astype(np.int64)

        neg = y == 0
        pos = y == 1
        fp = float(np.mean(pred[neg] == 1)) if np.any(neg) else np.nan
        fn = float(np.mean(pred[pos] == 0)) if np.any(pos) else np.nan
        return fp, fn

    def compute_cost(self, p_fp: float, p_fn: float, lambda_fp: float, lambda_fn: float) -> float:
        terms = []
        if np.isfinite(p_fp):
            terms.append(lambda_fp * p_fp)
        if np.isfinite(p_fn):
            terms.append(lambda_fn * p_fn)
        if not terms:
            return np.nan
        return float(np.sum(terms))

    def search_threshold(
        self,
        q_values: np.ndarray,
        labels_should_use_multi: np.ndarray,
        lambda_fp: float,
        lambda_fn: float,
        normalization_scheme: Tuple[float, float] = (5.0, 95.0),
    ) -> CalibrationResult:
        q = np.asarray(q_values, dtype=float)
        y = np.asarray(labels_should_use_multi, dtype=np.int64)
        q_min, q_max = float(np.min(q)), float(np.max(q))
        if np.isclose(q_min, q_max):
            q_min -= 1e-6
            q_max += 1e-6
        thresholds = np.linspace(q_min, q_max, self.threshold_grid_size)

        best_thr = float(np.median(thresholds))
        best_cost = float("inf")
        best_fp = np.nan
        best_fn = np.nan
        for thr in thresholds:
            fp, fn = self.compute_fp_fn(q, y, float(thr))
            c = self.compute_cost(fp, fn, lambda_fp, lambda_fn)
            if np.isfinite(c) and c < best_cost:
                best_cost = c
                best_thr = float(thr)
                best_fp = fp
                best_fn = fn

        if not np.isfinite(best_cost):
            best_cost = np.nan
        routed_to_multi_ratio = float(np.mean(q >= best_thr))
        return CalibrationResult(
            threshold=best_thr,
            lambda_fp=float(lambda_fp),
            lambda_fn=float(lambda_fn),
            p_fp=best_fp,
            p_fn=best_fn,
            cost_value=best_cost,
            normalization_scheme=(float(normalization_scheme[0]), float(normalization_scheme[1])),
            routed_to_multi_ratio=routed_to_multi_ratio,
            metadata={},
        )


def derive_multi_beam_label_from_synthetic(
    single_beam_error: np.ndarray,
    multi_beam_error: np.ndarray,
    improvement_margin: float,
) -> np.ndarray:
    single_beam_error = np.asarray(single_beam_error, dtype=np.float64)
    multi_beam_error = np.asarray(multi_beam_error, dtype=np.float64)

    if single_beam_error.shape != multi_beam_error.shape:
        raise ValueError("single_beam_error and multi_beam_error must have the same shape.")
    if single_beam_error.ndim != 1:
        raise ValueError("single_beam_error and multi_beam_error must be 1D arrays.")
    if not np.all(np.isfinite(single_beam_error)):
        raise ValueError("single_beam_error contains non-finite values.")
    if not np.all(np.isfinite(multi_beam_error)):
        raise ValueError("multi_beam_error contains non-finite values.")
    if np.any(single_beam_error < 0.0):
        raise ValueError("single_beam_error must be non-negative.")
    if np.any(multi_beam_error < 0.0):
        raise ValueError("multi_beam_error must be non-negative.")
    if not np.isfinite(improvement_margin) or improvement_margin < 0.0:
        raise ValueError("improvement_margin must be a finite non-negative scalar.")

    eps = 1e-12
    relative_improvement = (single_beam_error - multi_beam_error) / np.maximum(
        single_beam_error, eps
    )
    labels = (
        (single_beam_error > eps)
        & (multi_beam_error < single_beam_error)
        & (relative_improvement >= improvement_margin)
    ).astype(np.int64)
    return labels
