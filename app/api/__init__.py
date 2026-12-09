# Подключение всех API роутеров
from app.api.auth import router as auth_router
from app.api.workouts import router as workouts_router
from app.api.ai_coach import router as ai_coach_router  
from app.api.garmin import router as garmin_router
from app.api.exercises import router as exercises_router
from app.api.workout_exercises import router as workout_exercises_router
