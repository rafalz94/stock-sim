# StockSim Live - Real-Time Stock Market Simulator

**StockSim Live** is a distributed microservices-based stock market simulator built with Java 21, Spring Boot 3, Apache Kafka, Python (FastAPI/PyTorch), and Next.js. It ingests reference quotes from Finnhub, simulates high-frequency price ticks, streams events over Kafka to an LSTM prediction service and WebSocket clients, and visualizes live market data and forecasts in a web dashboard.

## Architecture

The system follows an event-driven microservices architecture:

1. **Market Data Service (`market-data-service`)**
   - Fetches reference prices from the Finnhub REST API using the `X-Finnhub-Token` HTTP header, 5-second connect/read timeouts, positive-price validation, and exponential backoff retry.
   - Simulates 1-second price micro-movements and publishes `StockPrice` events to Apache Kafka (`market.prices`).
   - Consumes `market.prices` and `market.predictions` (produced by the Python ML service without Spring type headers) and broadcasts updates over WebSockets (STOMP/SockJS).
2. **ML Prediction Service (`ml-prediction-service`)**
   - FastAPI + PyTorch LSTM consumer/producer reading `market.prices` and publishing forecasts to `market.predictions`.
3. **API Gateway (`api-gateway`)**
   - Single public entry point (`:8080`) built with Spring Cloud Gateway.
   - Routes `/api/market/**` and `/ws/**` via Eureka service discovery, enforces restricted CORS and HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`), and disables automatic discovery locator routing.
4. **Discovery Server (`discovery-server`)**
   - Netflix Eureka service registry (internal-only; not exposed through the API Gateway).
5. **Frontend (`frontend`)**
   - Next.js 14 App Router + Tailwind CSS dashboard subscribing to live prices and ML predictions over WebSockets.
6. **Infrastructure**
   - Apache Kafka and Zookeeper (Confluent images).

## Tech Stack

- **Backend**: Java 21, Spring Boot 3.2, Spring Cloud (Gateway, Eureka), Spring Kafka, Spring Boot Actuator
- **ML Service**: Python, FastAPI, PyTorch
- **Messaging**: Apache Kafka, WebSocket (STOMP/SockJS)
- **Frontend**: TypeScript, Next.js, React, Tailwind CSS, Recharts
- **DevOps**: Docker, Docker Compose, Maven

## Prerequisites

- **Java 21 SDK** and **Maven 3.9+** (for local execution and running tests)
- **Node.js 20+** (for the frontend)
- **Docker** and **Docker Compose**

Configure the Finnhub API key before starting the system:

```bash
cp .env.example .env
# Set FINNHUB_TOKEN in .env
```

## Running the System

### Option A: Full Containerized Backend (`docker compose --profile full`)

Starts Zookeeper, Kafka, `ml-prediction-service`, `discovery-server`, `market-data-service`, and `api-gateway` in multi-stage non-root containers. Internal Java services (`discovery-server`, `market-data-service`) do not expose host ports; only `api-gateway` is published on port `8080`.

```bash
docker compose --profile full up --build -d
```

### Option B: Hybrid Local Development

1. Start infrastructure and the ML prediction service:
   ```bash
   docker compose up -d
   ```
2. Run the Java microservices locally (in order):
   ```bash
   mvn spring-boot:run -pl discovery-server
   mvn spring-boot:run -pl api-gateway
   mvn spring-boot:run -pl market-data-service
   ```

### Start the Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` to view the live dashboard.

## Running Tests

Run the Java unit test suite from the `projekt/` directory:

```bash
mvn test
```

The test suite covers Finnhub header authentication (verifying no token leakage in URLs), non-positive price filtering, transient error retries, Kafka price publishing, and cross-language JSON deserialization of `Prediction` messages without Spring `__TypeId__` headers.

## Security Hardening

- **Secret management**: The Finnhub API token is supplied via the `FINNHUB_TOKEN` environment variable and transmitted in the `X-Finnhub-Token` HTTP header rather than query parameters (mitigating CWE-598).
- **Gateway hardening**: `spring.cloud.gateway.discovery.locator` is disabled, internal Eureka routes are not exposed, CORS is restricted to explicit methods (`GET`, `POST`, `OPTIONS`) and headers (`Content-Type`, `Authorization`, `X-Requested-With`), and a global filter attaches standard HTTP security response headers.
- **Deserialization & Actuator**: Kafka `JsonDeserializer` trusted packages are restricted to `com.stocksim.market.dto`. Spring Boot Actuator exposes only the `health` endpoint on each service.
- **Container hardening**: All Java Docker images use multi-stage builds with minimal Eclipse Temurin 21 JRE runtime images executing as a non-root `appuser`.
- End-user authentication (OAuth2/Keycloak) and gateway rate limiting are documented as future work in the thesis.
