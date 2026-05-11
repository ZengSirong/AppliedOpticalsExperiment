from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple

import yaml


@dataclass
class PreprocessConfig:
    poly_order: int = 2
    sg_window_length: int = 31
    sg_polyorder: int = 3
    reststrahlen_center_cm1: float = 797.0
    suppression_sigma_cm1: float = 10.0


@dataclass
class DispersionConfig:
    epsilon_inf: float = 6.7
    phonon_params: List[dict] = field(default_factory=list)
    plasma_freq: float = 0.0
    plasma_gamma: float = 1.0


@dataclass
class RouterConfig:
    w_f: float = 0.5
    w_v: float = 0.5
    percentile_low: float = 5.0
    percentile_high: float = 95.0
    lambda_fp: float = 1.0
    lambda_fn: float = 2.0
    threshold_grid_size: int = 201
    improvement_margin: float = 0.1
    deployment_threshold_shift: float = 0.0


@dataclass
class SolverConfig:
    optimizer_name: str = "L-BFGS-B"
    thickness_min_um: float = 1.0
    thickness_max_um: float = 200.0
    max_iter: int = 300
    tol: float = 1e-7
    init_from_single_beam: bool = True


@dataclass
class RepeatConfig:
    noise_seeds: List[int] = field(default_factory=lambda: [11, 22, 33, 44, 55])
    split_seeds: List[int] = field(default_factory=lambda: [101, 202, 303, 404, 505])
    normalization_schemes: List[Tuple[float, float]] = field(
        default_factory=lambda: [(1, 99), (5, 95), (10, 90)]
    )


@dataclass
class ExperimentConfig:
    preprocess: PreprocessConfig
    dispersion: DispersionConfig
    router: RouterConfig
    solver: SolverConfig
    repeat: RepeatConfig
    benchmark_data_dir: str
    synthetic_data_dir: str
    output_dir: str
    benchmark: Dict[str, Any] = field(default_factory=dict)
    synthetic: Dict[str, Any] = field(default_factory=dict)
    ablation: Dict[str, Any] = field(default_factory=dict)
    sensitivity: Dict[str, Any] = field(default_factory=dict)
    stress: Dict[str, Any] = field(default_factory=dict)


def load_yaml_config(path: str) -> dict:
    with Path(path).open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _merge_dict(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _merge_dict(merged[k], v)
        else:
            merged[k] = v
    return merged


def _load_with_optional_base(path: str) -> Dict[str, Any]:
    cfg_path = Path(path)
    raw = load_yaml_config(str(cfg_path))
    base_path = raw.get("base_config")
    if not base_path:
        return raw
    base_full = (cfg_path.parent / base_path).resolve()
    base_cfg = load_yaml_config(str(base_full))
    return _merge_dict(base_cfg, raw)


def _build_repeat_cfg(raw: Dict[str, Any]) -> RepeatConfig:
    schemes = raw.get("normalization_schemes", [(1, 99), (5, 95), (10, 90)])
    return RepeatConfig(
        noise_seeds=list(raw.get("noise_seeds", [11, 22, 33, 44, 55])),
        split_seeds=list(raw.get("split_seeds", [101, 202, 303, 404, 505])),
        normalization_schemes=[tuple(map(float, x)) for x in schemes],
    )


def build_experiment_config(path: str) -> ExperimentConfig:
    raw = _load_with_optional_base(path)
    paths_cfg = raw.get("paths", {})

    preprocess = PreprocessConfig(**raw.get("preprocess", {}))
    dispersion = DispersionConfig(**raw.get("dispersion", {}))
    router = RouterConfig(**raw.get("router", {}))
    solver = SolverConfig(**raw.get("solver", {}))
    repeat = _build_repeat_cfg(raw.get("repeat", {}))

    return ExperimentConfig(
        preprocess=preprocess,
        dispersion=dispersion,
        router=router,
        solver=solver,
        repeat=repeat,
        benchmark_data_dir=str(paths_cfg.get("benchmark_data_dir", ".")),
        synthetic_data_dir=str(paths_cfg.get("synthetic_data_dir", "data/synthetic")),
        output_dir=str(paths_cfg.get("output_dir", "outputs")),
        benchmark=raw.get("benchmark", {}),
        synthetic=raw.get("synthetic", {}),
        ablation=raw.get("ablation", {}),
        sensitivity=raw.get("sensitivity", {}),
        stress=raw.get("stress", {}),
    )
