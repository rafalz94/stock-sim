"""Standalone inference latency benchmark for the LSTM Predictor.

Runs N inference calls (default: 1,000) after a short warmup and reports
mean, p50, p95, p99 latency in milliseconds and throughput (predictions/sec).

Usage (from projekt/ml-prediction-service):
    python scripts/benchmark_inference.py
    python scripts/benchmark_inference.py --iterations 1000 --model-path models/lstm_weights.pt
    python scripts/benchmark_inference.py --json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

# Ensure `app` package is importable when invoked as `python scripts/benchmark_inference.py`.
SERVICE_ROOT = Path(__file__).resolve().parent.parent
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

from app.model.predictor import Predictor  # noqa: E402


def run_benchmark(
    model_path: Path,
    window_size: int = 60,
    iterations: int = 1000,
    warmup: int = 50,
    seed: int = 42,
) -> dict[str, object]:
    rng = np.random.default_rng(seed)
    predictor = Predictor(window_size=window_size, model_path=model_path)

    symbol = "AAPL"
    price = 185.0
    # Populate the rolling window so predict() executes full inference.
    for _ in range(window_size):
        price *= 1.0 + float(rng.normal(0.0, 0.005))
        predictor.observe(symbol, price)

    # Warmup passes to stabilize PyTorch CPU thread pool and allocator caches.
    for _ in range(warmup):
        price *= 1.0 + float(rng.normal(0.0, 0.005))
        predictor.observe(symbol, price)
        res = predictor.predict(symbol)
        if res is None:
            raise RuntimeError("Predictor returned None after window warmup.")

    latencies_ms = np.empty(iterations, dtype=np.float64)
    total_start = time.perf_counter()
    for i in range(iterations):
        price *= 1.0 + float(rng.normal(0.0, 0.005))
        predictor.observe(symbol, price)
        t0 = time.perf_counter()
        res = predictor.predict(symbol)
        latencies_ms[i] = (time.perf_counter() - t0) * 1000.0
        if res is None:
            raise RuntimeError("Unexpected None prediction during benchmark.")
    total_elapsed = time.perf_counter() - total_start

    return {
        "model_id": predictor.model_id,
        "model_path": str(model_path),
        "window_size": window_size,
        "warmup": warmup,
        "iterations": iterations,
        "mean_ms": float(np.mean(latencies_ms)),
        "std_ms": float(np.std(latencies_ms)),
        "min_ms": float(np.min(latencies_ms)),
        "p50_ms": float(np.percentile(latencies_ms, 50)),
        "p95_ms": float(np.percentile(latencies_ms, 95)),
        "p99_ms": float(np.percentile(latencies_ms, 99)),
        "max_ms": float(np.max(latencies_ms)),
        "throughput_preds_per_sec": float(iterations / total_elapsed) if total_elapsed > 0 else 0.0,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark LSTM Predictor inference latency.")
    parser.add_argument(
        "--model-path",
        type=Path,
        default=SERVICE_ROOT / "models" / "lstm_weights.pt",
        help="Path to PyTorch weights file (default: models/lstm_weights.pt).",
    )
    parser.add_argument("--window-size", type=int, default=60)
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--warmup", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--json", action="store_true", help="Output metrics as JSON.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    stats = run_benchmark(
        model_path=args.model_path,
        window_size=args.window_size,
        iterations=args.iterations,
        warmup=args.warmup,
        seed=args.seed,
    )

    if args.json:
        print(json.dumps(stats, indent=2))
        return

    print("=== ML Prediction Service — Inference Latency Benchmark ===")
    print(f"Model:      {stats['model_id']} ({stats['model_path']})")
    if stats["model_id"] != Predictor.MODEL_ID_LSTM:
        print("WARNING:    Running momentum fallback (LSTM weights not loaded)!")
    print(f"Window:     {stats['window_size']} ticks | Warmup: {stats['warmup']} | Iterations: {stats['iterations']}")
    print(f"Mean:       {stats['mean_ms']:.3f} ms  (std: {stats['std_ms']:.3f} ms)")
    print(f"Min / Max:  {stats['min_ms']:.3f} ms / {stats['max_ms']:.3f} ms")
    print(f"p50:        {stats['p50_ms']:.3f} ms")
    print(f"p95:        {stats['p95_ms']:.3f} ms")
    print(f"p99:        {stats['p99_ms']:.3f} ms")
    print(f"Throughput: {stats['throughput_preds_per_sec']:.1f} predictions/sec")


if __name__ == "__main__":
    main()
