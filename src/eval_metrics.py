from __future__ import annotations

from dataclasses import asdict
from typing import Dict, List

import numpy as np
import pandas as pd

from .types import ExperimentRunSummary, PairedAngleResult, PipelineResult


class PairingEvaluator:
    def __init__(self):
        pass

    def compute_cross_angle_error(self, thickness_10deg: float, thickness_15deg: float) -> float:
        denom = max((thickness_10deg + thickness_15deg) / 2.0, 1e-12)
        return float(abs(thickness_10deg - thickness_15deg) / denom * 100.0)

    def build_pairs(self, results: List[PipelineResult]) -> List[PairedAngleResult]:
        grouped: Dict[str, Dict[str, PipelineResult]] = {}
        for r in results:
            key = f"{r.material_type}:{r.sample_id}"
            grouped.setdefault(key, {})
            if abs(r.incident_angle_deg - 10.0) < 1.0:
                grouped[key]["10"] = r
            elif abs(r.incident_angle_deg - 15.0) < 1.0:
                grouped[key]["15"] = r

        pairs: List[PairedAngleResult] = []
        for key, g in grouped.items():
            if "10" not in g or "15" not in g:
                continue
            r10 = g["10"]
            r15 = g["15"]
            e = self.compute_cross_angle_error(
                r10.solver_result.estimated_thickness_um, r15.solver_result.estimated_thickness_um
            )
            pairs.append(
                PairedAngleResult(
                    sample_id=r10.sample_id,
                    material_type=r10.material_type,
                    result_10deg=r10,
                    result_15deg=r15,
                    cross_angle_error_pct=e,
                )
            )
        return pairs


class MethodComparisonEvaluator:
    def __init__(self):
        pass

    def compute_inter_method_deviation(self, thickness_single: float, thickness_multi: float) -> float:
        denom = max((thickness_single + thickness_multi) / 2.0, 1e-12)
        return float(abs(thickness_single - thickness_multi) / denom * 100.0)

    def compute_route_fraction(self, route_labels: List[str]) -> Dict[str, float]:
        if not route_labels:
            return {"single_fraction": np.nan, "multi_fraction": np.nan}
        arr = np.array(route_labels)
        return {
            "single_fraction": float(np.mean(arr == "single")),
            "multi_fraction": float(np.mean(arr == "multi")),
        }

    def compute_fp_fn_rate(self, pred_use_multi: np.ndarray, true_use_multi: np.ndarray) -> Dict[str, float]:
        pred = np.asarray(pred_use_multi).astype(int)
        true = np.asarray(true_use_multi).astype(int)
        neg = true == 0
        pos = true == 1
        fp = float(np.mean(pred[neg] == 1)) if np.any(neg) else np.nan
        fn = float(np.mean(pred[pos] == 0)) if np.any(pos) else np.nan
        return {"fp_rate": fp, "fn_rate": fn}


class RuntimeEvaluator:
    def __init__(self):
        pass

    def aggregate_runtime(self, solver_results: List) -> Dict[str, float]:
        if not solver_results:
            return {
                "runtime_per_spectrum_sec": np.nan,
                "total_runtime_sec": np.nan,
                "single_runtime_mean_sec": np.nan,
                "multi_runtime_mean_sec": np.nan,
            }
        runtimes = np.array([r.runtime_sec for r in solver_results], dtype=float)
        single = [r.runtime_sec for r in solver_results if r.solver_name == "single"]
        multi = [r.runtime_sec for r in solver_results if r.solver_name == "multi"]
        return {
            "runtime_per_spectrum_sec": float(np.mean(runtimes)),
            "total_runtime_sec": float(np.sum(runtimes)),
            "single_runtime_mean_sec": float(np.mean(single)) if single else np.nan,
            "multi_runtime_mean_sec": float(np.mean(multi)) if multi else np.nan,
        }


class StatisticsAggregator:
    def __init__(self):
        pass

    def mean_std(self, values: List[float]) -> Dict[str, float]:
        arr = np.asarray(values, dtype=float)
        return {"mean": float(np.nanmean(arr)), "std": float(np.nanstd(arr, ddof=0))}

    def median_iqr(self, values: List[float]) -> Dict[str, float]:
        arr = np.asarray(values, dtype=float)
        q1 = float(np.nanpercentile(arr, 25))
        q3 = float(np.nanpercentile(arr, 75))
        return {"median": float(np.nanmedian(arr)), "iqr": q3 - q1}

    def aggregate_run_summaries(self, summaries: List[ExperimentRunSummary]) -> pd.DataFrame:
        rows = []
        for s in summaries:
            row = {
                "run_id": s.run_id,
                "noise_seed": s.noise_seed,
                "split_seed": s.split_seed,
                "normalization_low": s.normalization_scheme[0],
                "normalization_high": s.normalization_scheme[1],
                "threshold": s.threshold,
            }
            for k, v in s.metrics.items():
                row[f"metric__{k}"] = v
            for k, v in s.runtime_metrics.items():
                row[f"runtime__{k}"] = v
            for k, v in s.route_stats.items():
                row[f"route__{k}"] = v
            rows.append(row)
        return pd.DataFrame(rows)
