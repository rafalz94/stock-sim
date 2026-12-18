import json
import logging
from datetime import datetime, timezone

ECS_VERSION = "1.2.0"  # Matches co.elastic.logging:logback-ecs-encoder 1.6.0 used in Java services
DEFAULT_SERVICE_NAME = "ml-prediction-service"


class EcsJsonFormatter(logging.Formatter):
    """Formats Python log records as Elastic Common Schema (ECS) JSON lines."""

    def __init__(self, service_name: str = DEFAULT_SERVICE_NAME) -> None:
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        timestamp = (
            datetime.fromtimestamp(record.created, tz=timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )
        payload: dict[str, str] = {
            "@timestamp": timestamp,
            "log.level": record.levelname,
            "service.name": self.service_name,
            "log.logger": record.name,
            "ecs.version": ECS_VERSION,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["error.stack_trace"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(
    level: str = "INFO",
    service_name: str = DEFAULT_SERVICE_NAME,
) -> None:
    """Configure root logger to emit ECS-formatted JSON lines to stderr."""
    handler = logging.StreamHandler()
    handler.setFormatter(EcsJsonFormatter(service_name=service_name))

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
