from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
from scipy.signal import fftconvolve

from .types import DispersionResult, SpectrumRecord


class LorentzDrudeModel:
    def __init__(
        self,
        epsilon_inf: float,
        phonon_params: List[dict],
        plasma_freq: float = 0.0,
        plasma_gamma: float = 0.0,
        incident_angle_deg: float = 0.0,
    ):
        self.epsilon_inf = float(epsilon_inf)
        self.phonon_params = phonon_params
        self.plasma_freq = float(plasma_freq)
        self.plasma_gamma = float(plasma_gamma)
        self.incident_angle_deg = float(incident_angle_deg)

    def compute_epsilon(self, wavenumber_cm1: np.ndarray) -> np.ndarray:
        w = np.asarray(wavenumber_cm1, dtype=float)
        eps = np.full_like(w, self.epsilon_inf, dtype=np.complex128)
        eps_num = 1e-12
        for p in self.phonon_params:
            s = float(p.get("strength", p.get("S", 0.0)))
            w_to = float(p.get("to_cm1", p.get("omega_to", 0.0)))
            gamma = float(p.get("gamma_cm1", p.get("gamma", 1.0)))
            denom = (w_to**2 - w**2) - 1j * gamma * w
            eps += s * (w_to**2) / (denom + eps_num)

        if self.plasma_freq > 0.0:
            denom_d = w**2 + 1j * self.plasma_gamma * w
            eps -= self.plasma_freq**2 / (denom_d + eps_num)
        return eps

    def compute_refractive_index(self, wavenumber_cm1: np.ndarray) -> DispersionResult:
        epsilon_complex = self.compute_epsilon(wavenumber_cm1)
        n_complex = np.sqrt(epsilon_complex + 0j)
        n_real = np.real(n_complex)
        k_imag = np.imag(n_complex)
        k_space = self.compute_k_space(wavenumber_cm1, n_real)
        return DispersionResult(
            wavenumber_cm1=np.asarray(wavenumber_cm1, dtype=float),
            epsilon_complex=epsilon_complex,
            n_complex=n_complex,
            n_real=n_real,
            k_imag=k_imag,
            k_space=k_space,
            metadata={"incident_angle_deg": self.incident_angle_deg},
        )

    def compute_k_space(self, wavenumber_cm1: np.ndarray, n_real: np.ndarray) -> np.ndarray:
        theta0 = np.deg2rad(self.incident_angle_deg)
        sin_theta_t = np.sin(theta0) / np.maximum(np.abs(n_real), 1e-8)
        sin_theta_t = np.clip(sin_theta_t, -1.0, 1.0)
        cos_theta_t = np.sqrt(1.0 - sin_theta_t**2)
        # k in rad / um (wavenumber cm^-1 -> um^-1 uses 1e-4)
        return 2.0 * np.pi * n_real * cos_theta_t * np.asarray(wavenumber_cm1) * 1e-4


class AiryReflectanceModel:
    def __init__(self, incident_angle_deg: float, substrate_n: float = 3.42):
        self.incident_angle_deg = float(incident_angle_deg)
        self.substrate_n = float(substrate_n)

    def compute_phase(
        self, wavenumber_cm1: np.ndarray, n_real: np.ndarray, thickness_um: float
    ) -> np.ndarray:
        theta0 = np.deg2rad(self.incident_angle_deg)
        sin_theta_t = np.sin(theta0) / np.maximum(np.abs(n_real), 1e-8)
        sin_theta_t = np.clip(sin_theta_t, -1.0, 1.0)
        cos_theta_t = np.sqrt(1.0 - sin_theta_t**2)
        thickness_cm = thickness_um * 1e-4
        return 4.0 * np.pi * n_real * cos_theta_t * thickness_cm * wavenumber_cm1

    def compute_reflectance(
        self, wavenumber_cm1: np.ndarray, n_complex: np.ndarray, thickness_um: float
    ) -> np.ndarray:
        wv = np.asarray(wavenumber_cm1, dtype=float)
        n = np.asarray(n_complex, dtype=np.complex128)
        n0 = 1.0 + 0j
        ns = self.substrate_n + 0j
        theta0 = np.deg2rad(self.incident_angle_deg)
        cos0 = np.cos(theta0)

        sin_t = np.sin(theta0) * n0 / np.maximum(np.abs(n), 1e-12)
        sin_t = np.clip(np.real(sin_t), -1.0, 1.0)
        cos_t = np.sqrt(1.0 - sin_t**2)

        sin_s = np.sin(theta0) * n0 / np.maximum(np.abs(ns), 1e-12)
        sin_s = np.clip(np.real(sin_s), -1.0, 1.0)
        cos_s = np.sqrt(1.0 - sin_s**2)

        r01 = (n0 * cos0 - n * cos_t) / (n0 * cos0 + n * cos_t + 1e-12)
        r12 = (n * cos_t - ns * cos_s) / (n * cos_t + ns * cos_s + 1e-12)

        thickness_cm = float(thickness_um) * 1e-4
        delta = 2.0 * np.pi * n * cos_t * thickness_cm * wv
        exp_term = np.exp(2j * delta)
        r_total = (r01 + r12 * exp_term) / (1.0 + r01 * r12 * exp_term + 1e-12)
        reflectance = np.abs(r_total) ** 2
        return np.clip(reflectance, 0.0, 1.2)


@dataclass
class SyntheticNoiseConfig:
    poisson_scale: float = 2500.0
    gaussian_std: float = 0.01
    drift_strength: float = 0.02
    fringe_removal_ratio: float = 0.05
    ils_sigma_points: float = 2.0


class SyntheticSpectrumGenerator:
    def __init__(self, ld_model: LorentzDrudeModel):
        self.ld_model = ld_model

    def sample_thickness(
        self, rng: np.random.Generator, low_um: float, high_um: float
    ) -> float:
        return float(rng.uniform(low_um, high_um))

    def add_instrument_line_shape(self, signal: np.ndarray, sigma_points: float) -> np.ndarray:
        sigma = max(float(sigma_points), 1e-6)
        radius = max(3, int(np.ceil(4 * sigma)))
        x = np.arange(-radius, radius + 1)
        kernel = np.exp(-0.5 * (x / sigma) ** 2)
        kernel /= np.sum(kernel)
        return fftconvolve(signal, kernel, mode="same")

    def add_baseline_drift(
        self, wavenumber_cm1: np.ndarray, signal: np.ndarray, drift_strength: float, rng: np.random.Generator
    ) -> np.ndarray:
        x = (wavenumber_cm1 - wavenumber_cm1.min()) / (
            (wavenumber_cm1.max() - wavenumber_cm1.min()) + 1e-12
        )
        a = rng.normal(0.0, drift_strength)
        b = rng.normal(0.0, drift_strength * 0.5)
        drift = a * (x - 0.5) + b * ((x - 0.5) ** 2)
        return signal + drift

    def add_mixed_noise(
        self,
        signal: np.ndarray,
        poisson_scale: float,
        gaussian_std: float,
        rng: np.random.Generator,
    ) -> np.ndarray:
        positive = np.clip(signal, 0.0, None)
        counts = np.clip(positive * poisson_scale, 0.0, None)
        poisson_noisy = rng.poisson(counts) / max(poisson_scale, 1e-12)
        gaussian = rng.normal(0.0, gaussian_std, size=signal.shape)
        return poisson_noisy + gaussian

    def apply_fringe_degradation(
        self, signal: np.ndarray, removal_ratio: float, rng: np.random.Generator
    ) -> np.ndarray:
        out = signal.copy()
        ratio = float(np.clip(removal_ratio, 0.0, 0.95))
        if ratio <= 0.0:
            return out
        n = len(out)
        span = max(5, int(n * ratio))
        start = int(rng.integers(0, max(1, n - span)))
        segment = out[start : start + span]
        # smooth and attenuate a local band to mimic fringe loss
        smoothed = np.convolve(segment, np.ones(9) / 9.0, mode="same")
        out[start : start + span] = 0.5 * segment + 0.5 * smoothed
        return out

    def generate_one(
        self,
        sample_id: str,
        material_type: str,
        wavenumber_cm1: np.ndarray,
        thickness_um: float,
        rng: np.random.Generator,
        incident_angle_deg: float,
        noise_cfg: SyntheticNoiseConfig,
    ) -> SpectrumRecord:
        self.ld_model.incident_angle_deg = float(incident_angle_deg)
        disp = self.ld_model.compute_refractive_index(wavenumber_cm1)
        airy = AiryReflectanceModel(incident_angle_deg=incident_angle_deg)
        signal = airy.compute_reflectance(wavenumber_cm1, disp.n_complex, thickness_um)
        signal = self.add_instrument_line_shape(signal, noise_cfg.ils_sigma_points)
        signal = self.add_baseline_drift(
            wavenumber_cm1, signal, noise_cfg.drift_strength, rng
        )
        signal = self.add_mixed_noise(
            signal, noise_cfg.poisson_scale, noise_cfg.gaussian_std, rng
        )
        signal = self.apply_fringe_degradation(signal, noise_cfg.fringe_removal_ratio, rng)
        signal = np.clip(signal, 0.0, 1.2)
        return SpectrumRecord(
            sample_id=sample_id,
            material_type=material_type,
            incident_angle_deg=float(incident_angle_deg),
            wavenumber_cm1=np.asarray(wavenumber_cm1, dtype=float),
            reflectance=signal,
            metadata={
                "synthetic": True,
                "true_thickness_um": float(thickness_um),
                "noise_cfg": noise_cfg.__dict__.copy(),
            },
        )

    def generate_dataset(
        self,
        num_samples: int,
        wavenumber_cm1: np.ndarray,
        rng_seed: int,
        thickness_range_um: Tuple[float, float],
        incident_angles_deg: List[float],
        material_type: str = "sic",
        noise_cfg: SyntheticNoiseConfig | None = None,
    ) -> List[SpectrumRecord]:
        rng = np.random.default_rng(rng_seed)
        noise_cfg = noise_cfg or SyntheticNoiseConfig()
        out: List[SpectrumRecord] = []
        low, high = thickness_range_um
        for i in range(int(num_samples)):
            d_true = self.sample_thickness(rng, low, high)
            sample_id = f"syn_{i:04d}"
            for angle in incident_angles_deg:
                out.append(
                    self.generate_one(
                        sample_id=sample_id,
                        material_type=material_type,
                        wavenumber_cm1=wavenumber_cm1,
                        thickness_um=d_true,
                        rng=rng,
                        incident_angle_deg=float(angle),
                        noise_cfg=noise_cfg,
                    )
                )
        return out


def forward_model_sanity_check(
    model: LorentzDrudeModel, reference_df, wavenumber_cm1: np.ndarray
) -> Dict[str, float]:
    disp = model.compute_refractive_index(wavenumber_cm1)
    if reference_df is None or len(reference_df) == 0:
        return {"rmse_n": np.nan, "peak_shift_cm1": np.nan, "band_error": np.nan}

    ref = reference_df.copy()
    if not {"wavenumber_cm1", "n_ref"}.issubset(ref.columns):
        raise ValueError("reference_df must contain columns: wavenumber_cm1, n_ref")

    n_interp = np.interp(ref["wavenumber_cm1"], disp.wavenumber_cm1, disp.n_real)
    rmse_n = float(np.sqrt(np.mean((n_interp - ref["n_ref"]) ** 2)))

    peak_idx_model = int(np.argmax(np.abs(np.gradient(disp.n_real))))
    peak_model = float(disp.wavenumber_cm1[peak_idx_model])
    peak_idx_ref = int(np.argmax(np.abs(np.gradient(ref["n_ref"].to_numpy(dtype=float)))))
    peak_ref = float(ref["wavenumber_cm1"].iloc[peak_idx_ref])
    peak_shift = abs(peak_model - peak_ref)

    band_mask = (disp.wavenumber_cm1 >= 750) & (disp.wavenumber_cm1 <= 1000)
    band_error = float(np.std(disp.n_real[band_mask])) if np.any(band_mask) else np.nan
    return {"rmse_n": rmse_n, "peak_shift_cm1": float(peak_shift), "band_error": band_error}
