import logging
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.api.auth import get_current_user, verify_csrf_token
from app.models.ai_coach import (
    AthleteProfile,
    AthleteObservation,
    CoachAnalysis,
    CoachChatMessage,
    CoachConversation,
    CoachRecommendation,
    RecommendationStatus,
)
from app.schemas.ai_coach import (
    CoachChatMessageCreate,
    CoachChatMessagesPage,
    CoachChatTurnResponse,
    CoachConversationCreate,
    CoachConversationResponse,
    AthleteProfileCreateUpdate,
    AthleteProfileResponse,
    CoachAnalysisResponse,
)
from app.services.context_assembler import ContextAssembler
from app.services.gemini_coach import GeminiCoachService, GeminiResponseError
from app.services.user_credentials import (
    CredentialConfigurationError,
    CredentialNotConfiguredError,
    get_user_gemini_api_key,
)

router = APIRouter(prefix="/ai-coach", tags=["AI Coach"])
logger = logging.getLogger(__name__)

CHAT_RECENT_MESSAGES = 20
CHAT_SUMMARY_BATCH_SIZE = 30
CHAT_SUMMARY_TRIGGER_SIZE = CHAT_SUMMARY_BATCH_SIZE + CHAT_RECENT_MESSAGES
CHAT_MAX_MESSAGES_PER_USER = 10_000
CHAT_RETAINED_MESSAGES_PER_CONVERSATION = 100


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_gemini_service(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GeminiCoachService:
    """Создаёт Gemini service из ключа, принадлежащего текущему пользователю."""
    try:
        api_key = get_user_gemini_api_key(db, current_user.id)
    except CredentialNotConfiguredError as exc:
        raise HTTPException(
            status_code=400,
            detail="Сначала настройте Gemini API Key в разделе подключений.",
        ) from exc
    except CredentialConfigurationError as exc:
        logger.error(
            "Gemini credentials unavailable for user_id=%s (%s)",
            current_user.id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Gemini временно недоступен.",
        ) from None
    try:
        return GeminiCoachService(api_key=api_key)
    except Exception as exc:
        logger.error(
            "Gemini service initialization failed for user_id=%s (%s)",
            current_user.id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Gemini временно недоступен.",
        ) from None


def _conversation_for_user(
    db: Session,
    conversation_id: int,
    owner_id: int,
) -> CoachConversation:
    conversation = (
        db.query(CoachConversation)
        .filter(
            CoachConversation.id == conversation_id,
            CoachConversation.owner_id == owner_id,
        )
        .first()
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Диалог не найден.")
    return conversation


def _message_count(db: Session, owner_id: int) -> int:
    return (
        db.query(func.count(CoachChatMessage.id))
        .join(CoachConversation)
        .filter(CoachConversation.owner_id == owner_id)
        .scalar()
        or 0
    )


def _prune_summarized_messages(
    db: Session,
    owner_id: int,
    target_count: int,
) -> int:
    """Delete only summarized messages older than the per-dialog retention window."""
    conversations = (
        db.query(CoachConversation)
        .filter(
            CoachConversation.owner_id == owner_id,
            CoachConversation.summary_through_message_id > 0,
        )
        .order_by(CoachConversation.updated_at.asc())
        .all()
    )
    for conversation in conversations:
        recent_ids = (
            db.query(CoachChatMessage.id)
            .filter(CoachChatMessage.conversation_id == conversation.id)
            .order_by(CoachChatMessage.id.desc())
            .limit(CHAT_RETAINED_MESSAGES_PER_CONVERSATION)
            .all()
        )
        if len(recent_ids) < CHAT_RETAINED_MESSAGES_PER_CONVERSATION:
            continue

        oldest_retained_id = min(row[0] for row in recent_ids)
        cutoff_id = min(
            conversation.summary_through_message_id,
            oldest_retained_id - 1,
        )
        if cutoff_id <= 0:
            continue
        db.query(CoachChatMessage).filter(
            CoachChatMessage.conversation_id == conversation.id,
            CoachChatMessage.id <= cutoff_id,
        ).delete(synchronize_session=False)
        db.flush()
        if _message_count(db, owner_id) <= target_count:
            break
    db.commit()
    return _message_count(db, owner_id)


def _ensure_message_capacity(db: Session, owner_id: int) -> None:
    message_count = _message_count(db, owner_id)
    max_before_turn = CHAT_MAX_MESSAGES_PER_USER - 2
    if message_count <= max_before_turn:
        return

    remaining = _prune_summarized_messages(
        db,
        owner_id,
        target_count=max_before_turn,
    )
    if remaining > max_before_turn:
        owner = db.query(User).filter(User.id == owner_id).first()
        conversations = (
            db.query(CoachConversation)
            .filter(CoachConversation.owner_id == owner_id)
            .order_by(CoachConversation.updated_at.asc())
            .all()
        )
        gemini_service = None
        for conversation in conversations:
            while remaining > max_before_turn:
                db.refresh(conversation)
                recent_ids = (
                    db.query(CoachChatMessage.id)
                    .filter(
                        CoachChatMessage.conversation_id == conversation.id,
                    )
                    .order_by(CoachChatMessage.id.desc())
                    .limit(CHAT_RETAINED_MESSAGES_PER_CONVERSATION)
                    .all()
                )
                if len(recent_ids) < CHAT_RETAINED_MESSAGES_PER_CONVERSATION:
                    break
                oldest_retained_id = min(row[0] for row in recent_ids)
                if (
                    conversation.summary_through_message_id
                    >= oldest_retained_id - 1
                ):
                    break
                pending_count = (
                    db.query(func.count(CoachChatMessage.id))
                    .filter(
                        CoachChatMessage.conversation_id == conversation.id,
                        CoachChatMessage.id
                        > conversation.summary_through_message_id,
                    )
                    .scalar()
                    or 0
                )
                if pending_count <= CHAT_RECENT_MESSAGES:
                    break

                if gemini_service is None:
                    if owner is None:
                        break
                    gemini_service = get_gemini_service(
                        current_user=owner,
                        db=db,
                    )
                previous_summary_through = (
                    conversation.summary_through_message_id
                )
                try:
                    updated = _summarize_old_messages(
                        db,
                        conversation,
                        gemini_service,
                        force=True,
                    )
                except Exception as exc:
                    db.rollback()
                    logger.warning(
                        "Chat retention summary deferred for "
                        "user_id=%s conversation_id=%s (%s)",
                        owner_id,
                        conversation.id,
                        type(exc).__name__,
                    )
                    break
                db.refresh(conversation)
                if (
                    not updated
                    or conversation.summary_through_message_id
                    <= previous_summary_through
                ):
                    break
                remaining = _prune_summarized_messages(
                    db,
                    owner_id,
                    target_count=max_before_turn,
                )
            if remaining <= max_before_turn:
                break

    if remaining > max_before_turn:
        raise HTTPException(
            status_code=507,
            detail=(
                "Достигнут лимит истории чата. Сначала дождитесь суммаризации "
                "старых сообщений или удалите ненужные диалоги."
            ),
        )


def _memory_terms(value: str) -> set[str]:
    return {
        term
        for term in re.findall(r"[^\W_]{3,}", value.casefold(), flags=re.UNICODE)
    }


def _relevant_conversation_memories(
    db: Session,
    owner_id: int,
    current_conversation_id: int,
    message: str,
) -> list[dict[str, str]]:
    query_terms = _memory_terms(message)
    if not query_terms:
        return []

    summaries = (
        db.query(CoachConversation)
        .filter(
            CoachConversation.owner_id == owner_id,
            CoachConversation.id != current_conversation_id,
            CoachConversation.summary.isnot(None),
            CoachConversation.summary != "",
        )
        .order_by(CoachConversation.updated_at.desc())
        .limit(50)
        .all()
    )
    scored = []
    for conversation in summaries:
        summary = conversation.summary or ""
        overlap = query_terms.intersection(_memory_terms(summary))
        if overlap:
            scored.append((len(overlap), conversation, summary))
    scored.sort(key=lambda item: (item[0], item[1].updated_at), reverse=True)
    return [
        {
            "conversation_title": conversation.title,
            "summary": summary,
        }
        for _, conversation, summary in scored[:3]
    ]


def _summarize_old_messages(
    db: Session,
    conversation: CoachConversation,
    gemini_service: GeminiCoachService,
    force: bool = False,
) -> bool:
    pending_messages = (
        db.query(CoachChatMessage)
        .filter(
            CoachChatMessage.conversation_id == conversation.id,
            CoachChatMessage.id > conversation.summary_through_message_id,
        )
        .order_by(CoachChatMessage.id.asc())
        .limit(CHAT_SUMMARY_TRIGGER_SIZE + 1)
        .all()
    )
    trigger_size = (
        CHAT_RECENT_MESSAGES if force else CHAT_SUMMARY_TRIGGER_SIZE
    )
    if len(pending_messages) <= trigger_size:
        return False

    batch = pending_messages[:CHAT_SUMMARY_BATCH_SIZE]
    summary = gemini_service.summarize_conversation(
        conversation.summary,
        [{"role": item.role, "content": item.content} for item in batch],
    )
    conversation.summary = summary
    conversation.summary_through_message_id = batch[-1].id
    conversation.updated_at = _utcnow()
    db.commit()
    return True


@router.get(
    "/chat/conversations",
    response_model=list[CoachConversationResponse],
)
def list_chat_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(CoachConversation)
        .filter(CoachConversation.owner_id == current_user.id)
        .order_by(CoachConversation.updated_at.desc())
        .limit(100)
        .all()
    )


@router.post(
    "/chat/conversations",
    response_model=CoachConversationResponse,
    status_code=201,
)
def create_chat_conversation(
    payload: CoachConversationCreate,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    title = payload.title.strip() if payload.title else ""
    conversation = CoachConversation(
        owner_id=current_user.id,
        title=title or "Новый диалог",
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get(
    "/chat/conversations/{conversation_id}/messages",
    response_model=CoachChatMessagesPage,
)
def list_chat_messages(
    conversation_id: int,
    limit: int = 100,
    before_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _conversation_for_user(db, conversation_id, current_user.id)
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=422, detail="limit должен быть от 1 до 200.")

    query = db.query(CoachChatMessage).filter(
        CoachChatMessage.conversation_id == conversation_id,
    )
    if before_id is not None:
        query = query.filter(CoachChatMessage.id < before_id)
    rows = query.order_by(CoachChatMessage.id.desc()).limit(limit).all()
    rows.reverse()
    return {
        "messages": rows,
        "has_more": len(rows) == limit,
        "next_before_id": rows[0].id if rows else None,
    }


@router.delete("/chat/conversations/{conversation_id}")
def delete_chat_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    conversation = _conversation_for_user(db, conversation_id, current_user.id)
    db.query(CoachChatMessage).filter(
        CoachChatMessage.conversation_id == conversation.id,
    ).delete(synchronize_session=False)
    db.delete(conversation)
    db.commit()
    return {"status": "deleted"}


@router.post(
    "/chat/conversations/{conversation_id}/messages",
    response_model=CoachChatTurnResponse,
)
def send_chat_message(
    conversation_id: int,
    payload: CoachChatMessageCreate,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    conversation = _conversation_for_user(db, conversation_id, current_user.id)
    _ensure_message_capacity(db, current_user.id)

    user_message = CoachChatMessage(
        conversation_id=conversation.id,
        role="user",
        content=payload.content,
    )
    db.add(user_message)
    conversation.updated_at = _utcnow()
    db.commit()
    db.refresh(user_message)

    if conversation.title == "Новый диалог":
        conversation.title = (
            payload.content[:117].rstrip() + "..."
            if len(payload.content) > 120
            else payload.content
        )
        db.commit()

    try:
        gemini_service = get_gemini_service(
            current_user=current_user,
            db=db,
        )
        context = ContextAssembler(db).assemble_context(owner_id=current_user.id)
        context["response_language"] = current_user.preferred_language
        context["current_conversation_summary"] = conversation.summary
        context["relevant_chat_memories"] = _relevant_conversation_memories(
            db,
            current_user.id,
            conversation.id,
            payload.content,
        )
        history_rows = (
            db.query(CoachChatMessage)
            .filter(
                CoachChatMessage.conversation_id == conversation.id,
                CoachChatMessage.id < user_message.id,
            )
            .order_by(CoachChatMessage.id.desc())
            .limit(CHAT_RECENT_MESSAGES)
            .all()
        )
        history_rows.reverse()
        answer = gemini_service.respond_to_chat(
            context,
            [{"role": item.role, "content": item.content} for item in history_rows],
            payload.content,
        )
        if not answer.strip():
            raise ValueError("Gemini вернул пустой ответ.")
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "Gemini chat failed for user_id=%s conversation_id=%s (%s)",
            current_user.id,
            conversation.id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail=(
                "Не удалось получить ответ AI-тренера. Ваше сообщение сохранено; "
                "попробуйте отправить его ещё раз."
            ),
        ) from None

    assistant_message = CoachChatMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=answer.strip(),
    )
    db.add(assistant_message)
    conversation.updated_at = _utcnow()
    db.commit()
    db.refresh(assistant_message)

    try:
        _summarize_old_messages(db, conversation, gemini_service)
    except Exception as exc:
        db.rollback()
        logger.warning(
            "Chat summarization deferred for user_id=%s conversation_id=%s (%s)",
            current_user.id,
            conversation.id,
            type(exc).__name__,
        )

    return {
        "conversation_id": conversation.id,
        "message": assistant_message,
    }


@router.post("/profile", response_model=AthleteProfileResponse)
def create_or_update_profile(
    profile_data: AthleteProfileCreateUpdate,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    """Создать или обновить профиль атлета."""
    profile = (
        db.query(AthleteProfile)
        .filter(AthleteProfile.owner_id == current_user.id)
        .first()
    )
    
    if not profile:
        profile = AthleteProfile(
            owner_id=current_user.id,
            **profile_data.model_dump(),
        )
        db.add(profile)
    else:
        for key, value in profile_data.model_dump(exclude_unset=True).items():
            setattr(profile, key, value)
            
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/profile", response_model=AthleteProfileResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Получить профиль атлета."""
    profile = (
        db.query(AthleteProfile)
        .filter(AthleteProfile.owner_id == current_user.id)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Athlete profile not found")
    return profile


@router.post("/observations")
def add_observation(
    observation_text: str,
    source_type: str = "chat",
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    """Добавить наблюдение или жалобу в долговременную память AI."""
    obs = AthleteObservation(
        owner_id=current_user.id,
        observation_text=observation_text,
        source_type=source_type,
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    return {"status": "success", "observation_id": obs.id}


@router.post("/analyze", response_model=CoachAnalysisResponse)
def run_ai_analysis(
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
    gemini_service: GeminiCoachService = Depends(get_gemini_service),
):
    """
    Сбор контекста -> Вызов Gemini API -> Безопасный парсинг и сохранение в БД.
    """
    assembler = ContextAssembler(db)
    context = assembler.assemble_context(owner_id=current_user.id)
    context["response_language"] = current_user.preferred_language
    
    try:
        ai_result = gemini_service.analyze_athlete(context)
    except Exception as exc:
        logger.error(
            "Gemini analysis failed for user_id=%s (%s, reason=%s)",
            current_user.id,
            type(exc).__name__,
            exc.reason if isinstance(exc, GeminiResponseError) else "provider_error",
        )
        raise HTTPException(
            status_code=502,
            detail="Не удалось выполнить AI-анализ. Попробуйте позже.",
        ) from None
    
    # Превращаем результат ответа в словарь для удобного извлечения
    ai_dict = ai_result.model_dump() if hasattr(ai_result, "model_dump") else ai_result
    
    analysis_block = ai_dict.get("analysis", {})
    conclusions_block = ai_dict.get("conclusions", {})
    recs_block = ai_dict.get("recommendations", {})
    
    messages = {
        "en": {
            "status": "Status",
            "analysis_complete": "Training load analysis completed.",
            "conclusions_fallback": "Recommendations are based on the current data.",
        },
        "ru": {
            "status": "Состояние",
            "analysis_complete": "Анализ тренировочной нагрузки завершен.",
            "conclusions_fallback": "Рекомендации сформированы на основе текущих данных.",
        },
        "uk": {
            "status": "Стан",
            "analysis_complete": "Аналіз тренувального навантаження завершено.",
            "conclusions_fallback": "Рекомендації сформовано на основі поточних даних.",
        },
    }
    localized = messages.get(current_user.preferred_language, messages["en"])

    # 1. Извлекаем общую оценку (поддерживаем оба варианта ключей)
    overall_text = (
        analysis_block.get("overall_assessment") or 
        analysis_block.get("overall_state") or 
        localized["analysis_complete"]
    )
    load_assessment = f'{localized["status"]}: {overall_text}'
    
    # 2. Собираем выводы из блоков analysis и conclusions
    conclusions_parts = []
    def collect_conclusions(value):
        if isinstance(value, str) and value.strip():
            conclusions_parts.append(f"• {value}")
        elif isinstance(value, dict):
            for item in value.values():
                collect_conclusions(item)
        elif isinstance(value, list):
            for item in value:
                collect_conclusions(item)

    collect_conclusions(conclusions_block)
    ai_conclusions = (
        "\n\n".join(conclusions_parts)
        if conclusions_parts
        else localized["conclusions_fallback"]
    )
    
    trends = {
        "analysis_summary": analysis_block,
        "conclusions_summary": conclusions_block
    }
    
    # 3. Сохраняем анализ в БД
    analysis = CoachAnalysis(
        owner_id=current_user.id,
        load_assessment=load_assessment,
        ai_conclusions=ai_conclusions,
        trends_identified=trends,
        metrics_used={
            "total_workouts_analyzed": len(context.get("recent_workouts", [])),
            "total_observations": len(
                context.get("recent_observations", [])
            ),
        },
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    
    # 4. Рекурсивно или итеративно извлекаем все рекомендации из словаря/списков
    def extract_recommendations_to_db(data):
        if isinstance(data, dict):
            for sub_key, sub_val in data.items():
                extract_recommendations_to_db(sub_val)
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, str):
                    rec = CoachRecommendation(
                        analysis_id=analysis.id,
                        owner_id=current_user.id,
                        change_type="general_recommendation",
                        rationale=item,
                        priority=1,
                        status=RecommendationStatus.pending,
                    )
                    db.add(rec)
                elif isinstance(item, dict):
                    desc = item.get("description") or item.get("details") or str(item)
                    if isinstance(desc, list):
                        desc = "\n".join(desc)
                    rec_type = item.get("type") or item.get("category") or "adjustment"
                    
                    rec = CoachRecommendation(
                        analysis_id=analysis.id,
                        owner_id=current_user.id,
                        change_type=str(rec_type),
                        rationale=str(desc),
                        priority=2,
                        status=RecommendationStatus.pending,
                    )
                    db.add(rec)

    extract_recommendations_to_db(recs_block)
    
    db.commit()
    db.refresh(analysis)
    
    return analysis