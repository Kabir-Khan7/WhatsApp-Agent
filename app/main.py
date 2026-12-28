from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from app.config import get_settings
from app.logging_setup import setup_logging
from app.db.session import init_db
from app.api.health import router as health_router
from app.api.webhooks import router as webhook_router

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    logger.info("Database initialized; starting MIS Support WhatsApp Agent (env=%s)", settings.app_env)
    yield
    logger.info("Shutting down MIS Support WhatsApp Agent")


app = FastAPI(
    title="MIS Support WhatsApp Agent",
    version="0.2.0",
    lifespan=lifespan,
)

app.include_router(health_router)
app.include_router(webhook_router)
