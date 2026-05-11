from src.eval_metrics import MethodComparisonEvaluator


def test_route_fraction():
    out = MethodComparisonEvaluator().compute_route_fraction(["single", "multi", "multi"])
    assert out["single_fraction"] == 1 / 3
