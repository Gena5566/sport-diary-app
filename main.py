from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.models import models

from app.api.auth import router as auth_router
from app.api.workouts import router as workouts_router
from app.api.exercises import router as exercises_router
from app.api.garmin import router as garmin_router
from app.api.ai_coach import router as ai_coach_router

from app.services.sync_scheduler import scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Жизненный цикл приложения."""

    await scheduler.start()

    try:
        yield

    finally:
        await scheduler.stop()


app = FastAPI(
    title="Sport Diary AI Coach",
    lifespan=lifespan,
)


@app.get("/api")
def api_root():
    return {
        "message": "Welcome to Sport Diary AI Coach API"
    }


# API регистрируем до StaticFiles.
app.include_router(
    auth_router,
    prefix="/api/v1",
)

app.include_router(
    workouts_router,
    prefix="/api/v1",
)

app.include_router(
    exercises_router,
    prefix="/api/v1",
)

app.include_router(
    garmin_router,
    prefix="/api/v1",
)

app.include_router(
    ai_coach_router,
    prefix="/api/v1",
)


# Статические файлы подключаем последними.
app.mount(
    "/",
    StaticFiles(directory="static", html=True),
    name="static",
)
