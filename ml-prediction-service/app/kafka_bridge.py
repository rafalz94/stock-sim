import asyncio
import json
import logging
import time
from typing import TYPE_CHECKING, Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from pydantic import ValidationError

from .config import Settings
from .model.predictor import Predictor
from .schemas import Prediction, StockPrice
from .signals import classify

if TYPE_CHECKING:
    from .metrics import Metrics

logger = logging.getLogger(__name__)


class KafkaBridge:
    """Consumes market.prices, runs predictor, publishes market.predictions."""

    def __init__(self, settings: Settings, predictor: Predictor, metrics: Optional["Metrics"] = None):
        self.settings = settings
        self.predictor = predictor
        self.metrics = metrics
        self._consumer: Optional[AIOKafkaConsumer] = None
        self._producer: Optional[AIOKafkaProducer] = None
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        # Receive raw bytes (no value_deserializer) so poison-pill invalid UTF-8/JSON
        # messages are handled gracefully inside _handle() instead of crashing _run().
        self._consumer = AIOKafkaConsumer(
            self.settings.kafka_input_topic,
            bootstrap_servers=self.settings.kafka_bootstrap_servers,
            group_id=self.settings.kafka_consumer_group,
            key_deserializer=lambda b: b.decode("utf-8", errors="replace") if b else None,
            auto_offset_reset="latest",
            enable_auto_commit=True,
        )
        self._producer = AIOKafkaProducer(
            bootstrap_servers=self.settings.kafka_bootstrap_servers,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
            acks="all",
        )
        await self._consumer.start()
        await self._producer.start()
        self._task = asyncio.create_task(self._run(), name="kafka-bridge-loop")
        logger.info(
            "KafkaBridge started — consuming '%s' → producing '%s'",
            self.settings.kafka_input_topic,
            self.settings.kafka_output_topic,
        )

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._consumer:
            await self._consumer.stop()
        if self._producer:
            await self._producer.stop()
        logger.info("KafkaBridge stopped")

    async def _run(self) -> None:
        assert self._consumer and self._producer
        try:
            async for msg in self._consumer:
                await self._handle(msg.value)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Kafka consume loop crashed")
            raise

    async def _handle(self, raw: bytes | bytearray | dict | None) -> None:
        if raw is None:
            logger.warning("Dropping empty Kafka payload (None)")
            if self.metrics:
                self.metrics.malformed_messages.inc()
            return

        if isinstance(raw, (bytes, bytearray)):
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                logger.warning("Dropping malformed Kafka payload (invalid UTF-8/JSON): %s", exc)
                if self.metrics:
                    self.metrics.malformed_messages.inc()
                return
        elif isinstance(raw, dict):
            payload = raw
        else:
            logger.warning("Dropping unexpected Kafka payload type: %s", type(raw).__name__)
            if self.metrics:
                self.metrics.malformed_messages.inc()
            return

        try:
            price = StockPrice.model_validate(payload)
        except ValidationError as exc:
            logger.warning("Dropping malformed StockPrice: %s", exc)
            if self.metrics:
                self.metrics.malformed_messages.inc()
            return

        if self.settings.symbols and price.symbol not in self.settings.symbols:
            return

        self.predictor.observe(price.symbol, price.price)
        if self.metrics:
            self.metrics.prices_consumed.inc()

        start_ts = time.perf_counter()
        result = self.predictor.predict(price.symbol)
        elapsed_sec = time.perf_counter() - start_ts
        if result is None:
            return  # window not yet full
        if self.metrics:
            self.metrics.inference_duration.observe(elapsed_sec)

        predicted_price, confidence, model_id = result
        signal, change = classify(
            price.price, predicted_price, self.settings.buy_threshold, self.settings.sell_threshold
        )

        prediction = Prediction(
            symbol=price.symbol,
            currentPrice=price.price,
            predictedPrice=round(predicted_price, 4),
            predictedChange=round(change, 6),
            signal=signal,
            confidence=round(confidence, 3),
            model=model_id,
            timestamp=int(time.time() * 1000),
        )

        await self._producer.send_and_wait(
            self.settings.kafka_output_topic,
            key=price.symbol,
            value=prediction.model_dump(mode="json"),
        )
        if self.metrics:
            self.metrics.predictions_sent.labels(signal=signal.value).inc()
        logger.debug("Published %s %s change=%.4f%%", price.symbol, signal.value, change * 100)
