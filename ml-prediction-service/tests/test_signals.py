from app.schemas import Signal
from app.signals import classify


def test_buy_above_threshold():
    sig, change = classify(current=100.0, predicted=100.3, buy_threshold=0.002, sell_threshold=-0.002)
    assert sig is Signal.BUY
    assert change > 0


def test_sell_below_threshold():
    sig, change = classify(current=100.0, predicted=99.5, buy_threshold=0.002, sell_threshold=-0.002)
    assert sig is Signal.SELL
    assert change < 0


def test_hold_within_band():
    sig, change = classify(current=100.0, predicted=100.1, buy_threshold=0.002, sell_threshold=-0.002)
    assert sig is Signal.HOLD
    assert abs(change) < 0.002


def test_buy_exactly_at_threshold():
    sig, _ = classify(current=100.0, predicted=100.2, buy_threshold=0.002, sell_threshold=-0.002)
    assert sig is Signal.BUY


def test_invalid_current_price_holds():
    sig, change = classify(current=0.0, predicted=5.0, buy_threshold=0.002, sell_threshold=-0.002)
    assert sig is Signal.HOLD
    assert change == 0.0
