from datetime import date, datetime
from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator
from app.models.ai_coach import RecommendationStatus
from app.utils.athlete import calculate_age


# ============================================================
# ATHLETE PROFILE SCHEMAS
# ============================================================

class AthleteProfileBase(BaseModel):
    date_of_birth: Optional[date] = None
    age_group: Optional[str] = Field(default=None, max_length=50)
    sex: Optional[Literal["male", "female"]] = None
    height_cm: Optional[float] = Field(default=None, gt=0)
    weight_kg: Optional[float] = Field(default=None, gt=0)
    sports_experience: Optional[Dict[str, Any]] = None
    training_goals: Optional[Dict[str, Any]] = None
    preferences: Optional[Dict[str, Any]] = None
    schedule_constraints: Optional[Dict[str, Any]] = None
    performance_metrics: Optional[Dict[str, Any]] = None
    recovery_profile: Optional[Dict[str, Any]] = None

    @field_validator("date_of_birth")
    @classmethod
    def validate_date_of_birth(cls, value: date | None) -> date | None:
        if value is not None and value > date.today():
            raise ValueError("Дата рождения не может быть в будущем.")
        return value


class AthleteProfileCreateUpdate(AthleteProfileBase):
    pass


class AthleteProfileResponse(AthleteProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def age(self) -> int | None:
        return calculate_age(self.date_of_birth)


class CoachConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class CoachConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class CoachChatMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=8000)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        content = value.strip()
        if not content:
            raise ValueError("Сообщение не может быть пустым.")
        return content


class CoachChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class CoachChatMessagesPage(BaseModel):
    messages: List[CoachChatMessageResponse]
    has_more: bool
    next_before_id: int | None = None


class CoachChatTurnResponse(BaseModel):
    conversation_id: int
    message: CoachChatMessageResponse


# ============================================================
# GEMINI STRUCTURED OUTPUT SCHEMAS (Иерархический формат)
# ============================================================

class AIAnalysisDetail(BaseModel):
    overall_state: str = Field(description="Общее состояние спортсмена")
    key_observations: List[str] = Field(default_factory=list, description="Ключевые наблюдения")
    potential_causes: List[str] = Field(default_factory=list, description="Возможные причины")
    risk_factors: List[str] = Field(default_factory=list, description="Факторы риска")


class AILongTermAdjustment(BaseModel):
    category: str
    details: List[str] = Field(default_factory=list)


class AIRecommendationsDetail(BaseModel):
    immediate_actions: List[str] = Field(default_factory=list, description="Срочные действия")
    long_term_adjustments: List[AILongTermAdjustment] = Field(default_factory=list, description="Долгосрочные корректировки")


class AICoachResponsePayload(BaseModel):
    model_config = ConfigDict(extra="allow")
    
    analysis: Optional[Dict[str, Any]] = Field(default_factory=dict)
    conclusions: Optional[Dict[str, Any]] = Field(default_factory=dict)
    recommendations: Optional[Any] = Field(default=None)


# ============================================================
# COACH ANALYSIS & RECOMMENDATION RESPONSE SCHEMAS (DB)
# ============================================================

class CoachRecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    change_type: str
    rationale: str
    target_workouts: Optional[List[Any]] = None
    proposed_parameters: Optional[Dict[str, Any]] = None
    priority: int
    status: RecommendationStatus
    created_at: datetime


class CoachAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    metrics_used: Optional[Dict[str, Any]] = None
    trends_identified: Optional[Dict[str, Any]] = None
    load_assessment: Optional[str] = None
    ai_conclusions: Optional[str] = None
    created_at: datetime
    recommendations: List[CoachRecommendationResponse] = Field(default_factory=list)