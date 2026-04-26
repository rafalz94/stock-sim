"""Trains the PriceLSTM on historical daily-close data from yfinance.

Run: python -m app.model.train --symbols AAPL GOOGL AMZN TSLA MSFT --epochs 30

Saves weights to `models/lstm_weights.pt`. The runtime service will pick
them up on startup and switch from the momentum fallback to LSTM inference.
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from .lstm import PriceLSTM

logger = logging.getLogger(__name__)


def build_windows(prices: np.ndarray, window_size: int) -> tuple[np.ndarray, np.ndarray]:
    """Slide a window over normalized prices, yielding (window, next_value) pairs."""
    X, y = [], []
    for i in range(len(prices) - window_size):
        window = prices[i : i + window_size]
        target = prices[i + window_size]
        mean = window.mean()
        std = window.std() or 1e-6
        X.append((window - mean) / std)
        y.append((target - mean) / std)
    return np.asarray(X, dtype=np.float32), np.asarray(y, dtype=np.float32)


def load_history(symbols: list[str], period: str = "2y", interval: str = "1d") -> np.ndarray:
    """Download closes and concatenate into one time series (we don't separate by symbol
    because the model operates on normalized windows — absolute price level is removed)."""
    import yfinance as yf  # imported lazily so runtime image can skip yfinance if pre-built

    all_closes: list[np.ndarray] = []
    for symbol in symbols:
        logger.info("Fetching %s (%s, %s)", symbol, period, interval)
        df = yf.download(symbol, period=period, interval=interval, progress=False, auto_adjust=True)
        if df.empty:
            logger.warning("No data for %s — skipping", symbol)
            continue
        closes = df["Close"].to_numpy().astype(np.float32).flatten()
        all_closes.append(closes)
    if not all_closes:
        raise RuntimeError("No historical data downloaded — check symbols / network.")
    return np.concatenate(all_closes)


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
) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    prices = load_history(symbols, period=period, interval=interval)
    logger.info("Loaded %d close samples across %d symbols", len(prices), len(symbols))

    X, y = build_windows(prices, window_size=window_size)
    logger.info("Built %d training windows of size %d", len(X), window_size)

    split = int(len(X) * 0.85)
    X_train, y_train = X[:split], y[:split]
    X_val, y_val = X[split:], y[split:]

    train_ds = TensorDataset(torch.from_numpy(X_train).unsqueeze(-1), torch.from_numpy(y_train))
    val_ds = TensorDataset(torch.from_numpy(X_val).unsqueeze(-1), torch.from_numpy(y_val))
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size)

    model = PriceLSTM(hidden_size=hidden_size, num_layers=num_layers)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.MSELoss()

    best_val = float("inf")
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
            best_val = val_loss
            output.parent.mkdir(parents=True, exist_ok=True)
            torch.save(
                {
                    "state_dict": model.state_dict(),
                    "hidden_size": hidden_size,
                    "num_layers": num_layers,
                    "window_size": window_size,
                    "val_loss": val_loss,
                    "symbols": symbols,
                },
                output,
            )
            logger.info("Saved improved weights → %s (val_loss=%.5f)", output, val_loss)

    logger.info("Training complete. Best val_loss=%.5f", best_val)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Train PriceLSTM on historical closes.")
    p.add_argument("--symbols", nargs="+", default=["AAPL", "GOOGL", "AMZN", "TSLA", "MSFT"])
    p.add_argument("--window-size", type=int, default=60)
    p.add_argument("--hidden-size", type=int, default=32)
    p.add_argument("--num-layers", type=int, default=2)
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--batch-size", type=int, default=64)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--period", default="2y")
    p.add_argument("--interval", default="1d")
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
    )
