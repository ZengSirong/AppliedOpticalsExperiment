from __future__ import annotations

import argparse
import copy
import json
import time
from dataclasses import is_dataclass, replace
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .ablation_runner import AblationRunner
from .config_schema import ExperimentConfig, build_experiment_config
from .eval_metrics import (
    MethodComparisonEvaluator,
    PairingEvaluator,
    RuntimeEvaluator,
    StatisticsAggregator,
)
from .fft_features import FFTThicknessEstimator, FeatureExtractor, KSpaceResampler
from .forward_model import (
    AiryReflectanceModel,
    LorentzDrudeModel,
    SyntheticNoiseConfig,
    SyntheticSpectrumGenerator,
    forward_model_sanity_check,
)
from .io_utils import (
    BenchmarkDataLoader,
    SyntheticDataManager,
    _select_two_numeric_columns,
    make_output_dirs,
    save_dataframe,
    save_run_summary,
)
from .preprocess import SpectrumPreprocessor
from .repeated_runs import RepeatedExperimentRunner
from .router import (
    FeatureNormalizer,
    QualityScoreRouter,
    ThresholdCalibrator,
    derive_multi_beam_label_from_synthetic,
)
from .solvers import MultiBeamObjective, MultiBeamSolver, SingleBeamSolver
from .stress_runner import StressTestRunner
from .types import (
    CalibrationResult,
    DispersionResult,
    ExperimentRunSummary,
    PipelineResult,
    PreprocessResult,
    RoutingDecision,
    SpectrumRecord,
)
from .visualization import FigureBuilder, TableBuilder


class FTIRPipelineRunner:
    def __init__(self, config: ExperimentConfig):
        self.config = config
        self._benchmark_cache: Optional[List[SpectrumRecord]] = None
        self.build_components()

    def build_components(self) -> None:
        make_output_dirs(self.config.output_dir)

        file_specs = self.config.benchmark.get("file_specs", [])
        self.loader = BenchmarkDataLoader(
            root_dir=self.config.benchmark_data_dir,
            file_glob=self.config.benchmark.get("file_glob", "*.xlsx"),
            file_specs=file_specs,
            default_material_cycle=self.config.benchmark.get("default_material_cycle", ["sic", "si"]),
        )
        self.synthetic_manager = SyntheticDataManager(self.config.synthetic_data_dir)

        self.preprocessor = SpectrumPreprocessor(
            poly_order=self.config.preprocess.poly_order,
            sg_window_length=self.config.preprocess.sg_window_length,
            sg_polyorder=self.config.preprocess.sg_polyorder,
            reststrahlen_center_cm1=self.config.preprocess.reststrahlen_center_cm1,
            suppression_sigma_cm1=self.config.preprocess.suppression_sigma_cm1,
        )
        self.ld_model = LorentzDrudeModel(
            epsilon_inf=self.config.dispersion.epsilon_inf,
            phonon_params=self.config.dispersion.phonon_params,
            plasma_freq=self.config.dispersion.plasma_freq,
            plasma_gamma=self.config.dispersion.plasma_gamma,
        )
        self.synthetic_generator = SyntheticSpectrumGenerator(self.ld_model)
        self.resampler = KSpaceResampler(
            num_points=int(self.config.benchmark.get("k_resample_points", 4096))
        )
        self.fft_estimator = FFTThicknessEstimator()
        self.feature_extractor = FeatureExtractor()

        self.router = QualityScoreRouter(
            w_f=self.config.router.w_f,
            w_v=self.config.router.w_v,
            lambda_fp=self.config.router.lambda_fp,
            lambda_fn=self.config.router.lambda_fn,
            mode="routing",
        )
        self.calibrator = ThresholdCalibrator(
            threshold_grid_size=self.config.router.threshold_grid_size
        )
        self.single_solver = SingleBeamSolver()
        self.multi_solver = MultiBeamSolver(
            thickness_min_um=self.config.solver.thickness_min_um,
            thickness_max_um=self.config.solver.thickness_max_um,
            max_iter=self.config.solver.max_iter,
            tol=self.config.solver.tol,
        )

        self.pairing_eval = PairingEvaluator()
        self.method_eval = MethodComparisonEvaluator()
        self.runtime_eval = RuntimeEvaluator()
        self.stats_agg = StatisticsAggregator()
        self.figure_builder = FigureBuilder(self.config.output_dir)
        self.table_builder = TableBuilder(self.config.output_dir)

    def _clone_with_overrides(self, overrides: Dict[str, object]) -> "FTIRPipelineRunner":
        cfg = copy.deepcopy(self.config)
        for section, values in overrides.items():
            if not hasattr(cfg, section):
                continue
            target = getattr(cfg, section)
            if is_dataclass(target) and isinstance(values, dict):
                for k, v in values.items():
                    if hasattr(target, k):
                        setattr(target, k, v)
            elif isinstance(target, dict) and isinstance(values, dict):
                target.update(values)
            else:
                setattr(cfg, section, values)
        return FTIRPipelineRunner(cfg)

    def load_benchmark_records(self, force_reload: bool = False) -> List[SpectrumRecord]:
        if self._benchmark_cache is None or force_reload:
            self._benchmark_cache = self.loader.load_all()
            qc = self.loader.run_qc(self._benchmark_cache)
            save_dataframe(qc, str(Path(self.config.output_dir) / "reports" / "benchmark_qc.csv"))
        return self._benchmark_cache

    def _default_norm_scheme(self) -> Tuple[float, float]:
        schemes = self.config.repeat.normalization_schemes
        if not schemes:
            return (5.0, 95.0)
        idx = 1 if len(schemes) > 1 else 0
        s = schemes[idx]
        return (float(s[0]), float(s[1]))

    def _common_grid(self, records: List[SpectrumRecord]) -> np.ndarray:
        if not records:
            return np.linspace(400.0, 4000.0, 2500)
        mins = [np.nanmin(r.wavenumber_cm1) for r in records]
        maxs = [np.nanmax(r.wavenumber_cm1) for r in records]
        low, high = max(mins), min(maxs)
        n = int(self.config.benchmark.get("common_grid_points", 2500))
        return np.linspace(low, high, n)

    def _dispersion_for_record(
        self,
        wavenumber_cm1: np.ndarray,
        incident_angle_deg: float,
        use_dispersion: bool = True,
        constant_index_n: float = 2.6,
    ) -> DispersionResult:
        if use_dispersion:
            self.ld_model.incident_angle_deg = float(incident_angle_deg)
            return self.ld_model.compute_refractive_index(wavenumber_cm1)

        n_real = np.full_like(wavenumber_cm1, float(constant_index_n), dtype=float)
        theta0 = np.deg2rad(incident_angle_deg)
        sin_t = np.sin(theta0) / np.maximum(np.abs(n_real), 1e-12)
        sin_t = np.clip(sin_t, -1.0, 1.0)
        cos_t = np.sqrt(1.0 - sin_t**2)
        k_space = 2.0 * np.pi * n_real * cos_t * wavenumber_cm1 * 1e-4
        n_complex = n_real.astype(np.complex128)
        eps = n_complex**2
        return DispersionResult(
            wavenumber_cm1=wavenumber_cm1.copy(),
            epsilon_complex=eps,
            n_complex=n_complex,
            n_real=n_real,
            k_imag=np.zeros_like(n_real),
            k_space=k_space,
            metadata={"constant_index": True},
        )

    def _prepare_record(
        self,
        record: SpectrumRecord,
        target_grid_cm1: np.ndarray,
        use_dispersion: bool,
        use_suppression: bool,
        constant_index_n: float,
    ) -> Tuple[PreprocessResult, DispersionResult]:
        pp = self.preprocessor.process(record, target_grid_cm1=target_grid_cm1)
        if not use_suppression:
            ones = np.ones_like(pp.suppression_mask)
            pp = replace(
                pp,
                suppression_mask=ones,
                reflectance_masked=pp.reflectance_smoothed.copy(),
            )
        disp = self._dispersion_for_record(
            pp.wavenumber_cm1,
            incident_angle_deg=record.incident_angle_deg,
            use_dispersion=use_dispersion,
            constant_index_n=constant_index_n,
        )
        return pp, disp

    def run_forward_validation(self) -> Dict[str, float]:
        records = self.load_benchmark_records()
        grid = self._common_grid(records)
        self.ld_model.incident_angle_deg = float(self.config.benchmark.get("forward_validation_angle_deg", 10.0))
        disp = self.ld_model.compute_refractive_index(grid)
        model_curve = disp.n_real

        ref_path = self.config.benchmark.get("reference_optical_constants", "")
        literature_curve = None
        if ref_path:
            p = Path(ref_path)
            if not p.is_absolute():
                p = (Path(self.config.benchmark_data_dir) / p).resolve()
            if p.exists():
                if p.suffix.lower() in {".xlsx", ".xls"}:
                    reference_df = pd.read_excel(p)
                else:
                    reference_df = pd.read_csv(p)
                if {"wavenumber_cm1", "n_ref"}.issubset(reference_df.columns):
                    literature_curve = np.interp(
                        grid,
                        reference_df["wavenumber_cm1"].to_numpy(dtype=float),
                        reference_df["n_ref"].to_numpy(dtype=float),
                    )
                else:
                    wv_s, n_s = _select_two_numeric_columns(reference_df)
                    ref_df_std = pd.DataFrame(
                        {
                            "wavenumber_cm1": pd.to_numeric(wv_s, errors="coerce"),
                            "n_ref": pd.to_numeric(n_s, errors="coerce"),
                        }
                    ).dropna()
                    reference_df = ref_df_std
                    literature_curve = np.interp(
                        grid,
                        reference_df["wavenumber_cm1"].to_numpy(dtype=float),
                        reference_df["n_ref"].to_numpy(dtype=float),
                    )
            else:
                reference_df = None
        else:
            reference_df = None

        metrics = forward_model_sanity_check(self.ld_model, reference_df, grid)
        fig_path = self.figure_builder.plot_forward_model_sanity(
            grid,
            model_curve=model_curve,
            literature_curve=literature_curve,
            save_name="fig1_forward_model_sanity.png",
        )
        metrics["figure_path"] = fig_path
        metrics["reference_available"] = bool(reference_df is not None)
        out = Path(self.config.output_dir) / "reports" / "forward_validation.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
        return metrics

    def _evaluate_mode(
        self,
        records: List[SpectrumRecord],
        threshold: float,
        normalizer: FeatureNormalizer,
        mode: str,
        use_dispersion: bool = True,
        use_suppression: bool = True,
        use_routing: bool = True,
        constant_index_n: float = 2.6,
        router_override: Optional[QualityScoreRouter] = None,
        compute_diagnostics: bool = False,
    ) -> Dict[str, object]:
        grid = self._common_grid(records)
        route_model = router_override or self.router
        if mode in {"always_single", "always_multi"}:
            route_model = QualityScoreRouter(
                w_f=route_model.w_f,
                w_v=route_model.w_v,
                lambda_fp=route_model.lambda_fp,
                lambda_fn=route_model.lambda_fn,
                mode=mode,  # type: ignore[arg-type]
            )
        elif not use_routing:
            route_model = QualityScoreRouter(
                w_f=route_model.w_f,
                w_v=route_model.w_v,
                lambda_fp=route_model.lambda_fp,
                lambda_fn=route_model.lambda_fn,
                mode="always_single",
            )

        pipeline_results: List[PipelineResult] = []
        rows = []
        pred_use_multi = []
        true_use_multi = []
        route_labels = []
        final_solver_results = []
        inter_method_dev = []

        for rec in records:
            t_mode_start = time.perf_counter()
            pp, disp = self._prepare_record(
                rec,
                target_grid_cm1=grid,
                use_dispersion=use_dispersion,
                use_suppression=use_suppression,
                constant_index_n=constant_index_n,
            )
            feat = self.feature_extractor.extract(pp, disp, self.resampler, self.fft_estimator)
            airy = AiryReflectanceModel(incident_angle_deg=rec.incident_angle_deg)

            single_result = self.single_solver.solve(feat)
            decision = route_model.route(feat, normalizer, threshold)
            need_multi = (
                decision.route_label == "multi"
                or mode == "always_multi"
                or compute_diagnostics
            )
            multi_result = None
            if need_multi:
                multi_result = self.multi_solver.solve(
                    preprocess_result=pp,
                    dispersion_result=disp,
                    fft_feature=feat,
                    airy_model=airy,
                    init_thickness_um=single_result.estimated_thickness_um
                    if self.config.solver.init_from_single_beam
                    else None,
                )

            if decision.route_label == "multi":
                final_solver_raw = multi_result if multi_result is not None else single_result
            else:
                final_solver_raw = single_result
            mode_runtime = time.perf_counter() - t_mode_start
            final_solver = replace(final_solver_raw, runtime_sec=mode_runtime)

            obj_single = np.nan
            obj_multi = np.nan
            pred_label = np.nan
            true_label = np.nan

            d_s = single_result.estimated_thickness_um
            d_m = multi_result.estimated_thickness_um if multi_result is not None else np.nan
            err_proxy = np.nan
            e_type = "na"

            if (mode == "routing" or compute_diagnostics) and multi_result is not None:
                obj_helper = MultiBeamObjective(airy, pp, disp)
                obj_single = obj_helper.objective(np.array([single_result.estimated_thickness_um]))
                obj_multi = (
                    float(multi_result.objective_value)
                    if multi_result.objective_value is not None
                    else obj_helper.objective(np.array([multi_result.estimated_thickness_um]))
                )
                rel_improve = (obj_single - obj_multi) / max(obj_single, 1e-12)
                true_label = int(
                    (obj_single > 1e-12)
                    and (obj_multi < obj_single)
                    and (rel_improve >= self.config.router.improvement_margin)
                )
                pred_label = 1 if decision.route_label == "multi" else 0

                denom = max((d_s + d_m) / 2.0, 1e-12)
                err_proxy = abs(d_s - d_m) / denom * 100.0
                e_type = "ok"
                if pred_label == 1 and true_label == 0:
                    e_type = "fp"
                elif pred_label == 0 and true_label == 1:
                    e_type = "fn"

            route_labels.append(decision.route_label)
            if np.isfinite(pred_label) and np.isfinite(true_label):
                pred_use_multi.append(int(pred_label))
                true_use_multi.append(int(true_label))
            final_solver_results.append(final_solver)
            if np.isfinite(d_m):
                inter_method_dev.append(
                    self.method_eval.compute_inter_method_deviation(d_s, d_m)
                )
            rows.append(
                {
                    "sample_id": rec.sample_id,
                    "material_type": rec.material_type,
                    "incident_angle_deg": rec.incident_angle_deg,
                    "q_value": decision.q_value,
                    "f_norm": decision.f_norm,
                    "v_norm": decision.v_norm,
                    "route_label": decision.route_label,
                    "thickness_single_um": d_s,
                    "thickness_multi_um": d_m,
                    "thickness_final_um": final_solver.estimated_thickness_um,
                    "runtime_single_sec": single_result.runtime_sec,
                    "runtime_multi_sec": multi_result.runtime_sec if multi_result is not None else np.nan,
                    "runtime_final_sec": mode_runtime,
                    "obj_single": obj_single,
                    "obj_multi": obj_multi,
                    "true_label": true_label,
                    "pred_label": pred_label,
                    "error_proxy": err_proxy,
                    "error_type": e_type,
                }
            )

            pipeline_results.append(
                PipelineResult(
                    sample_id=rec.sample_id,
                    material_type=rec.material_type,
                    incident_angle_deg=rec.incident_angle_deg,
                    fft_features=feat,
                    routing=decision,
                    solver_result=final_solver,
                )
            )

        pairs = self.pairing_eval.build_pairs(pipeline_results)
        detail_df = pd.DataFrame(rows)
        if pred_use_multi and true_use_multi:
            fp_fn = self.method_eval.compute_fp_fn_rate(
                np.asarray(pred_use_multi), np.asarray(true_use_multi)
            )
        else:
            fp_fn = {"fp_rate": np.nan, "fn_rate": np.nan}
        route_stats = self.method_eval.compute_route_fraction(route_labels)
        runtime = self.runtime_eval.aggregate_runtime(final_solver_results)

        def _mean_pair(material: str) -> float:
            vals = [
                p.cross_angle_error_pct
                for p in pairs
                if p.material_type.lower() == material.lower()
            ]
            return float(np.mean(vals)) if vals else np.nan

        metrics = {
            "sic_consistency_pct": _mean_pair("sic"),
            "si_consistency_pct": _mean_pair("si"),
            "inter_method_deviation_pct": float(np.mean(inter_method_dev))
            if inter_method_dev
            else np.nan,
            "fp_rate": fp_fn["fp_rate"],
            "fn_rate": fp_fn["fn_rate"],
            "routed_to_multi_pct": route_stats["multi_fraction"] * 100.0
            if np.isfinite(route_stats["multi_fraction"])
            else np.nan,
        }
        return {
            "results": pipeline_results,
            "detail_df": detail_df,
            "metrics": metrics,
            "runtime": runtime,
            "route_stats": route_stats,
        }

    def _split_synthetic(
        self, records: List[SpectrumRecord], split_seed: int
    ) -> Tuple[List[SpectrumRecord], List[SpectrumRecord], List[SpectrumRecord]]:
        train_ratio = float(self.config.synthetic.get("train_ratio", 0.6))
        val_ratio = float(self.config.synthetic.get("val_ratio", 0.2))

        by_sample: Dict[str, List[SpectrumRecord]] = {}
        for r in records:
            by_sample.setdefault(r.sample_id, []).append(r)

        sample_ids = sorted(by_sample.keys())
        rng = np.random.default_rng(split_seed)
        rng.shuffle(sample_ids)
        n_total = len(sample_ids)
        n_train = int(n_total * train_ratio)
        n_val = int(n_total * val_ratio)
        train_ids = set(sample_ids[:n_train])
        val_ids = set(sample_ids[n_train : n_train + n_val])
        stress_ids = set(sample_ids[n_train + n_val :])

        train, val, stress = [], [], []
        for sid, recs in by_sample.items():
            if sid in train_ids:
                train.extend(recs)
            elif sid in val_ids:
                val.extend(recs)
            elif sid in stress_ids:
                stress.extend(recs)
        return train, val, stress

    def _generate_synthetic_records(self, noise_seed: int) -> List[SpectrumRecord]:
        benchmark = self.load_benchmark_records()
        grid = self._common_grid(benchmark)
        syn_cfg = self.config.synthetic
        noise_cfg = SyntheticNoiseConfig(
            poisson_scale=float(syn_cfg.get("poisson_scale", 2500.0)),
            gaussian_std=float(syn_cfg.get("gaussian_std", 0.01)),
            drift_strength=float(syn_cfg.get("drift_strength", 0.02)),
            fringe_removal_ratio=float(syn_cfg.get("fringe_removal_ratio", 0.05)),
            ils_sigma_points=float(syn_cfg.get("ils_sigma_points", 2.0)),
        )
        return self.synthetic_generator.generate_dataset(
            num_samples=int(syn_cfg.get("num_samples", 80)),
            wavenumber_cm1=grid,
            rng_seed=noise_seed,
            thickness_range_um=(
                float(syn_cfg.get("thickness_min_um", 5.0)),
                float(syn_cfg.get("thickness_max_um", 50.0)),
            ),
            incident_angles_deg=list(syn_cfg.get("incident_angles_deg", [10.0, 15.0])),
            material_type=str(syn_cfg.get("material_type", "sic")),
            noise_cfg=noise_cfg,
        )

    def calibrate_threshold(
        self,
        synthetic_records: List[SpectrumRecord],
        normalization_scheme: Tuple[float, float],
        split_seed: int,
    ) -> Tuple[CalibrationResult, FeatureNormalizer, pd.DataFrame]:
        train_records, val_records, stress_records = self._split_synthetic(
            synthetic_records, split_seed=split_seed
        )
        grid = self._common_grid(synthetic_records)

        train_rows = []
        for rec in train_records:
            pp, disp = self._prepare_record(
                rec,
                target_grid_cm1=grid,
                use_dispersion=True,
                use_suppression=True,
                constant_index_n=float(self.config.ablation.get("constant_index_n", 2.6)),
            )
            feat = self.feature_extractor.extract(pp, disp, self.resampler, self.fft_estimator)
            airy = AiryReflectanceModel(rec.incident_angle_deg)
            s_res = self.single_solver.solve(feat)
            m_res = self.multi_solver.solve(
                preprocess_result=pp,
                dispersion_result=disp,
                fft_feature=feat,
                airy_model=airy,
                init_thickness_um=s_res.estimated_thickness_um,
            )
            d_true = float(rec.metadata.get("true_thickness_um", np.nan))
            e_s = abs(s_res.estimated_thickness_um - d_true)
            e_m = abs(m_res.estimated_thickness_um - d_true)
            train_rows.append(
                {
                    "sample_id": rec.sample_id,
                    "angle": rec.incident_angle_deg,
                    "f": feat.finesse,
                    "v": feat.visibility,
                    "single_error": e_s,
                    "multi_error": e_m,
                }
            )

        train_df = pd.DataFrame(train_rows)
        labels = derive_multi_beam_label_from_synthetic(
            train_df["single_error"].to_numpy(dtype=float),
            train_df["multi_error"].to_numpy(dtype=float),
            improvement_margin=float(self.config.router.improvement_margin),
        )
        normalizer = FeatureNormalizer(normalization_scheme[0], normalization_scheme[1])
        normalizer.fit(
            train_df["f"].to_numpy(dtype=float), train_df["v"].to_numpy(dtype=float)
        )
        f_norm = np.array([normalizer.transform_f(x) for x in train_df["f"]])
        v_norm = np.array([normalizer.transform_v(x) for x in train_df["v"]])
        q_values = self.router.w_f * f_norm + self.router.w_v * v_norm
        calib = self.calibrator.search_threshold(
            q_values=q_values,
            labels_should_use_multi=labels,
            lambda_fp=self.router.lambda_fp,
            lambda_fn=self.router.lambda_fn,
            normalization_scheme=normalization_scheme,
        )

        val_rows = []
        if val_records:
            for rec in val_records:
                pp, disp = self._prepare_record(rec, grid, True, True, 2.6)
                feat = self.feature_extractor.extract(pp, disp, self.resampler, self.fft_estimator)
                airy = AiryReflectanceModel(rec.incident_angle_deg)
                s_res = self.single_solver.solve(feat)
                m_res = self.multi_solver.solve(pp, disp, feat, airy, s_res.estimated_thickness_um)
                d_true = float(rec.metadata.get("true_thickness_um", np.nan))
                val_rows.append(
                    {
                        "f": feat.finesse,
                        "v": feat.visibility,
                        "single_error": abs(s_res.estimated_thickness_um - d_true),
                        "multi_error": abs(m_res.estimated_thickness_um - d_true),
                    }
                )
            val_df = pd.DataFrame(val_rows)
            val_labels = derive_multi_beam_label_from_synthetic(
                val_df["single_error"].to_numpy(dtype=float),
                val_df["multi_error"].to_numpy(dtype=float),
                improvement_margin=float(self.config.router.improvement_margin),
            )
            val_q = self.router.w_f * np.array(
                [normalizer.transform_f(x) for x in val_df["f"]], dtype=float
            ) + self.router.w_v * np.array(
                [normalizer.transform_v(x) for x in val_df["v"]], dtype=float
            )
            p_fp, p_fn = self.calibrator.compute_fp_fn(val_q, val_labels, calib.threshold)
            cost = self.calibrator.compute_cost(
                p_fp, p_fn, self.router.lambda_fp, self.router.lambda_fn
            )
            calib = replace(calib, p_fp=p_fp, p_fn=p_fn, cost_value=cost)

        # Save split metadata for reproducibility
        split_dir = Path(self.config.output_dir) / "seedwise_csv" / f"split_seed_{split_seed}"
        split_dir.mkdir(parents=True, exist_ok=True)
        train_df.to_csv(split_dir / "calibration_train_features.csv", index=False)
        if val_rows:
            pd.DataFrame(val_rows).to_csv(split_dir / "calibration_val_features.csv", index=False)

        return calib, normalizer, train_df

    def execute_single_run(
        self, noise_seed: int, split_seed: int, normalization_scheme: Tuple[float, float]
    ) -> ExperimentRunSummary:
        synthetic_records = self._generate_synthetic_records(noise_seed=noise_seed)
        calib, normalizer, calib_train_df = self.calibrate_threshold(
            synthetic_records=synthetic_records,
            normalization_scheme=normalization_scheme,
            split_seed=split_seed,
        )
        deployed_threshold = float(
            calib.threshold + float(self.config.router.deployment_threshold_shift)
        )
        benchmark_records = self.load_benchmark_records()

        routing_eval = self._evaluate_mode(
            records=benchmark_records,
            threshold=deployed_threshold,
            normalizer=normalizer,
            mode="routing",
            use_dispersion=True,
            use_suppression=True,
            use_routing=True,
            constant_index_n=float(self.config.ablation.get("constant_index_n", 2.6)),
            compute_diagnostics=False,
        )
        single_eval = self._evaluate_mode(
            records=benchmark_records,
            threshold=deployed_threshold,
            normalizer=normalizer,
            mode="always_single",
            use_dispersion=True,
            use_suppression=True,
            use_routing=False,
            constant_index_n=float(self.config.ablation.get("constant_index_n", 2.6)),
            compute_diagnostics=False,
        )
        multi_eval = self._evaluate_mode(
            records=benchmark_records,
            threshold=deployed_threshold,
            normalizer=normalizer,
            mode="always_multi",
            use_dispersion=True,
            use_suppression=True,
            use_routing=False,
            constant_index_n=float(self.config.ablation.get("constant_index_n", 2.6)),
            compute_diagnostics=True,
        )

        # Recompute FP/FN from independent routing decisions and multi-diagnostic labels.
        routing_df = routing_eval["detail_df"][["sample_id", "incident_angle_deg", "route_label"]].copy()
        diag_df = multi_eval["detail_df"][["sample_id", "incident_angle_deg", "true_label"]].copy()
        merged_label_df = pd.merge(
            routing_df,
            diag_df,
            on=["sample_id", "incident_angle_deg"],
            how="inner",
        )
        if not merged_label_df.empty:
            pred_use_multi = (merged_label_df["route_label"] == "multi").astype(int).to_numpy(dtype=int)
            true_use_multi = pd.to_numeric(merged_label_df["true_label"], errors="coerce")
            valid = np.isfinite(true_use_multi)
            if np.any(valid):
                fp_fn = self.method_eval.compute_fp_fn_rate(
                    pred_use_multi[valid],
                    true_use_multi[valid].astype(int),
                )
            else:
                fp_fn = {"fp_rate": np.nan, "fn_rate": np.nan}
        else:
            fp_fn = {"fp_rate": np.nan, "fn_rate": np.nan}

        rt_r = routing_eval["runtime"]["total_runtime_sec"]
        rt_m = multi_eval["runtime"]["total_runtime_sec"]
        speedup_vs_multi = float(rt_m / max(rt_r, 1e-12))

        metrics = {
            "routing_sic_consistency_pct": routing_eval["metrics"]["sic_consistency_pct"],
            "routing_si_consistency_pct": routing_eval["metrics"]["si_consistency_pct"],
            "routing_fp_rate": fp_fn["fp_rate"],
            "routing_fn_rate": fp_fn["fn_rate"],
            "single_sic_consistency_pct": single_eval["metrics"]["sic_consistency_pct"],
            "multi_sic_consistency_pct": multi_eval["metrics"]["sic_consistency_pct"],
            "single_si_consistency_pct": single_eval["metrics"]["si_consistency_pct"],
            "multi_si_consistency_pct": multi_eval["metrics"]["si_consistency_pct"],
        }
        runtime_metrics = {
            "routing_runtime_per_spectrum_sec": routing_eval["runtime"]["runtime_per_spectrum_sec"],
            "single_runtime_per_spectrum_sec": single_eval["runtime"]["runtime_per_spectrum_sec"],
            "multi_runtime_per_spectrum_sec": multi_eval["runtime"]["runtime_per_spectrum_sec"],
            "routing_total_runtime_sec": routing_eval["runtime"]["total_runtime_sec"],
            "single_total_runtime_sec": single_eval["runtime"]["total_runtime_sec"],
            "multi_total_runtime_sec": multi_eval["runtime"]["total_runtime_sec"],
            "speedup_vs_always_multi": speedup_vs_multi,
        }
        route_stats = {
            "calibration_routed_to_multi_ratio": calib.routed_to_multi_ratio,
            "benchmark_routed_to_multi_ratio": routing_eval["route_stats"]["multi_fraction"],
            "calibrated_threshold_raw": float(calib.threshold),
            "deployment_threshold_shift": float(self.config.router.deployment_threshold_shift),
        }

        run_id = f"n{noise_seed}_s{split_seed}_norm{int(normalization_scheme[0])}_{int(normalization_scheme[1])}"
        summary = ExperimentRunSummary(
            run_id=run_id,
            noise_seed=int(noise_seed),
            split_seed=int(split_seed),
            normalization_scheme=(float(normalization_scheme[0]), float(normalization_scheme[1])),
            threshold=float(deployed_threshold),
            metrics=metrics,
            runtime_metrics=runtime_metrics,
            route_stats=route_stats,
        )

        out_dir = Path(self.config.output_dir) / "seedwise_csv" / run_id
        out_dir.mkdir(parents=True, exist_ok=True)
        routing_eval["detail_df"].to_csv(out_dir / "benchmark_routing_detail.csv", index=False)
        single_eval["detail_df"].to_csv(out_dir / "benchmark_always_single_detail.csv", index=False)
        multi_eval["detail_df"].to_csv(out_dir / "benchmark_always_multi_detail.csv", index=False)
        calib_train_df.to_csv(out_dir / "calibration_train_detail.csv", index=False)
        save_run_summary(summary, str(Path(self.config.output_dir) / "reports" / f"{run_id}.json"))

        return summary

    def run_repeated_experiments(self) -> pd.DataFrame:
        runner = RepeatedExperimentRunner(self.config, self)
        summaries = runner.run_all()
        df = runner.to_dataframe(summaries)
        self.table_builder.save_repeated_summary_table(df, "table2_repeated_runs_seedwise.csv")

        # Aggregate mean ± std table
        agg_rows = []
        for method in ["routing", "single", "multi"]:
            sic_col = f"metric__{method}_sic_consistency_pct"
            si_col = f"metric__{method}_si_consistency_pct"
            rt_col = f"runtime__{method}_runtime_per_spectrum_sec"
            tt_col = f"runtime__{method}_total_runtime_sec"
            if sic_col not in df.columns:
                continue
            agg_rows.append(
                {
                    "Method": method,
                    "4H-SiC consistency (%)": f"{df[sic_col].mean():.4f} ± {df[sic_col].std(ddof=0):.4f}",
                    "Si consistency (%)": f"{df[si_col].mean():.4f} ± {df[si_col].std(ddof=0):.4f}"
                    if si_col in df
                    else "nan ± nan",
                    "Runtime / spectrum (s)": f"{df[rt_col].mean():.4f} ± {df[rt_col].std(ddof=0):.4f}"
                    if rt_col in df
                    else "nan ± nan",
                    "Total runtime (s)": f"{df[tt_col].mean():.4f} ± {df[tt_col].std(ddof=0):.4f}"
                    if tt_col in df
                    else "nan ± nan",
                }
            )
        agg_df = pd.DataFrame(agg_rows)
        self.table_builder.save_repeated_summary_table(agg_df, "table2_repeated_runs_mean_std.csv")

        # Table 3: threshold stability by normalization scheme
        table3_rows = []
        gcols = ["norm_low", "norm_high"]
        for (nlow, nhigh), g in df.groupby(gcols):
            table3_rows.append(
                {
                    "Normalization": f"(P{nlow:g},P{nhigh:g})",
                    "Q_thr_mean": float(g["threshold"].mean()),
                    "Q_thr_std": float(g["threshold"].std(ddof=0)),
                    "P_FP_mean": float(g["metric__routing_fp_rate"].mean())
                    if "metric__routing_fp_rate" in g.columns
                    else np.nan,
                    "P_FP_std": float(g["metric__routing_fp_rate"].std(ddof=0))
                    if "metric__routing_fp_rate" in g.columns
                    else np.nan,
                    "P_FN_mean": float(g["metric__routing_fn_rate"].mean())
                    if "metric__routing_fn_rate" in g.columns
                    else np.nan,
                    "P_FN_std": float(g["metric__routing_fn_rate"].std(ddof=0))
                    if "metric__routing_fn_rate" in g.columns
                    else np.nan,
                }
            )
        table3_df = pd.DataFrame(table3_rows)
        self.table_builder.save_threshold_table(table3_df, "table3_threshold_stability.csv")

        self.figure_builder.plot_repeated_box(df, "fig4_repeated_box.png")
        self.figure_builder.plot_threshold_distribution(df, "fig5_threshold_distribution.png")
        return df

    def execute_ablation_variant(self, variant_name: str) -> pd.DataFrame:
        noise_seed = int(self.config.repeat.noise_seeds[0])
        split_seed = int(self.config.repeat.split_seeds[0])
        norm = self._default_norm_scheme()

        synthetic_records = self._generate_synthetic_records(noise_seed=noise_seed)
        calib, normalizer, _ = self.calibrate_threshold(synthetic_records, norm, split_seed)
        benchmark_records = self.load_benchmark_records()

        configs = {
            "constant_index_fft": dict(
                mode="always_single",
                use_dispersion=False,
                use_suppression=False,
                use_routing=False,
            ),
            "ld_corrected_fft": dict(
                mode="always_single",
                use_dispersion=True,
                use_suppression=False,
                use_routing=False,
            ),
            "dispersion_suppression": dict(
                mode="always_single",
                use_dispersion=True,
                use_suppression=True,
                use_routing=False,
            ),
            "full_routing": dict(
                mode="routing",
                use_dispersion=True,
                use_suppression=True,
                use_routing=True,
            ),
        }
        if variant_name not in configs:
            raise ValueError(f"Unknown ablation variant: {variant_name}")
        c = configs[variant_name]
        result = self._evaluate_mode(
            records=benchmark_records,
            threshold=calib.threshold,
            normalizer=normalizer,
            mode=c["mode"],
            use_dispersion=c["use_dispersion"],
            use_suppression=c["use_suppression"],
            use_routing=c["use_routing"],
            constant_index_n=float(self.config.ablation.get("constant_index_n", 2.6)),
        )
        row = pd.DataFrame(
            [
                {
                    "configuration": variant_name,
                    "sic_consistency_pct": result["metrics"]["sic_consistency_pct"],
                    "si_consistency_pct": result["metrics"]["si_consistency_pct"],
                    "runtime_per_spectrum_sec": result["runtime"]["runtime_per_spectrum_sec"],
                }
            ]
        )
        return row

    def run_ablation(self) -> pd.DataFrame:
        runner = AblationRunner(lambda: FTIRPipelineRunner(copy.deepcopy(self.config)))
        df = runner.run_all()
        mapping = {
            "constant_index_fft": "Constant-index FFT",
            "ld_corrected_fft": "LD-corrected FFT",
            "dispersion_suppression": "Dispersion + suppression",
            "full_routing": "Full routing framework",
        }
        df["configuration"] = df["configuration"].map(mapping).fillna(df["configuration"])
        self.table_builder.save_ablation_table(df, "table1_ablation.csv")
        self.figure_builder.plot_ablation_bar(df, "fig2_ablation_bar.png")
        return df

    def run_tradeoff_comparison(self) -> pd.DataFrame:
        summary = self.execute_single_run(
            noise_seed=int(self.config.repeat.noise_seeds[0]),
            split_seed=int(self.config.repeat.split_seeds[0]),
            normalization_scheme=self._default_norm_scheme(),
        )
        rt = summary.runtime_metrics
        mt = summary.metrics
        rows = [
            {
                "method": "always_single",
                "sic_consistency_pct": mt["single_sic_consistency_pct"],
                "si_consistency_pct": mt["single_si_consistency_pct"],
                "runtime_per_spectrum_sec": rt["single_runtime_per_spectrum_sec"],
                "total_runtime_sec": rt["single_total_runtime_sec"],
                "speedup": rt["multi_total_runtime_sec"] / max(rt["single_total_runtime_sec"], 1e-12),
            },
            {
                "method": "always_multi",
                "sic_consistency_pct": mt["multi_sic_consistency_pct"],
                "si_consistency_pct": mt["multi_si_consistency_pct"],
                "runtime_per_spectrum_sec": rt["multi_runtime_per_spectrum_sec"],
                "total_runtime_sec": rt["multi_total_runtime_sec"],
                "speedup": 1.0,
            },
            {
                "method": "routing",
                "sic_consistency_pct": mt["routing_sic_consistency_pct"],
                "si_consistency_pct": mt["routing_si_consistency_pct"],
                "runtime_per_spectrum_sec": rt["routing_runtime_per_spectrum_sec"],
                "total_runtime_sec": rt["routing_total_runtime_sec"],
                "speedup": rt["speedup_vs_always_multi"],
            },
        ]
        df = pd.DataFrame(rows)
        self.table_builder.save_tradeoff_table(df, "table6_tradeoff.csv")
        self.figure_builder.plot_accuracy_runtime_tradeoff(df, "fig9_accuracy_runtime_tradeoff.png")

        # Figure 3: routing boundary behavior (Q vs error)
        routing_detail = (
            Path(self.config.output_dir)
            / "seedwise_csv"
            / summary.run_id
            / "benchmark_routing_detail.csv"
        )
        if routing_detail.exists():
            try:
                detail_df = pd.read_csv(routing_detail)
                if {"q_value", "error_proxy", "error_type"}.issubset(detail_df.columns):
                    self.figure_builder.plot_q_vs_error(detail_df, "fig3_q_vs_error.png")
            except Exception:
                pass
        return df

    def run_sensitivity(self) -> pd.DataFrame:
        noise_seed = int(self.config.repeat.noise_seeds[0])
        split_seed = int(self.config.repeat.split_seeds[0])
        norm = self._default_norm_scheme()

        baseline_syn = self._generate_synthetic_records(noise_seed)
        calib, normalizer, _ = self.calibrate_threshold(baseline_syn, norm, split_seed)
        benchmark_records = self.load_benchmark_records()
        baseline_summary = self.execute_single_run(noise_seed, split_seed, norm)
        baseline_sic = float(baseline_summary.metrics["routing_sic_consistency_pct"])
        baseline_fp = float(baseline_summary.metrics["routing_fp_rate"])

        rows = []

        def add_row(
            parameter: str,
            setting,
            condition_value: float,
            sic: float,
            si: float,
            fp: float,
            fn: float,
            runtime: float,
            scope: str,
        ) -> None:
            rows.append(
                {
                    "parameter": parameter,
                    "setting": str(setting),
                    "condition_value": float(condition_value),
                    "sic_consistency_pct": float(sic),
                    "si_consistency_pct": float(si) if np.isfinite(si) else np.nan,
                    "fp_rate": float(fp) if np.isfinite(fp) else np.nan,
                    "fn_rate": float(fn) if np.isfinite(fn) else np.nan,
                    "runtime_per_spectrum_sec": float(runtime),
                    "scope": scope,
                }
            )

        # Parameter 1: threshold shift (main)
        for delta in self.config.sensitivity.get("threshold_shifts", [-0.1, -0.05, 0.0, 0.05, 0.1]):
            ev = self._evaluate_mode(
                records=benchmark_records,
                threshold=calib.threshold + float(delta),
                normalizer=normalizer,
                mode="routing",
                use_dispersion=True,
                use_suppression=True,
                use_routing=True,
            )
            add_row(
                "Q_thr_shift",
                float(delta),
                float(delta),
                ev["metrics"]["sic_consistency_pct"],
                ev["metrics"]["si_consistency_pct"],
                ev["metrics"]["fp_rate"],
                ev["metrics"]["fn_rate"],
                ev["runtime"]["runtime_per_spectrum_sec"],
                "main",
            )

        # Parameter 1-extreme
        for delta in self.config.sensitivity.get(
            "threshold_shifts_extreme", [-0.20, -0.15, 0.15, 0.20]
        ):
            ev = self._evaluate_mode(
                records=benchmark_records,
                threshold=calib.threshold + float(delta),
                normalizer=normalizer,
                mode="routing",
                use_dispersion=True,
                use_suppression=True,
                use_routing=True,
            )
            add_row(
                "Q_thr_shift",
                float(delta),
                float(delta),
                ev["metrics"]["sic_consistency_pct"],
                ev["metrics"]["si_consistency_pct"],
                ev["metrics"]["fp_rate"],
                ev["metrics"]["fn_rate"],
                ev["runtime"]["runtime_per_spectrum_sec"],
                "extreme",
            )

        # Parameter 2: weights (main)
        for wf, wv in self.config.sensitivity.get(
            "weight_pairs", [(0.2, 0.8), (0.4, 0.6), (0.5, 0.5), (0.6, 0.4), (0.8, 0.2)]
        ):
            runner = self._clone_with_overrides({"router": {"w_f": wf, "w_v": wv}})
            s = runner.execute_single_run(noise_seed, split_seed, norm)
            add_row(
                "weights",
                f"({wf},{wv})",
                float(wf),
                s.metrics["routing_sic_consistency_pct"],
                s.metrics["routing_si_consistency_pct"],
                s.metrics["routing_fp_rate"],
                s.metrics["routing_fn_rate"],
                s.runtime_metrics["routing_runtime_per_spectrum_sec"],
                "main",
            )

        # Parameter 2-extreme
        for wf, wv in self.config.sensitivity.get(
            "weight_pairs_extreme",
            [(0.95, 0.05), (0.90, 0.10), (0.10, 0.90), (0.05, 0.95)],
        ):
            runner = self._clone_with_overrides({"router": {"w_f": wf, "w_v": wv}})
            s = runner.execute_single_run(noise_seed, split_seed, norm)
            add_row(
                "weights",
                f"({wf},{wv})",
                float(wf),
                s.metrics["routing_sic_consistency_pct"],
                s.metrics["routing_si_consistency_pct"],
                s.metrics["routing_fp_rate"],
                s.metrics["routing_fn_rate"],
                s.runtime_metrics["routing_runtime_per_spectrum_sec"],
                "extreme",
            )

        # Parameter 3: sigma (main)
        for sigma in self.config.sensitivity.get("sigma_list", [5, 10, 15, 20]):
            runner = self._clone_with_overrides({"preprocess": {"suppression_sigma_cm1": sigma}})
            s = runner.execute_single_run(noise_seed, split_seed, norm)
            add_row(
                "sigma_cm1",
                float(sigma),
                float(sigma),
                s.metrics["routing_sic_consistency_pct"],
                s.metrics["routing_si_consistency_pct"],
                s.metrics["routing_fp_rate"],
                s.metrics["routing_fn_rate"],
                s.runtime_metrics["routing_runtime_per_spectrum_sec"],
                "main",
            )

        # Parameter 3-extreme
        for sigma in self.config.sensitivity.get("sigma_list_extreme", [2, 30, 40]):
            runner = self._clone_with_overrides({"preprocess": {"suppression_sigma_cm1": sigma}})
            s = runner.execute_single_run(noise_seed, split_seed, norm)
            add_row(
                "sigma_cm1",
                float(sigma),
                float(sigma),
                s.metrics["routing_sic_consistency_pct"],
                s.metrics["routing_si_consistency_pct"],
                s.metrics["routing_fp_rate"],
                s.metrics["routing_fn_rate"],
                s.runtime_metrics["routing_runtime_per_spectrum_sec"],
                "extreme",
            )

        # Parameter 4: normalization (main)
        for nlow, nhigh in self.config.sensitivity.get(
            "normalization_list", [(1, 99), (5, 95), (10, 90), (20, 80)]
        ):
            s = self.execute_single_run(noise_seed, split_seed, (float(nlow), float(nhigh)))
            add_row(
                "normalization",
                f"({nlow},{nhigh})",
                float(nlow),
                s.metrics["routing_sic_consistency_pct"],
                s.metrics["routing_si_consistency_pct"],
                s.metrics["routing_fp_rate"],
                s.metrics["routing_fn_rate"],
                s.runtime_metrics["routing_runtime_per_spectrum_sec"],
                "main",
            )

        # Parameter 4-extreme
        for nlow, nhigh in self.config.sensitivity.get(
            "normalization_list_extreme", [(25, 75), (0.5, 99.5)]
        ):
            s = self.execute_single_run(noise_seed, split_seed, (float(nlow), float(nhigh)))
            add_row(
                "normalization",
                f"({nlow},{nhigh})",
                float(nlow),
                s.metrics["routing_sic_consistency_pct"],
                s.metrics["routing_si_consistency_pct"],
                s.metrics["routing_fp_rate"],
                s.metrics["routing_fn_rate"],
                s.runtime_metrics["routing_runtime_per_spectrum_sec"],
                "extreme",
            )

        # Parameter 5: cost ratio (main)
        for ratio in self.config.sensitivity.get("cost_ratios", [[1, 1], [2, 1], [3, 1]]):
            lam_fn, lam_fp = float(ratio[0]), float(ratio[1])
            runner = self._clone_with_overrides(
                {"router": {"lambda_fn": lam_fn, "lambda_fp": lam_fp}}
            )
            s = runner.execute_single_run(noise_seed, split_seed, norm)
            add_row(
                "cost_ratio_fn_fp",
                f"{lam_fn}:{lam_fp}",
                lam_fn / max(lam_fp, 1e-12),
                s.metrics["routing_sic_consistency_pct"],
                s.metrics["routing_si_consistency_pct"],
                s.metrics["routing_fp_rate"],
                s.metrics["routing_fn_rate"],
                s.runtime_metrics["routing_runtime_per_spectrum_sec"],
                "main",
            )

        df = pd.DataFrame(rows)
        main_df = df[df["scope"] == "main"].copy()
        extreme_df = df[df["scope"] == "extreme"].copy()

        # Table 4: main sensitivity
        self.table_builder.save_sensitivity_table(main_df, "table4_sensitivity.csv")

        # Table 5: extreme sensitivity appendix
        if not extreme_df.empty:
            def _interpret(row):
                sic = row["sic_consistency_pct"]
                fp = row["fp_rate"]
                if np.isfinite(sic) and sic <= baseline_sic * 1.2 and (
                    (not np.isfinite(fp)) or fp <= baseline_fp + 0.1
                ):
                    return "mild degradation / stable"
                if np.isfinite(sic) and sic <= baseline_sic * 2.0:
                    return "moderate degradation"
                return "strong degradation"

            t5 = pd.DataFrame(
                {
                    "Parameter": extreme_df["parameter"],
                    "Extreme setting": extreme_df["setting"],
                    "4H-SiC consistency (%)": extreme_df["sic_consistency_pct"],
                    "FP (%)": extreme_df["fp_rate"] * 100.0,
                    "FN (%)": extreme_df["fn_rate"] * 100.0,
                    "Runtime (s)": extreme_df["runtime_per_spectrum_sec"],
                    "Interpretation": extreme_df.apply(_interpret, axis=1),
                }
            )
        else:
            t5 = pd.DataFrame(
                columns=[
                    "Parameter",
                    "Extreme setting",
                    "4H-SiC consistency (%)",
                    "FP (%)",
                    "FN (%)",
                    "Runtime (s)",
                    "Interpretation",
                ]
            )
        self.table_builder.save_sensitivity_table(t5, "table5_extreme_params.csv")

        # Figures
        self.figure_builder.plot_sensitivity_curve(main_df, "condition_value", "fig6_sensitivity_curve.png")
        self.figure_builder.plot_weight_sensitivity(df, "fig7_weight_sensitivity.png")
        self.figure_builder.plot_sigma_sensitivity(df, "fig8_sigma_sensitivity.png")
        return df

    def execute_stress_condition(
        self, condition_type: str, condition_value, overrides: Optional[Dict[str, object]] = None
    ) -> Dict[str, object]:
        runner = self if not overrides else self._clone_with_overrides(overrides)
        summary = runner.execute_single_run(
            noise_seed=int(runner.config.repeat.noise_seeds[0]),
            split_seed=int(runner.config.repeat.split_seeds[0]),
            normalization_scheme=runner._default_norm_scheme(),
        )
        return {
            "condition_type": condition_type,
            "condition_value": condition_value,
            "sic_consistency_pct": summary.metrics["routing_sic_consistency_pct"],
            "si_consistency_pct": summary.metrics["routing_si_consistency_pct"],
            "fp_rate": summary.metrics["routing_fp_rate"],
            "fn_rate": summary.metrics["routing_fn_rate"],
            "runtime_per_spectrum_sec": summary.runtime_metrics["routing_runtime_per_spectrum_sec"],
        }

    def run_stress_tests(self) -> Dict[str, pd.DataFrame]:
        runner = StressTestRunner(lambda: FTIRPipelineRunner(copy.deepcopy(self.config)))
        out = runner.run_all()
        for key, df in out.items():
            save_dataframe(df, str(Path(self.config.output_dir) / "tables" / f"stress_{key}.csv"))
        merged = pd.concat(out.values(), ignore_index=True)
        self.figure_builder.plot_graceful_degradation(merged, "fig10_graceful_degradation.png")
        return out

    def export_all_reports(self) -> Dict[str, object]:
        stress_out = self.run_stress_tests()
        report = {
            "forward_validation": self.run_forward_validation(),
            "ablation": self.run_ablation().to_dict(orient="records"),
            "repeated_runs": self.run_repeated_experiments().head(5).to_dict(orient="records"),
            "sensitivity": self.run_sensitivity().head(5).to_dict(orient="records"),
            "tradeoff": self.run_tradeoff_comparison().to_dict(orient="records"),
            "stress": {k: v.head(5).to_dict(orient="records") for k, v in stress_out.items()},
        }
        out = Path(self.config.output_dir) / "reports" / "final_report_snapshot.json"
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report


def parse_args():
    parser = argparse.ArgumentParser(description="FTIR decision-layer experiment runner")
    parser.add_argument("--config", type=str, default="configs/benchmark.yaml")
    parser.add_argument(
        "--mode",
        type=str,
        default="full",
        choices=[
            "full",
            "forward",
            "ablation",
            "repeated",
            "sensitivity",
            "stress",
            "tradeoff",
            "single_run",
        ],
    )
    parser.add_argument("--noise-seed", type=int, default=11)
    parser.add_argument("--split-seed", type=int, default=101)
    parser.add_argument("--norm-low", type=float, default=5.0)
    parser.add_argument("--norm-high", type=float, default=95.0)
    return parser.parse_args()


def main():
    args = parse_args()
    config = build_experiment_config(args.config)
    runner = FTIRPipelineRunner(config)

    if args.mode == "forward":
        out = runner.run_forward_validation()
    elif args.mode == "ablation":
        out = runner.run_ablation().to_dict(orient="records")
    elif args.mode == "repeated":
        out = runner.run_repeated_experiments().to_dict(orient="records")
    elif args.mode == "sensitivity":
        out = runner.run_sensitivity().to_dict(orient="records")
    elif args.mode == "stress":
        out = {k: v.to_dict(orient="records") for k, v in runner.run_stress_tests().items()}
    elif args.mode == "tradeoff":
        out = runner.run_tradeoff_comparison().to_dict(orient="records")
    elif args.mode == "single_run":
        summary = runner.execute_single_run(
            noise_seed=args.noise_seed,
            split_seed=args.split_seed,
            normalization_scheme=(args.norm_low, args.norm_high),
        )
        out = {
            "run_id": summary.run_id,
            "threshold": summary.threshold,
            "metrics": summary.metrics,
            "runtime_metrics": summary.runtime_metrics,
            "route_stats": summary.route_stats,
        }
    else:
        out = runner.export_all_reports()

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
