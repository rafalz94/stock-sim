import numpy as np
import pytest

from app.model.train import (
    build_per_symbol_splits,
    build_windows,
    compute_validation_metrics,
)


def test_build_windows_shapes_and_normalization():
    prices = np.linspace(100.0, 120.0, 25, dtype=np.float32)
    X, y = build_windows(prices, window_size=5)
    assert X.shape == (20, 5)
    assert y.shape == (20,)
    # Each window should be zero-mean, unit-variance normalized.
    assert np.allclose(X.mean(axis=1), 0.0, atol=1e-5)
    assert np.allclose(X.std(axis=1), 1.0, atol=1e-5)


def test_per_symbol_splits_have_zero_cross_symbol_windows():
    # Two symbols with drastically different price scales (100 vs 5000).
    # If windows crossed the symbol boundary, total windows would be (40 - 10) = 30
    # instead of (20 - 10) + (20 - 10) = 20, and boundary targets would explode.
    window_size = 10
    series = {
        "AAPL": np.linspace(100.0, 119.0, 20, dtype=np.float32),
        "MSFT": np.linspace(5000.0, 5019.0, 20, dtype=np.float32),
        "TSLA": np.linspace(250.0, 269.0, 20, dtype=np.float32),
    }

    splits = build_per_symbol_splits(series, window_size=window_size, train_ratio=0.85)
    X_train = splits["X_train"]
    y_train = splits["y_train"]
    X_val = splits["X_val"]
    y_val = splits["y_val"]
    counts = splits["per_symbol_counts"]

    expected_total = sum(len(p) - window_size for p in series.values())
    assert len(X_train) + len(X_val) == expected_total
    assert len(y_train) == len(X_train)
    assert len(y_val) == len(X_val)

    # Every symbol must be represented in both train and validation splits.
    assert set(counts.keys()) == set(series.keys())
    for sym, (n_train, n_val) in counts.items():
        assert n_train > 0, f"{sym} missing from train split"
        assert n_val > 0, f"{sym} missing from val split"

    # For linear series with step +1, normalized next target is strictly bounded (~1.9).
    # A cross-symbol jump (119 -> 5000) would yield |y| > 500.
    assert np.max(np.abs(y_train)) < 5.0
    assert np.max(np.abs(y_val)) < 5.0


def test_per_symbol_splits_skips_too_short_symbol():
    series = {
        "SHORT": np.array([10.0, 11.0, 12.0], dtype=np.float32),
        "AAPL": np.linspace(100.0, 130.0, 25, dtype=np.float32),
    }
    splits = build_per_symbol_splits(series, window_size=10, train_ratio=0.85)
    assert "SHORT" not in splits["per_symbol_counts"]
    assert "AAPL" in splits["per_symbol_counts"]


def test_per_symbol_splits_raises_when_no_valid_windows():
    series = {"AAPL": np.array([100.0, 101.0], dtype=np.float32)}
    with pytest.raises(RuntimeError):
        build_per_symbol_splits(series, window_size=5)


def test_compute_validation_metrics_baseline_and_signals():
    # Three validation windows with known mean=100, std=1, last_val=0 (price=100).
    X_val = np.zeros((3, 5), dtype=np.float32)
    # True targets: +0.5, -0.5, +0.05 (prices: 100.5, 99.5, 100.05)
    y_val = np.array([0.5, -0.5, 0.05], dtype=np.float32)
    # Predictions: +0.5 (BUY, +0.5%), -0.5 (SELL, -0.5%), +0.05 (HOLD, +0.05%)
    val_preds = np.array([0.5, -0.5, 0.05], dtype=np.float32)
    val_means = np.array([100.0, 100.0, 100.0], dtype=np.float32)
    val_stds = np.array([1.0, 1.0, 1.0], dtype=np.float32)

    metrics = compute_validation_metrics(X_val, y_val, val_preds, val_means, val_stds)
    assert metrics["val_mse"] == pytest.approx(0.0, abs=1e-7)
    assert metrics["val_mae"] == pytest.approx(0.0, abs=1e-7)
    assert metrics["val_rmse"] == pytest.approx(0.0, abs=1e-7)
    assert metrics["baseline_mse"] > 0.0
    assert metrics["baseline_rmse"] == pytest.approx(np.sqrt(metrics["baseline_mse"]))
    assert metrics["directional_accuracy"] == pytest.approx(100.0)
    assert metrics["signal_buy"] == 1
    assert metrics["signal_hold"] == 1
    assert metrics["signal_sell"] == 1
