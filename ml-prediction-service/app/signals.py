from .schemas import Signal


def classify(current: float, predicted: float, buy_threshold: float, sell_threshold: float) -> tuple[Signal, float]:
    """Classify BUY/HOLD/SELL based on predicted relative change.

    Returns (signal, relative_change).
    - BUY if relative change >= buy_threshold
    - SELL if relative change <= sell_threshold
    - HOLD otherwise
    """
    if current <= 0:
        return Signal.HOLD, 0.0

    change = (predicted - current) / current
    if change >= buy_threshold:
        return Signal.BUY, change
    if change <= sell_threshold:
        return Signal.SELL, change
    return Signal.HOLD, change
