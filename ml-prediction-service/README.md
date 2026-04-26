# ML Prediction Service

Python/FastAPI mikroserwis prognozowania ruchu cen dla StockSim Live.

## Rola w architekturze

```
market-data-service  ──▶  Kafka topic: market.prices
                                │
                                ▼
                        ml-prediction-service  (consumer group: ml-prediction-group)
                                │    - rolling window (60 tików / symbol)
                                │    - LSTM inference (fallback: momentum)
                                │    - signal threshold ±0.2%
                                ▼
                         Kafka topic: market.predictions
```

Usługa konsumuje ticki `StockPrice` z `market.prices`, uruchamia inferencję LSTM na oknie ostatnich 60 wartości ceny i publikuje sygnały `BUY / HOLD / SELL` na topic `market.predictions`.

## Schemat wiadomości

**Wejście** (`market.prices`, key=symbol):
```json
{"symbol": "AAPL", "price": 184.52, "timestamp": 1745417823000}
```

**Wyjście** (`market.predictions`, key=symbol):
```json
{
  "symbol": "AAPL",
  "currentPrice": 184.52,
  "predictedPrice": 184.91,
  "predictedChange": 0.00211,
  "signal": "BUY",
  "confidence": 0.72,
  "model": "lstm",
  "timestamp": 1745417823412
}
```

## Uruchomienie lokalne

```bash
# 1. (opcjonalne) Utworzenie wirtualnego środowiska
python -m venv .venv && source .venv/bin/activate

# 2. Instalacja zależności
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.3.0
pip install -r requirements.txt

# 3. (opcjonalne) Trening modelu — bez tego kroku serwis używa fallbacka
python -m app.model.train --epochs 30

# 4. Start
python -m app.main
```

Serwis wystartuje na `http://localhost:8082`:
- `GET /health` — status, aktywny model (`lstm` / `momentum-fallback`), stan okien
- `GET /metrics` — metryki Prometheus (`ml_prices_consumed_total`, `ml_predictions_sent_total{signal}`)

## Konfiguracja (ENV)

Wszystkie zmienne z prefiksem `ML_`:

| Zmienna | Domyślna | Opis |
|---|---|---|
| `ML_KAFKA_BOOTSTRAP_SERVERS` | `localhost:9092` | Lista brokerów Kafki |
| `ML_KAFKA_INPUT_TOPIC` | `market.prices` | Topic wejściowy |
| `ML_KAFKA_OUTPUT_TOPIC` | `market.predictions` | Topic wyjściowy |
| `ML_KAFKA_CONSUMER_GROUP` | `ml-prediction-group` | Grupa konsumenta |
| `ML_SYMBOLS` | `AAPL,GOOGL,AMZN,TSLA,MSFT` | Filtr symboli |
| `ML_WINDOW_SIZE` | `60` | Rozmiar okna dla LSTM |
| `ML_MODEL_PATH` | `models/lstm_weights.pt` | Ścieżka do wag |
| `ML_BUY_THRESHOLD` | `0.002` | Próg BUY (+0.2%) |
| `ML_SELL_THRESHOLD` | `-0.002` | Próg SELL (–0.2%) |
| `ML_HTTP_PORT` | `8082` | Port HTTP |

## Fallback bez wytrenowanego modelu

Jeśli plik wag (`models/lstm_weights.pt`) nie istnieje, serwis loguje ostrzeżenie i startuje w trybie `momentum-fallback` — przewiduje kolejną cenę jako `last + mean(diffs z ostatnich 10 tików)`. Dzięki temu pipeline produkuje sygnały od razu, a trening można uruchomić offline.

## Trening modelu

```bash
python -m app.model.train \
  --symbols AAPL GOOGL AMZN TSLA MSFT \
  --period 2y --interval 1d \
  --epochs 30 --hidden-size 32 --num-layers 2
```

Skrypt pobiera historyczne dzienne ceny zamknięcia przez `yfinance`, buduje znormalizowane okna i trenuje `PriceLSTM`. Najlepsze wagi (wg `val_loss`) zapisywane są do `models/lstm_weights.pt`. Po restarcie usługi model jest ładowany automatycznie.

## Docker

```bash
docker build -t stocksim/ml-prediction-service .
docker run --rm -p 8082:8082 \
  -e ML_KAFKA_BOOTSTRAP_SERVERS=host.docker.internal:9092 \
  stocksim/ml-prediction-service
```

W `docker-compose` (z katalogu `projekt/`) serwis jest uruchamiany wraz z Kafką — zob. root `docker-compose.yml`.

## Testy

```bash
pytest
```

Pokrycie:
- `tests/test_signals.py` — klasyfikator BUY/HOLD/SELL (progi, stany brzegowe)
- `tests/test_predictor.py` — okno przesuwne, fallback, ograniczenie długości
