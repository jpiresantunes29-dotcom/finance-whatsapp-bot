from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routes import router
from app.settings import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Schema is managed by Alembic migrations.
    # Run `alembic upgrade head` before starting the server.
    yield


app = FastAPI(
    title=settings.app_name,
    description="MVP para registrar e consultar gastos pessoais via mensagens de WhatsApp.",
    version=settings.app_version,
    lifespan=lifespan,
)

app.include_router(router)
