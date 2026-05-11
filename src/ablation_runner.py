from __future__ import annotations

from typing import Callable

import pandas as pd


class AblationRunner:
    def __init__(self, pipeline_factory: Callable[[], object]):
        self.pipeline_factory = pipeline_factory

    def run_constant_index_fft(self) -> pd.DataFrame:
        runner = self.pipeline_factory()
        return runner.execute_ablation_variant("constant_index_fft")

    def run_ld_corrected_fft(self) -> pd.DataFrame:
        runner = self.pipeline_factory()
        return runner.execute_ablation_variant("ld_corrected_fft")

    def run_dispersion_suppression(self) -> pd.DataFrame:
        runner = self.pipeline_factory()
        return runner.execute_ablation_variant("dispersion_suppression")

    def run_full_routing(self) -> pd.DataFrame:
        runner = self.pipeline_factory()
        return runner.execute_ablation_variant("full_routing")

    def run_all(self) -> pd.DataFrame:
        frames = [
            self.run_constant_index_fft(),
            self.run_ld_corrected_fft(),
            self.run_dispersion_suppression(),
            self.run_full_routing(),
        ]
        return pd.concat(frames, ignore_index=True)
