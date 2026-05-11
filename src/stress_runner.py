from __future__ import annotations

from typing import Dict, List

import pandas as pd


class StressTestRunner:
    def __init__(self, pipeline_factory):
        self.pipeline_factory = pipeline_factory

    def run_noise_stress(self, snr_list: List[float]) -> pd.DataFrame:
        rows = []
        for snr in snr_list:
            runner = self.pipeline_factory()
            rows.append(
                runner.execute_stress_condition(
                    condition_type="snr", condition_value=float(snr), overrides={"synthetic": {"snr_like": float(snr)}}
                )
            )
        return pd.DataFrame(rows)

    def run_baseline_drift_stress(self, drift_list: List[float]) -> pd.DataFrame:
        rows = []
        for drift in drift_list:
            runner = self.pipeline_factory()
            rows.append(
                runner.execute_stress_condition(
                    condition_type="drift",
                    condition_value=float(drift),
                    overrides={"synthetic": {"drift_strength": float(drift)}},
                )
            )
        return pd.DataFrame(rows)

    def run_fringe_loss_stress(self, removal_ratio_list: List[float]) -> pd.DataFrame:
        rows = []
        for rr in removal_ratio_list:
            runner = self.pipeline_factory()
            rows.append(
                runner.execute_stress_condition(
                    condition_type="fringe_loss",
                    condition_value=float(rr),
                    overrides={"synthetic": {"fringe_removal_ratio": float(rr)}},
                )
            )
        return pd.DataFrame(rows)

    def run_extreme_parameter_stress(self, param_grid: Dict[str, List]) -> pd.DataFrame:
        rows = []
        for key, values in param_grid.items():
            for v in values:
                runner = self.pipeline_factory()
                rows.append(
                    runner.execute_stress_condition(
                        condition_type=f"extreme_{key}",
                        condition_value=float(v) if isinstance(v, (int, float)) else str(v),
                        overrides={key: v},
                    )
                )
        return pd.DataFrame(rows)

    def run_all(self) -> Dict[str, pd.DataFrame]:
        runner = self.pipeline_factory()
        stress_cfg = runner.config.stress
        return {
            "noise": self.run_noise_stress(stress_cfg.get("snr_list", [1.0, 0.8, 0.6, 0.4])),
            "drift": self.run_baseline_drift_stress(
                stress_cfg.get("drift_list", [0.02, 0.05, 0.1, 0.15])
            ),
            "fringe_loss": self.run_fringe_loss_stress(
                stress_cfg.get("fringe_loss_list", [0.0, 0.1, 0.2, 0.3])
            ),
        }
