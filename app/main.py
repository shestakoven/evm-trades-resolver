import logging

from fastapi import FastAPI

from dependencies import get_settings
from contextlib import asynccontextmanager
from routes import router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("log_resolver_service")

@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings()
    yield

app = FastAPI(
    title="Dex Log Resolver",
    version="0.1.0",
    description="Resolve Ethereum receipt logs into Dex trades using existing adapters.",
    lifespan=lifespan,
)

@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(router, prefix="/api")
