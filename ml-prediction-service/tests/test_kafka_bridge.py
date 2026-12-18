from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.config import Settings
from app.kafka_bridge import KafkaBridge
from app.model.predictor import Predictor


class _DummyCounter:
    def __init__(self) -> None:
        self.count = 0

    def inc(self, amount: int = 1) -> None:
        self.count += amount

    def labels(self, **_kwargs):
        return self


class _DummyHistogram:
    def __init__(self) -> None:
        self.observations: list[float] = []

    def observe(self, value: float) -> None:
        self.observations.append(value)


class _DummyMetrics:
    def __init__(self) -> None:
        self.prices_consumed = _DummyCounter()
        self.predictions_sent = _DummyCounter()
        self.malformed_messages = _DummyCounter()
        self.inference_duration = _DummyHistogram()


@pytest.mark.asyncio
async def test_handle_drops_poison_pill_bytes_without_crashing(tmp_path: Path):
    settings = Settings(window_size=3, symbols=["AAPL"])
    predictor = Predictor(window_size=3, model_path=tmp_path / "missing.pt")
    metrics = _DummyMetrics()
    bridge = KafkaBridge(settings=settings, predictor=predictor, metrics=metrics)
    bridge._producer = AsyncMock()

    # Invalid UTF-8 bytes
    await bridge._handle(b"\xff\xfe\xfd")
    # Invalid JSON bytes
    await bridge._handle(b"{not valid json")
    # Valid JSON, invalid StockPrice schema (missing price/timestamp)
    await bridge._handle(b'{"symbol": "AAPL"}')
    # None payload
    await bridge._handle(None)

    assert metrics.malformed_messages.count == 4
    assert metrics.prices_consumed.count == 0
    bridge._producer.send_and_wait.assert_not_awaited()


@pytest.mark.asyncio
async def test_handle_valid_bytes_records_inference_duration(tmp_path: Path):
    settings = Settings(window_size=3, symbols=["AAPL"])
    predictor = Predictor(window_size=3, model_path=tmp_path / "missing.pt")
    metrics = _DummyMetrics()
    bridge = KafkaBridge(settings=settings, predictor=predictor, metrics=metrics)
    bridge._producer = AsyncMock()

    for idx, price in enumerate([100.0, 100.5, 101.0]):
        payload = f'{{"symbol":"AAPL","price":{price},"timestamp":{1700000000000 + idx}}}'.encode("utf-8")
        await bridge._handle(payload)

    assert metrics.malformed_messages.count == 0
    assert metrics.prices_consumed.count == 3
    assert len(metrics.inference_duration.observations) == 1
    assert metrics.inference_duration.observations[0] >= 0.0
    assert metrics.predictions_sent.count == 1
    bridge._producer.send_and_wait.assert_awaited_once()
