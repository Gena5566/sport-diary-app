from contextlib import asynccontextmanager
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.models import models
from app.api.workouts import router as workouts_router
from app.api.exercises import router as exercises_router
from app.api.ai_coach import router as ai_coach_router
from app.api.garmin import router as garmin_router
from app.api.auth import router as auth_router
from app.api.user_credentials import router as user_credentials_router
from app.api.wellbeing import router as wellbeing_router
from app.services.sync_scheduler import scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("VERCEL") != "1":
        await scheduler.start()
    try:
        yield
    finally:
        if os.getenv("VERCEL") != "1":
            await scheduler.stop()


app = FastAPI(title="Sport Diary AI Coach", lifespan=lifespan)
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

# Подключаем роуты API
app.include_router(
    workouts_router,
    prefix="/api/v1",
    tags=["workouts"],
)

app.include_router(
    exercises_router,
    prefix="/api/v1",
    tags=["exercises"],
)

app.include_router(
    ai_coach_router,
    prefix="/api/v1",
    tags=["ai-coach"],
)

app.include_router(
    garmin_router,
    prefix="/api/v1",
)

app.include_router(
    user_credentials_router,
    prefix="/api/v1",
)

app.include_router(
    wellbeing_router,
    prefix="/api/v1",
)

app.include_router(
    auth_router,
    prefix="/api/v1",
)


# Переносим старый корневой эндпоинт на /api, чтобы не конфликтовал с фронтендом
@app.get("/api")
async def api_root():
    return {"message": "Welcome to Sport Diary AI Coach API"}


@app.get("/chat", include_in_schema=False)
async def chat_page():
    return FileResponse(STATIC_DIR / "chat.html")


# Монтируем папку static на корень ("/"), чтобы открывался index.html
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
