from pathlib import Path

from app.model.predictor import Predictor


def test_predictor_requires_full_window(tmp_path: Path):
    predictor = Predictor(window_size=10, model_path=tmp_path / "missing.pt")
    for i in range(9):
        predictor.observe("AAPL", 100.0 + i * 0.1)
    assert predictor.predict("AAPL") is None


def test_fallback_used_when_weights_missing(tmp_path: Path):
    predictor = Predictor(window_size=5, model_path=tmp_path / "missing.pt")
    for price in [100.0, 100.5, 101.0, 101.5, 102.0]:
        predictor.observe("AAPL", price)
    result = predictor.predict("AAPL")
    assert result is not None
    predicted, confidence, model_id = result
    assert model_id == Predictor.MODEL_ID_FALLBACK
    # Upward momentum → predicted next value above the last observed.
    assert predicted > 102.0
    assert 0.0 <= confidence <= 1.0


def test_window_is_bounded(tmp_path: Path):
    predictor = Predictor(window_size=3, model_path=tmp_path / "missing.pt")
    for p in [1.0, 2.0, 3.0, 4.0, 5.0]:
        predictor.observe("AAPL", p)
    assert predictor.ready_symbols()["AAPL"] == 3
