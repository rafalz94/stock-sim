import json
import logging
import sys

from app.logging_config import ECS_VERSION, EcsJsonFormatter, configure_logging


def test_ecs_json_formatter_required_fields():
    formatter = EcsJsonFormatter()
    record = logging.LogRecord(
        name="ml-prediction-service",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="Service ready — model=%s window=%d",
        args=("ridge-v1", 20),
        exc_info=None,
    )

    line = formatter.format(record)
    parsed = json.loads(line)

    assert parsed["@timestamp"].endswith("Z")
    assert "T" in parsed["@timestamp"]
    assert parsed["log.level"] == "INFO"
    assert parsed["service.name"] == "ml-prediction-service"
    assert parsed["log.logger"] == "ml-prediction-service"
    assert parsed["ecs.version"] == ECS_VERSION
    assert parsed["message"] == "Service ready — model=ridge-v1 window=20"
    assert "error.stack_trace" not in parsed


def test_ecs_json_formatter_with_exception():
    formatter = EcsJsonFormatter()
    try:
        raise ValueError("invalid price payload")
    except ValueError:
        exc_info = sys.exc_info()

    record = logging.LogRecord(
        name="app.kafka_bridge",
        level=logging.ERROR,
        pathname=__file__,
        lineno=42,
        msg="Failed to decode message",
        args=(),
        exc_info=exc_info,
    )

    line = formatter.format(record)
    parsed = json.loads(line)

    assert parsed["log.level"] == "ERROR"
    assert parsed["service.name"] == "ml-prediction-service"
    assert parsed["log.logger"] == "app.kafka_bridge"
    assert parsed["message"] == "Failed to decode message"
    assert "ValueError: invalid price payload" in parsed["error.stack_trace"]


def test_configure_logging_installs_ecs_formatter():
    configure_logging("DEBUG")
    root = logging.getLogger()

    assert root.level == logging.DEBUG
    assert len(root.handlers) == 1
    assert isinstance(root.handlers[0].formatter, EcsJsonFormatter)
