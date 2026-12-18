"""Trains the PriceLSTM on historical daily-close data from yfinance.

Run: python -m app.model.train --symbols AAPL GOOGL AMZN TSLA MSFT --epochs 50 --seed 42
Optional fixed date range (reproducible data): --start 2024-07-29 --end 2026-07-30

Saves weights to `models/lstm_weights.pt`. The runtime service will pick
them up on startup and switch from the momentum fallback to LSTM inference.
"""
from __future__ import annotations

import argparse
import logging
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from .lstm import PriceLSTM

logger = logging.getLogger(__name__)


def set_seed(seed: int) -> None:
    """Make training reproducible (weights init, dropout, DataLoader shuffling)."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)


def build_windows_with_stats(
    prices: np.ndarray, window_size: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Slide a window over a single symbol's prices, returning normalized (X, y) and (means, stds)."""
    X, y, means, stds = [], [], [], []
    for i in range(len(prices) - window_size):
        window = prices[i : i + window_size]
        target = prices[i + window_size]
        mean = float(window.mean())
        std = float(window.std()) or 1e-6
        X.append((window - mean) / std)
        y.append((target - mean) / std)
        means.append(mean)
        stds.append(std)
    if not X:
        empty_x = np.empty((0, window_size), dtype=np.float32)
        empty_1d = np.empty((0,), dtype=np.float32)
        return empty_x, empty_1d, empty_1d, empty_1d
    return (
        np.asarray(X, dtype=np.float32),
        np.asarray(y, dtype=np.float32),
        np.asarray(means, dtype=np.float32),
        np.asarray(stds, dtype=np.float32),
    )


def build_windows(prices: np.ndarray, window_size: int) -> tuple[np.ndarray, np.ndarray]:
    """Slide a window over normalized prices, yielding (window, next_value) pairs."""
    X, y, _, _ = build_windows_with_stats(prices, window_size)
    return X, y


def build_per_symbol_splits(
    series_by_symbol: dict[str, np.ndarray],
    window_size: int,
    train_ratio: float = 0.85,
) -> dict[str, object]:
    """Build rolling windows and chronological train/val splits independently per symbol.

    Splitting per symbol guarantees:
    1. Zero cross-symbol boundary windows (no artificial price jumps between tickers).
    2. Every symbol is represented in both the training and validation sets.
    """
    X_train_parts: list[np.ndarray] = []
    y_train_parts: list[np.ndarray] = []
    X_val_parts: list[np.ndarray] = []
    y_val_parts: list[np.ndarray] = []
    val_means_parts: list[np.ndarray] = []
    val_stds_parts: list[np.ndarray] = []
    per_symbol_counts: dict[str, tuple[int, int]] = {}

    for symbol, prices in series_by_symbol.items():
        if len(prices) <= window_size:
            logger.warning(
                "Skipping %s: only %d samples for window_size=%d",
                symbol,
                len(prices),
                window_size,
            )
            continue

        X_sym, y_sym, means_sym, stds_sym = build_windows_with_stats(prices, window_size)
        n_windows = len(X_sym)
        split = int(n_windows * train_ratio)
        if n_windows >= 2:
            split = max(1, min(split, n_windows - 1))

        X_train_parts.append(X_sym[:split])
        y_train_parts.append(y_sym[:split])
        X_val_parts.append(X_sym[split:])
        y_val_parts.append(y_sym[split:])
        val_means_parts.append(means_sym[split:])
        val_stds_parts.append(stds_sym[split:])
        per_symbol_counts[symbol] = (split, n_windows - split)

    if not X_train_parts:
        raise RuntimeError(
            f"No valid training windows could be built for window_size={window_size}."
        )

    return {
        "X_train": np.concatenate(X_train_parts, axis=0),
        "y_train": np.concatenate(y_train_parts, axis=0),
        "X_val": np.concatenate(X_val_parts, axis=0),
        "y_val": np.concatenate(y_val_parts, axis=0),
        "val_means": np.concatenate(val_means_parts, axis=0),
        "val_stds": np.concatenate(val_stds_parts, axis=0),
        "per_symbol_counts": per_symbol_counts,
    }


def compute_validation_metrics(
    X_val: np.ndarray,
    y_val: np.ndarray,
    val_preds: np.ndarray,
    val_means: np.ndarray,
    val_stds: np.ndarray,
    buy_threshold: float = 0.002,
    sell_threshold: float = -0.002,
) -> dict[str, float | int]:
    """Compute naive persistence baseline and LSTM validation metrics."""
    last_vals = X_val[:, -1]

    # Naive persistence baseline: predict next normalized price equals last observed value.
    baseline_err = last_vals - y_val
    baseline_mse = float(np.mean(baseline_err ** 2))
    baseline_mae = float(np.mean(np.abs(baseline_err)))
    baseline_rmse = float(np.sqrt(baseline_mse))

    # LSTM validation errors in normalized space.
    val_err = val_preds - y_val
    val_mse = float(np.mean(val_err ** 2))
    val_mae = float(np.mean(np.abs(val_err)))
    val_rmse = float(np.sqrt(val_mse))

    # Directional accuracy: sign of predicted delta vs actual delta from last window value.
    pred_dir = np.sign(val_preds - last_vals)
    true_dir = np.sign(y_val - last_vals)
    directional_accuracy = float(np.mean(pred_dir == true_dir) * 100.0)

    # Predicted signal distribution in denormalized price space at ±0.2% threshold.
    current_prices = last_vals * val_stds + val_means
    predicted_prices = val_preds * val_stds + val_means
    rel_changes = np.where(
        current_prices > 0.0,
        (predicted_prices - current_prices) / current_prices,
        0.0,
    )
    buy_count = int(np.sum(rel_changes >= buy_threshold))
    sell_count = int(np.sum(rel_changes <= sell_threshold))
    hold_count = int(len(rel_changes) - buy_count - sell_count)

    return {
        "baseline_mse": baseline_mse,
        "baseline_mae": baseline_mae,
        "baseline_rmse": baseline_rmse,
        "val_mse": val_mse,
        "val_mae": val_mae,
        "val_rmse": val_rmse,
        "directional_accuracy": directional_accuracy,
        "signal_buy": buy_count,
        "signal_hold": hold_count,
        "signal_sell": sell_count,
    }


def load_history(
    symbols: list[str],
    period: str = "2y",
    interval: str = "1d",
    start: str | None = None,
    end: str | None = None,
) -> dict[str, np.ndarray]:
    """Download daily closes per symbol, keeping each ticker's time series separate."""
    import yfinance as yf  # imported lazily so runtime image can skip yfinance if pre-built

    series_by_symbol: dict[str, np.ndarray] = {}
    for symbol in symbols:
        if start:
            logger.info("Fetching %s (%s..%s, %s)", symbol, start, end, interval)
            df = yf.download(symbol, start=start, end=end, interval=interval, progress=False, auto_adjust=True)
        else:
            logger.info("Fetching %s (%s, %s)", symbol, period, interval)
            df = yf.download(symbol, period=period, interval=interval, progress=False, auto_adjust=True)
        if df.empty:
            logger.warning("No data for %s — skipping", symbol)
            continue
        closes = df["Close"].to_numpy().astype(np.float32).flatten()
        series_by_symbol[symbol] = closes
    if not series_by_symbol:
        raise RuntimeError("No historical data downloaded — check symbols / network.")
    return series_by_symbol


def train(
    symbols: list[str],
    window_size: int,
    hidden_size: int,
    num_layers: int,
    epochs: int,
    batch_size: int,
    lr: float,
    output: Path,
    period: str,
    interval: str,
    seed: int = 42,
    start: str | None = None,
    end: str | None = None,
) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    set_seed(seed)
    logger.info("Seed=%d, torch=%s", seed, torch.__version__)
    series_by_symbol = load_history(symbols, period=period, interval=interval, start=start, end=end)
    total_samples = sum(len(s) for s in series_by_symbol.values())
    logger.info("Loaded %d close samples across %d symbols", total_samples, len(series_by_symbol))

    splits = build_per_symbol_splits(series_by_symbol, window_size=window_size, train_ratio=0.85)
    X_train = splits["X_train"]
    y_train = splits["y_train"]
    X_val = splits["X_val"]
    y_val = splits["y_val"]
    val_means = splits["val_means"]
    val_stds = splits["val_stds"]
    per_symbol_counts: dict[str, tuple[int, int]] = splits["per_symbol_counts"]

    for sym, (n_tr, n_va) in per_symbol_counts.items():
        logger.info("Symbol %s: train=%d windows, val=%d windows", sym, n_tr, n_va)
    logger.info(
        "Total windows (window_size=%d): train=%d, val=%d (zero cross-symbol boundaries)",
        window_size,
        len(X_train),
        len(X_val),
    )

    train_ds = TensorDataset(torch.from_numpy(X_train).unsqueeze(-1), torch.from_numpy(y_train))
    val_ds = TensorDataset(torch.from_numpy(X_val).unsqueeze(-1), torch.from_numpy(y_val))
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size)

    model = PriceLSTM(hidden_size=hidden_size, num_layers=num_layers)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.MSELoss()

    best_val = float("inf")
    best_epoch = 0
    best_state_dict: dict[str, torch.Tensor] | None = None
    active_symbols = [str(s) for s in per_symbol_counts.keys()]

    for epoch in range(1, epochs + 1):
        model.train()
        train_loss = 0.0
        for xb, yb in train_loader:
            optimizer.zero_grad()
            pred = model(xb)
            loss = loss_fn(pred, yb)
            loss.backward()
            optimizer.step()
            train_loss += loss.item() * len(xb)
        train_loss /= len(train_ds)

        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for xb, yb in val_loader:
                val_loss += loss_fn(model(xb), yb).item() * len(xb)
        val_loss /= len(val_ds)
        logger.info("Epoch %d/%d  train_loss=%.5f  val_loss=%.5f", epoch, epochs, train_loss, val_loss)

        if val_loss < best_val:
            best_val = float(val_loss)
            best_epoch = int(epoch)
            best_state_dict = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            output.parent.mkdir(parents=True, exist_ok=True)
            # Save only basic Python types + tensors for torch.load(..., weights_only=True) compatibility.
            torch.save(
                {
                    "state_dict": best_state_dict,
                    "hidden_size": int(hidden_size),
                    "num_layers": int(num_layers),
                    "window_size": int(window_size),
                    "val_loss": float(best_val),
                    "symbols": active_symbols,
                    "epoch": int(best_epoch),
                    "seed": int(seed),
                    "torch_version": str(torch.__version__),
                },
                output,
            )
            logger.info("Saved improved weights → %s (val_loss=%.5f)", output, best_val)

    # Evaluate the best checkpoint against the naive persistence baseline on validation data.
    if best_state_dict is not None:
        model.load_state_dict(best_state_dict)
    model.eval()
    val_preds_parts: list[np.ndarray] = []
    with torch.no_grad():
        for xb, _ in val_loader:
            val_preds_parts.append(model(xb).cpu().numpy())
    val_preds = np.concatenate(val_preds_parts, axis=0)

    metrics = compute_validation_metrics(
        X_val=X_val,
        y_val=y_val,
        val_preds=val_preds,
        val_means=val_means,
        val_stds=val_stds,
    )
    total_val = len(y_val)
    logger.info(
        "Naive persistence baseline — MSE=%.5f  MAE=%.5f  RMSE=%.5f",
        metrics["baseline_mse"],
        metrics["baseline_mae"],
        metrics["baseline_rmse"],
    )
    logger.info(
        "LSTM validation (best epoch %d) — MSE=%.5f  MAE=%.5f  RMSE=%.5f  DirAcc=%.2f%%",
        best_epoch,
        metrics["val_mse"],
        metrics["val_mae"],
        metrics["val_rmse"],
        metrics["directional_accuracy"],
    )
    logger.info(
        "Validation signal distribution (±0.2%% threshold, n=%d): BUY=%d (%.1f%%)  HOLD=%d (%.1f%%)  SELL=%d (%.1f%%)",
        total_val,
        metrics["signal_buy"],
        100.0 * metrics["signal_buy"] / total_val,
        metrics["signal_hold"],
        100.0 * metrics["signal_hold"] / total_val,
        metrics["signal_sell"],
        100.0 * metrics["signal_sell"] / total_val,
    )
    logger.info("Training complete. Best val_loss=%.5f", best_val)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Train PriceLSTM on historical closes.")
    p.add_argument("--symbols", nargs="+", default=["AAPL", "GOOGL", "AMZN", "TSLA", "MSFT"])
    p.add_argument("--window-size", type=int, default=60)
    p.add_argument("--hidden-size", type=int, default=32)
    p.add_argument("--num-layers", type=int, default=2)
    p.add_argument("--epochs", type=int, default=50)
    p.add_argument("--batch-size", type=int, default=64)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--period", default="2y")
    p.add_argument("--interval", default="1d")
    p.add_argument("--start", default=None, help="YYYY-MM-DD; overrides --period")
    p.add_argument("--end", default=None, help="YYYY-MM-DD (exclusive)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--output", type=Path, default=Path("models/lstm_weights.pt"))
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    train(
        symbols=args.symbols,
        window_size=args.window_size,
        hidden_size=args.hidden_size,
        num_layers=args.num_layers,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        output=args.output,
        period=args.period,
        interval=args.interval,
        seed=args.seed,
        start=args.start,
        end=args.end,
    )
