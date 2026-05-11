from __future__ import annotations

import time
from typing import Optional

import numpy as np
from scipy.optimize import minimize

from .forward_model import AiryReflectanceModel
from .types import DispersionResult, FFTFeatureResult, PreprocessResult, SolverResult


class SingleBeamSolver:
    def __init__(self):
        pass

    def solve(self, fft_feature: FFTFeatureResult) -> SolverResult:
        t0 = time.perf_counter()
        thickness = float(max(0.0, fft_feature.single_beam_thickness_um))
        runtime = time.perf_counter() - t0
        return SolverResult(
            sample_id=fft_feature.sample_id,
            solver_name="single",
            estimated_thickness_um=thickness,
            objective_value=None,
            iterations=1,
            converged=True,
            runtime_sec=runtime,
            solver_metadata={"from_fft_peak_freq": fft_feature.peak_freq},
        )


class MultiBeamObjective:
    def __init__(
        self,
        airy_model: AiryReflectanceModel,
        preprocess_result: PreprocessResult,
        dispersion_result: DispersionResult,
    ):
        self.airy_model = airy_model
        self.preprocess_result = preprocess_result
        self.dispersion_result = dispersion_result

    def weighted_residual(self, thickness_um: float) -> np.ndarray:
        model_r = self.airy_model.compute_reflectance(
            self.preprocess_result.wavenumber_cm1,
            self.dispersion_result.n_complex,
            thickness_um=float(thickness_um),
        )
        residual = self.preprocess_result.reflectance_smoothed - model_r
        weights = np.clip(self.preprocess_result.suppression_mask, 0.0, 1.0)
        return np.sqrt(weights + 1e-12) * residual

    def objective(self, x: np.ndarray) -> float:
        d = float(x[0])
        r = self.weighted_residual(d)
        return float(np.sum(r**2))


class MultiBeamSolver:
    def __init__(
        self,
        thickness_min_um: float,
        thickness_max_um: float,
        max_iter: int,
        tol: float,
    ):
        self.thickness_min_um = float(thickness_min_um)
        self.thickness_max_um = float(thickness_max_um)
        self.max_iter = int(max_iter)
        self.tol = float(tol)

    def solve(
        self,
        preprocess_result: PreprocessResult,
        dispersion_result: DispersionResult,
        fft_feature: FFTFeatureResult,
        airy_model: AiryReflectanceModel,
        init_thickness_um: Optional[float] = None,
    ) -> SolverResult:
        objective = MultiBeamObjective(
            airy_model=airy_model,
            preprocess_result=preprocess_result,
            dispersion_result=dispersion_result,
        )
        x0 = (
            float(init_thickness_um)
            if init_thickness_um is not None
            else float(fft_feature.single_beam_thickness_um)
        )
        x0 = np.clip(x0, self.thickness_min_um, self.thickness_max_um)

        t0 = time.perf_counter()
        res = minimize(
            objective.objective,
            x0=np.array([x0], dtype=float),
            method="L-BFGS-B",
            bounds=[(self.thickness_min_um, self.thickness_max_um)],
            options={"maxiter": self.max_iter, "ftol": self.tol},
        )
        runtime = time.perf_counter() - t0
        est = float(res.x[0]) if res.x.size else x0
        return SolverResult(
            sample_id=fft_feature.sample_id,
            solver_name="multi",
            estimated_thickness_um=est,
            objective_value=float(res.fun) if np.isfinite(res.fun) else None,
            iterations=int(res.nit) if hasattr(res, "nit") else None,
            converged=bool(res.success),
            runtime_sec=runtime,
            solver_metadata={"message": str(res.message), "x0_um": x0},
        )


class SolverDispatcher:
    def __init__(self, single_solver: SingleBeamSolver, multi_solver: MultiBeamSolver):
        self.single_solver = single_solver
        self.multi_solver = multi_solver

    def dispatch(
        self,
        route_label: str,
        preprocess_result: PreprocessResult,
        dispersion_result: DispersionResult,
        fft_feature: FFTFeatureResult,
        airy_model: AiryReflectanceModel,
    ) -> SolverResult:
        if route_label == "single":
            return self.single_solver.solve(fft_feature)
        return self.multi_solver.solve(
            preprocess_result=preprocess_result,
            dispersion_result=dispersion_result,
            fft_feature=fft_feature,
            airy_model=airy_model,
            init_thickness_um=fft_feature.single_beam_thickness_um,
        )
