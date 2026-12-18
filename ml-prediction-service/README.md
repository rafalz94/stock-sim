# ML Prediction Service

Python/FastAPI microservice providing real-time price forecasting and trading signals (`BUY` / `HOLD` / `SELL`) for **StockSim Live**.

## Architecture Role

```text
market-data-service  -->  Kafka topic: market.prices
                                |
                                v
                        ml-prediction-service  (group: ml-prediction-group)
                                |    - per-symbol rolling window (60 ticks)
                                |    - PyTorch LSTM inference (weights_only=True)
                                |    - fallback: momentum baseline
                                |    - signal threshold +-0.2%
                                v
                         Kafka topic: market.predictions
```

## Endpoints

Running on `http://127.0.0.1:8082`:
- `GET /health` — service status, active model (`lstm` or `momentum-fallback`), and per-symbol window counts.
- `GET /metrics` — Prometheus metrics (`ml_prices_consumed_total`, `ml_predictions_sent_total`, `ml_inference_duration_seconds`, `ml_malformed_messages_total`).

## Security & Observability

- **Safe checkpoint loading (CWE-502):** `torch.load(..., weights_only=True)` prevents arbitrary pickle execution.
- **Poison-pill resilience:** invalid UTF-8 / malformed JSON Kafka messages are caught, counted via `ml_malformed_messages_total`, and dropped without crashing the consumer loop.
- **Structured logging:** emits Elastic Common Schema (`ecs.version: 1.2.0`) JSON logs via `app/logging_config.py`.
- **Non-root container:** runs as `USER appuser` in `Dockerfile`.

## Reproducible Training & Benchmark

```bash
# Train PriceLSTM with per-symbol 85/15 chronological split and naive persistence baseline
python -m app.model.train \
  --symbols AAPL GOOGL AMZN TSLA MSFT \
  --period 2y --interval 1d \
  --epochs 50 --seed 42 \
  --output models/lstm_weights.pt

# Benchmark inference latency (1000 iterations, p50/p95/p99 in ms)
python scripts/benchmark_inference.py --model-path models/lstm_weights.pt --iterations 1000
```

## Tests

```bash
pytest
```

Test suites under `tests/`:
- `test_signals.py` — `BUY`/`HOLD`/`SELL` threshold classification and edge cases.
- `test_predictor.py` — rolling window bounds and momentum fallback behavior.
- `test_train.py` — per-symbol windowing (zero cross-symbol boundaries) and baseline metrics.
- `test_kafka_bridge.py` — poison-pill resilience and latency histogram recording.
- `test_logging.py` — ECS JSON formatter verification.
