from enum import Enum

from pydantic import BaseModel, Field


class StockPrice(BaseModel):
    symbol: str
    price: float
    timestamp: int


class Signal(str, Enum):
    BUY = "BUY"
    HOLD = "HOLD"
    SELL = "SELL"


class Prediction(BaseModel):
    symbol: str
    currentPrice: float
    predictedPrice: float
    predictedChange: float = Field(description="Relative change (predicted - current) / current")
    signal: Signal
    confidence: float = Field(ge=0.0, le=1.0)
    model: str = Field(description="Model identifier — 'lstm' or 'momentum-fallback'")
    timestamp: int
