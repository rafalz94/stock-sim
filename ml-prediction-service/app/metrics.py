from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest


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


def render_prometheus() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
