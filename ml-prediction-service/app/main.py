import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response

from .config import settings
from .kafka_bridge import KafkaBridge
from .metrics import Metrics, render_prometheus
from .model.predictor import Predictor

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("ml-prediction-service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    predictor = Predictor(window_size=settings.window_size, model_path=settings.model_path)
    metrics = Metrics()
    bridge = KafkaBridge(settings=settings, predictor=predictor, metrics=metrics)

    app.state.predictor = predictor
    app.state.metrics = metrics
    app.state.bridge = bridge

    await bridge.start()
    logger.info("Service ready — model=%s window=%d", predictor.model_id, settings.window_size)
    try:
        yield
    finally:
        await bridge.stop()


app = FastAPI(title="StockSim ML Prediction Service", version="1.0.0", lifespan=lifespan)


@app.get("/health")
async def health():
    predictor: Predictor = app.state.predictor
    return {
        "status": "ok",
        "model": predictor.model_id,
        "window_size": settings.window_size,
        "symbols_tracked": predictor.ready_symbols(),
        "input_topic": settings.kafka_input_topic,
        "output_topic": settings.kafka_output_topic,
    }


@app.get("/metrics")
async def metrics():
    payload, content_type = render_prometheus()
    return Response(content=payload, media_type=content_type)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.http_host,
        port=settings.http_port,
        log_level=settings.log_level.lower(),
    )
