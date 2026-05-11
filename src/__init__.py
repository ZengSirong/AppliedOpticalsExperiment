"""FTIR decision-layer inversion framework package."""

from .config_schema import ExperimentConfig, build_experiment_config

__all__ = [
    "ExperimentConfig",
    "build_experiment_config",
]
