import numpy as np

from src.forward_model import LorentzDrudeModel


def test_ld_model_shapes():
    model = LorentzDrudeModel(
        epsilon_inf=6.7,
        phonon_params=[{"strength": 3.0, "to_cm1": 797.7, "gamma_cm1": 6.0}],
    )
    wv = np.linspace(400, 4000, 128)
    disp = model.compute_refractive_index(wv)
    assert disp.n_real.shape == wv.shape
    assert np.all(np.isfinite(disp.n_real))
