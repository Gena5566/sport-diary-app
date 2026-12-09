import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Index,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RecommendationStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    expired = "expired"


class AthleteProfile(Base):
    __tablename__ = "athlete_profiles"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    
    # Персональная информация и биометрия
    date_of_birth = Column(Date, nullable=True)
    age_group = Column(String(50), nullable=True)
    sex = Column(String(10), nullable=True)  # male / female
    height_cm = Column(Float, nullable=True)
    weight_kg = Column(Float, nullable=True)
    
    # Гибкие блоки конфигурации (хранятся в JSON для удобства изменения структуры)
    sports_experience = Column(JSON, nullable=True)     # Опыт в дисциплинах (бокс, борьба и т.д.)
    training_goals = Column(JSON, nullable=True)         # Цели и сроки
    preferences = Column(JSON, nullable=True)            # Предпочтения по нагрузке и интенсивности
    schedule_constraints = Column(JSON, nullable=True)   # Расписание и ограничения
    performance_metrics = Column(JSON, nullable=True)    # Силовые и функциональные тесты
    recovery_profile = Column(JSON, nullable=True)       # Сон, базовое восстановление
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", backref="athlete_profile")


class AthleteObservation(Base):
    """
    Долговременная память AI: факты, субъективные жалобы и паттерны, 
    извлеченные из бесед или заметок (семантическая/память наблюдений).
    """
    __tablename__ = "athlete_observations"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    
    observation_text = Column(Text, nullable=False)  # Например: "После спаррингов сильно устают ноги"
    source_type = Column(String(50), default="chat") # chat, manual_note, ai_inferred
    confidence_score = Column(Float, default=1.0)    # Достоверность факта
    
    created_at = Column(DateTime, default=datetime.utcnow)


class CoachConversation(Base):
    __tablename__ = "coach_conversations"
    __table_args__ = (
        Index("ix_coach_conversations_owner_updated", "owner_id", "updated_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = Column(String(120), nullable=False, default="Новый диалог")
    summary = Column(Text, nullable=True)
    summary_through_message_id = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=_utcnow)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )

    messages = relationship(
        "CoachChatMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="CoachChatMessage.id",
    )


class CoachChatMessage(Base):
    __tablename__ = "coach_chat_messages"
    __table_args__ = (
        Index(
            "ix_coach_chat_messages_conversation_id_id",
            "conversation_id",
            "id",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(
        Integer,
        ForeignKey("coach_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=_utcnow)

    conversation = relationship("CoachConversation", back_populates="messages")


class CoachAnalysis(Base):
    """Результаты аналитической работы AI-тренера за определенный период"""
    __tablename__ = "coach_analyses"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)
    
    metrics_used = Column(JSON, nullable=True)          # Использованные показатели (нагрузка, пульс, сон)
    trends_identified = Column(JSON, nullable=True)     # Выявленные тенденции
    load_assessment = Column(Text, nullable=True)       # Оценка тренировочной нагрузки
    ai_conclusions = Column(Text, nullable=True)        # Общие выводы AI-тренера/врача
    
    created_at = Column(DateTime, default=datetime.utcnow)

    recommendations = relationship("CoachRecommendation", back_populates="analysis", cascade="all, delete-orphan")


class CoachRecommendation(Base):
    """Конкретные предложения и корректировки программы от AI"""
    __tablename__ = "coach_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(Integer, ForeignKey("coach_analyses.id", ondelete="CASCADE"), nullable=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    
    change_type = Column(String(100), nullable=False)   # Тип изменения (например, "reduce_intensity", "add_rest_day")
    rationale = Column(Text, nullable=False)            # Научное/тренировочное обоснование
    target_workouts = Column(JSON, nullable=True)       # Какие тренировки предлагается изменить
    proposed_parameters = Column(JSON, nullable=True)   # Новые параметры (интенсивность, длительность)
    priority = Column(Integer, default=1)               # Приоритет рекомендации
    status = Column(Enum(RecommendationStatus), default=RecommendationStatus.pending)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    analysis = relationship("CoachAnalysis", back_populates="recommendations")