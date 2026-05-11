from __future__ import annotations

from itertools import product
from typing import List, Tuple

import pandas as pd

from .types import ExperimentRunSummary


class RepeatedExperimentRunner:
    def __init__(self, experiment_config, pipeline_runner):
        self.experiment_config = experiment_config
        self.pipeline_runner = pipeline_runner

    def run_once(
        self, noise_seed: int, split_seed: int, normalization_scheme: Tuple[float, float]
    ) -> ExperimentRunSummary:
        return self.pipeline_runner.execute_single_run(
            noise_seed=int(noise_seed),
            split_seed=int(split_seed),
            normalization_scheme=(float(normalization_scheme[0]), float(normalization_scheme[1])),
        )

    def run_all(self) -> List[ExperimentRunSummary]:
        summaries: List[ExperimentRunSummary] = []
        for noise_seed, split_seed, norm in product(
            self.experiment_config.repeat.noise_seeds,
            self.experiment_config.repeat.split_seeds,
            self.experiment_config.repeat.normalization_schemes,
        ):
            summaries.append(self.run_once(noise_seed, split_seed, norm))
        return summaries

    def to_dataframe(self, summaries: List[ExperimentRunSummary]) -> pd.DataFrame:
        rows = []
        for s in summaries:
            row = {
                "run_id": s.run_id,
                "noise_seed": s.noise_seed,
                "split_seed": s.split_seed,
                "norm_low": s.normalization_scheme[0],
                "norm_high": s.normalization_scheme[1],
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
