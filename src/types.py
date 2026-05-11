from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Literal, Optional, Tuple

import numpy as np


@dataclass
class SpectrumRecord:
    sample_id: str
    material_type: str
    incident_angle_deg: float
    wavenumber_cm1: np.ndarray
    reflectance: np.ndarray
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PreprocessResult:
    sample_id: str
    incident_angle_deg: float
    wavenumber_cm1: np.ndarray
    reflectance_raw: np.ndarray
    reflectance_detrended: np.ndarray
    reflectance_smoothed: np.ndarray
    suppression_mask: np.ndarray
    reflectance_masked: np.ndarray
    qc_flags: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DispersionResult:
    wavenumber_cm1: np.ndarray
    epsilon_complex: np.ndarray
    n_complex: np.ndarray
    n_real: np.ndarray
    k_imag: np.ndarray
    k_space: np.ndarray
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FFTFeatureResult:
    sample_id: str
    incident_angle_deg: float
    uniform_k_grid: np.ndarray
    resampled_signal: np.ndarray
    fft_freq: np.ndarray
    fft_amp: np.ndarray
    peak_index: int
    peak_freq: float
    peak_amp: float
    peak_width: float
    single_beam_thickness_um: float
    visibility: float
    finesse: float
    quality_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RoutingDecision:
    sample_id: str
    q_value: float
    f_norm: float
    v_norm: float
    route_label: Literal["single", "multi"]
    threshold: float
    reason: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SolverResult:
    sample_id: str
    solver_name: Literal["single", "multi"]
    estimated_thickness_um: float
    objective_value: Optional[float]
    iterations: Optional[int]
    converged: bool
    runtime_sec: float
    solver_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineResult:
    sample_id: str
    material_type: str
    incident_angle_deg: float
    fft_features: FFTFeatureResult
    routing: RoutingDecision
    solver_result: SolverResult


@dataclass
class PairedAngleResult:
    sample_id: str
    material_type: str
    result_10deg: PipelineResult
    result_15deg: PipelineResult
    cross_angle_error_pct: float


@dataclass
class CalibrationResult:
    threshold: float
    lambda_fp: float
    lambda_fn: float
    p_fp: float
    p_fn: float
    cost_value: float
    normalization_scheme: Tuple[float, float]
    routed_to_multi_ratio: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExperimentRunSummary:
    run_id: str
    noise_seed: int
    split_seed: int
    normalization_scheme: Tuple[float, float]
    threshold: float
    metrics: Dict[str, float]
    runtime_metrics: Dict[str, float]
    route_stats: Dict[str, float]
