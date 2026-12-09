"""Модели данных для метрик Garmin Connect."""

from datetime import date, datetime
from typing import Optional, Any
from pydantic import BaseModel, Field


class DailyMetrics(BaseModel):
    """Суточные показатели пользователя от Garmin."""
    
    user_id: str = Field(..., description="ID пользователя")
    date: date = Field(..., description="Дата показателей")
    steps: Optional[int] = Field(None, description="Количество шагов")
    calories_total: Optional[float] = Field(None, description="Общие калории за день")
    calories_active: Optional[float] = Field(None, description="Активные калории")
    calories_basal: Optional[float] = Field(None, description="Базальные калории (BMR)")
    
    # Пульс
    heart_rate_resting: Optional[int] = Field(None, description="Пульс покоя")
    heart_rate_min: Optional[int] = Field(None, description="Минимальный пульс")
    heart_rate_max: Optional[int] = Field(None, description="Максимальный пульс")
    
    # Стресс
    stress_average: Optional[float] = Field(None, description="Средний уровень стресса")
    stress_max: Optional[float] = Field(None, description="Максимальный уровень стресса")
    
    # Сон (в часах)
    sleep_hours: Optional[float] = Field(None, description="Общее время сна")
    sleep_deep_hours: Optional[float] = Field(None, description="Глубокий сон")
    sleep_light_hours: Optional[float] = Field(None, description="Легкий сон")
    sleep_rem_hours: Optional[float] = Field(None, description="REM сон")
    
    # Активность
    distance_meters: Optional[int] = Field(None, description="Пройденное расстояние (метры)")
    floors_ascended: Optional[int] = Field(None, description="Поднятые этажи")
    floors_descended: Optional[int] = Field(None, description="Спущенные этажи")
    
    # Статус покрытия данных
    status: str = Field(default="success", description="Статус получения данных")
    source: str = Field(default="garmin_connect", description="Источник данных")


class LastActivity(BaseModel):
    """Последняя активность пользователя."""
    
    activity_id: Optional[str] = Field(None, description="ID активности")
    name: Optional[str] = Field(None, description="Название активности")
    type: Optional[str] = Field(None, description="Тип активности (бег, плавание и т.д.)")
    date: Optional[datetime] = Field(None, description="Дата активности")
    duration_seconds: Optional[int] = Field(None, description="Длительность в секундах")
    calories: Optional[float] = Field(None, description="Калории тренировки")


class GarminMetricsResponse(BaseModel):
    """Ответ с метриками для отображения на главной странице."""
    
    user_id: str
    date: date
    steps: int | None = None
    calories_total: float | None = None
    heart_rate_resting: int | None = None
    sleep_hours: float | None = None
    
    last_activity: LastActivity | None = None
    status_message: str | None = None


class GarminMetricsCreate(BaseModel):
    """Запрос для сохранения метрик в базу данных."""
    
    user_id: str
    date: date
    steps: Optional[int] = None
    calories_total: Optional[float] = None
    heart_rate_resting: Optional[int] = None
    
    sleep_hours: Optional[float] = None
    sleep_deep_hours: Optional[float] = None
    sleep_light_hours: Optional[float] = None
    sleep_rem_hours: Optional[float] = None
    
    distance_meters: Optional[int] = None
    
    status: str = "success"