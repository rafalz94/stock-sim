from pathlib import Path
from typing import Annotated, List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="ML_", extra="ignore")

    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_input_topic: str = "market.prices"
    kafka_output_topic: str = "market.predictions"
    kafka_consumer_group: str = "ml-prediction-group"

    # NoDecode disables pydantic-settings' default JSON parsing so ML_SYMBOLS=AAPL,GOOGL
    # (CSV) is passed as a raw string and split by _split_symbols below.
    symbols: Annotated[List[str], NoDecode] = Field(
        default_factory=lambda: ["AAPL", "GOOGL", "AMZN", "TSLA", "MSFT"]
    )

    window_size: int = 60
    model_path: Path = Path("models/lstm_weights.pt")

    buy_threshold: float = 0.002
    sell_threshold: float = -0.002

    http_host: str = "0.0.0.0"
    http_port: int = 8082
    log_level: str = "INFO"

    @field_validator("symbols", mode="before")
    @classmethod
    def _split_symbols(cls, v):
        if isinstance(v, str):
            return [s.strip().upper() for s in v.split(",") if s.strip()]
        return v


settings = Settings()
