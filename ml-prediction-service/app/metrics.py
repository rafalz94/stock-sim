from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest


class Metrics:
    def __init__(self) -> None:
        self.prices_consumed = Counter(
            "ml_prices_consumed_total",
            "Total StockPrice messages consumed from Kafka",
        )
        self.predictions_sent = Counter(
            "ml_predictions_sent_total",
            "Total predictions published to market.predictions",
            labelnames=("signal",),
        )
        self.malformed_messages = Counter(
            "ml_malformed_messages_total",
            "Total malformed Kafka messages dropped due to invalid encoding, JSON, or schema",
        )
        self.inference_duration = Histogram(
            "ml_inference_duration_seconds",
            "Duration of model inference calls in seconds",
            buckets=(0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
        )


def render_prometheus() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
