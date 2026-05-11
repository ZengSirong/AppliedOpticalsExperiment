import numpy as np

from src.fft_features import FFTThicknessEstimator, FeatureExtractor, KSpaceResampler
from src.types import DispersionResult, PreprocessResult


def test_fft_feature_extract_runs():
    wv = np.linspace(400, 4000, 512)
    sig = 0.5 + 0.2 * np.sin(np.linspace(0, 40, 512))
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
        k_space=np.linspace(0.1, 2.0, len(sig)),
    )
    feat = FeatureExtractor().extract(pp, disp, KSpaceResampler(1024), FFTThicknessEstimator())
    assert np.isfinite(feat.finesse)
