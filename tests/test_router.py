import numpy as np

from src.router import FeatureNormalizer, ThresholdCalibrator, derive_multi_beam_label_from_synthetic


def test_threshold_search_runs():
    f = np.array([1, 2, 3, 4, 5], dtype=float)
    v = np.array([0.2, 0.4, 0.6, 0.8, 1.0], dtype=float)
    n = FeatureNormalizer(5, 95)
    n.fit(f, v)
    q = np.array([0.1, 0.3, 0.5, 0.7, 0.9], dtype=float)
    labels = np.array([0, 0, 1, 1, 1], dtype=int)
    out = ThresholdCalibrator(21).search_threshold(q, labels, 1.0, 2.0)
    assert 0.0 <= out.threshold <= 1.0


def test_label_derivation():
    s = np.array([1.0, 1.0, 1.0])
    m = np.array([0.5, 0.95, 1.1])
    y = derive_multi_beam_label_from_synthetic(s, m, 0.1)
    assert y.tolist() == [1, 0, 0]
