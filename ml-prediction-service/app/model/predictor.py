import logging
from collections import deque
from pathlib import Path
from threading import Lock
from typing import Deque, Dict, Optional, Tuple

import numpy as np
import torch

from .lstm import PriceLSTM

logger = logging.getLogger(__name__)


class Predictor:
    """Maintains a rolling price window per symbol and predicts the next-tick price.

    If model weights are available it runs LSTM inference; otherwise falls back
    to a simple momentum heuristic (next = last + mean(recent diffs)).
    This guarantees the service is operational even without a trained model —
    important because the Kafka consumer must always produce a signal.
    """

    MODEL_ID_LSTM = "lstm"
    MODEL_ID_FALLBACK = "momentum-fallback"

    def __init__(self, window_size: int, model_path: Path):
        self.window_size = window_size
        self.model_path = model_path
        self._windows: Dict[str, Deque[float]] = {}
        self._lock = Lock()
        self._model: Optional[PriceLSTM] = None
        self._load_model()

    def _load_model(self) -> None:
        if not self.model_path.exists():
            logger.warning(
                "Model weights not found at %s — falling back to momentum baseline. "
                "Run `python -m app.model.train` to train the LSTM.",
                self.model_path,
            )
            return
        try:
            # CWE-502 mitigation: restrict deserialization to tensors and basic Python types
            # so untrusted or tampered checkpoint files cannot execute arbitrary pickle code.
            checkpoint = torch.load(self.model_path, map_location="cpu", weights_only=True)
            if not isinstance(checkpoint, dict) or "state_dict" not in checkpoint:
                raise ValueError("Invalid checkpoint structure: expected dict with 'state_dict'")
            model = PriceLSTM(
                hidden_size=checkpoint.get("hidden_size", 32),
                num_layers=checkpoint.get("num_layers", 2),
            )
            model.load_state_dict(checkpoint["state_dict"])
            model.eval()
            self._model = model
            logger.info("Loaded LSTM weights from %s (weights_only=True)", self.model_path)
        except Exception as exc:
            logger.exception(
                "Failed to load model weights safely (%s); using momentum fallback. "
                "If this is a legacy checkpoint, re-train with `python -m app.model.train`.",
                exc,
            )

    @property
    def model_id(self) -> str:
        return self.MODEL_ID_LSTM if self._model is not None else self.MODEL_ID_FALLBACK

    def observe(self, symbol: str, price: float) -> None:
        with self._lock:
            window = self._windows.setdefault(symbol, deque(maxlen=self.window_size))
            window.append(price)

    def _snapshot(self, symbol: str) -> Optional[np.ndarray]:
        with self._lock:
            window = self._windows.get(symbol)
            if window is None or len(window) < self.window_size:
                return None
            return np.asarray(window, dtype=np.float32)

    def predict(self, symbol: str) -> Optional[Tuple[float, float, str]]:
        """Returns (predicted_price, confidence, model_id) or None if window not ready."""
        window = self._snapshot(symbol)
        if window is None:
            return None

        if self._model is not None:
            return self._predict_lstm(window)
        return self._predict_fallback(window)

    def _predict_lstm(self, window: np.ndarray) -> Tuple[float, float, str]:
        mean = float(window.mean())
        std = float(window.std()) or 1e-6
        normalized = (window - mean) / std

        tensor = torch.from_numpy(normalized).view(1, -1, 1)
        with torch.no_grad():
            out = self._model(tensor).item()

        predicted = out * std + mean
        # Confidence heuristic: inverse of normalized volatility, clipped.
        rel_vol = std / (mean if mean else 1.0)
        confidence = float(np.clip(1.0 - min(rel_vol * 50.0, 0.9), 0.1, 0.95))
        return predicted, confidence, self.MODEL_ID_LSTM

    def _predict_fallback(self, window: np.ndarray) -> Tuple[float, float, str]:
        diffs = np.diff(window)
        momentum = float(diffs[-10:].mean()) if len(diffs) >= 10 else float(diffs.mean())
        predicted = float(window[-1]) + momentum
        # Low confidence — this is a baseline, not a real model.
        return predicted, 0.3, self.MODEL_ID_FALLBACK

    def ready_symbols(self) -> Dict[str, int]:
        with self._lock:
            return {sym: len(w) for sym, w in self._windows.items()}
