import numpy as np

from src.preprocess import SpectrumPreprocessor
from src.types import SpectrumRecord


def test_preprocess_output_shapes():
    wv = np.linspace(400, 4000, 256)
    sig = 0.5 + 0.1 * np.sin(np.linspace(0, 20, 256))
    rec = SpectrumRecord("s1", "sic", 10.0, wv, sig)
    pp = SpectrumPreprocessor(2, 31, 3, 797.0, 10.0)
    out = pp.process(rec)
    assert out.reflectance_masked.shape == wv.shape
