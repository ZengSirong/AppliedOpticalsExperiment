import numpy as np

from src.forward_model import AiryReflectanceModel
from src.solvers import MultiBeamSolver, SingleBeamSolver
from src.types import DispersionResult, FFTFeatureResult, PreprocessResult


def test_single_solver_runs():
    feat = FFTFeatureResult(
        sample_id="s1",
        incident_angle_deg=10.0,
        uniform_k_grid=np.linspace(0, 1, 10),
        resampled_signal=np.linspace(0, 1, 10),
        fft_freq=np.linspace(0, 10, 10),
        fft_amp=np.linspace(0, 1, 10),
        peak_index=2,
        peak_freq=4.0,
        peak_amp=0.9,
        peak_width=1.0,
        single_beam_thickness_um=2.0,
        visibility=0.8,
        finesse=1.5,
    )
    out = SingleBeamSolver().solve(feat)
    assert out.estimated_thickness_um > 0


def test_multi_solver_runs():
    n = 128
    wv = np.linspace(400, 4000, n)
    sig = 0.5 + 0.05 * np.sin(np.linspace(0, 18, n))
    pp = PreprocessResult(
        sample_id="s1",
        incident_angle_deg=10.0,
        wavenumber_cm1=wv,
        reflectance_raw=sig,
        reflectance_detrended=sig,
        reflectance_smoothed=sig,
        suppression_mask=np.ones_like(sig),
        reflectance_masked=sig,
    )
    disp = DispersionResult(
        wavenumber_cm1=wv,
        epsilon_complex=np.ones_like(sig, dtype=np.complex128) * 4.0,
        n_complex=np.ones_like(sig, dtype=np.complex128) * 2.0,
        n_real=np.ones_like(sig) * 2.0,
        k_imag=np.zeros_like(sig),
        k_space=np.linspace(0.1, 2.0, n),
    )
    feat = FFTFeatureResult(
        sample_id="s1",
        incident_angle_deg=10.0,
        uniform_k_grid=np.linspace(0, 1, n),
        resampled_signal=sig,
        fft_freq=np.linspace(0, 10, n),
        fft_amp=np.linspace(0, 1, n),
        peak_index=3,
        peak_freq=4.0,
        peak_amp=1.0,
        peak_width=1.0,
        single_beam_thickness_um=20.0,
        visibility=0.6,
        finesse=1.1,
    )
    solver = MultiBeamSolver(1.0, 200.0, 30, 1e-6)
    out = solver.solve(pp, disp, feat, AiryReflectanceModel(10.0), 20.0)
    assert np.isfinite(out.estimated_thickness_um)
