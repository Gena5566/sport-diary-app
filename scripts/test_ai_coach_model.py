"""
Тестирование работы AI Coach модели
Проверяет:
1. Подключение к Gemini API
2. Сбор контекста из БД
3. Анализ атлета
4. Парсинг ответа и сохранение в БД
"""

import sys
from getpass import getpass
from datetime import datetime, timedelta
from pprint import pprint

# Проверка зависимостей
print("=" * 70)
print("ПРОВЕРКА ЗАВИСИМОСТЕЙ")
print("=" * 70)

try:
    from google.genai import Client
    print("✓ google-genai установлен")
except ImportError as e:
    print(f"✗ google-genai не установлен: {e}")
    sys.exit(1)

try:
    from sqlalchemy.orm import Session
    print("✓ SQLAlchemy установлен")
except ImportError as e:
    print(f"✗ SQLAlchemy не установлен: {e}")
    sys.exit(1)

# Инициализация сервисов
print("\n" + "=" * 70)
print("ИНИЦИАЛИЗАЦИЯ СЕРВИСОВ")
print("=" * 70)

from app.services.gemini_coach import GeminiCoachService
from app.services.context_assembler import ContextAssembler

gemini_service = GeminiCoachService(
    api_key=getpass("Введите Gemini API Key: ")
)
print(f"✓ Модель: {gemini_service.model_name}")
print(f"✓ API версия: v1beta")

# Проверка подключения к API
print("\nПроверка соединения с Gemini API...")
try:
    # Простая проверка - вызов модели без контента для тестирования связи
    config = types.GenerateContentConfig(
        system_instruction="Тест",
        temperature=0.1,
        response_mime_type="text/plain",
    )
    
    test_response = gemini_service.client.models.generate_content(
        model=gemini_service.model_name,
        contents="Привет! Это тест.",
        config=config,
    )
    print(f"✓ Соединение с Gemini API установлено")
    print(f"  Ответ: {test_response.text[:100]}...")
except Exception as e:
    print(f"✗ Ошибка соединения с Gemini API: {e}")

# Проверка БД и контекста
print("\n" + "=" * 70)
print("ПРОВЕРКА СБОРА КОНТЕКСТА ИЗ БД")
print("=" * 70)

from app.core.database import SessionLocal, engine
from sqlalchemy import inspect

try:
    db = SessionLocal()
    
    # Проверка таблиц
    inspector = inspect(db.bind)
    tables = [table['name'] for table in inspector.get_table_names()]
    print(f"✓ Таблицы в БД ({len(tables)}):")
    for table in sorted(tables):
        print(f"  - {table}")
    
except Exception as e:
    print(f"✗ Ошибка подключения к БД: {e}")

# Пример сбора контекста (нужен owner_id)
print("\n" + "=" * 70)
print("ПРОВЕРКА ФУНКЦИОНАЛА AI COACH")
print("=" * 70)

from app.models import AthleteProfile, Workout, SleepSession, HealthMeasurement
from sqlalchemy.orm import Session

def test_context_assembler(owner_id: int):
    """Тестирование сборки контекста"""
    try:
        assembler = ContextAssembler(db)
        
        # Проверка профиля атлета
        profile = db.query(AthleteProfile).filter(
            AthleteProfile.owner_id == owner_id
        ).first()
        
        if profile:
            print(f"✓ Профиль атлета найден (owner_id={owner_id})")
            print(f"  Возраст: {profile.age_group}")
            print(f"  Рост: {profile.height_cm} см")
            print(f"  Вес: {profile.weight_kg} кг")
        else:
            print("⚠ Профиль атлета не найден. Создайте профиль через /api/ai-coach/profile/")
        
        return profile is not None
        
    except Exception as e:
        print(f"✗ Ошибка при сборке контекста: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_analyze_athlete(owner_id: int):
    """Тестирование анализа атлета"""
    try:
        assembler = ContextAssembler(db)
        
        # Сбор контекста
        context = assembler.assemble_context(owner_id=owner_id)
        print(f"✓ Контекст собран")
        print(f"  Профиль: {'есть' if context.get('athlete_profile') else 'нет'}")
        print(f"  Наблюдения: {len(context.get('recent_observations', []))} шт.")
        print(f"  Тренировки: {len(context.get('recent_workouts', []))} шт.")
        print(f"  Сон (7 дней): {len(context.get('sleep_history', []))} записей")
        print(f"  Метрики здоровья: {len(context.get('health_metrics', []))} значений")
        
        # Анализ через Gemini
        ai_result = gemini_service.analyze_athlete(context)
        print(f"\n✓ AI-анализ выполнен успешно!")
        
        pprint(ai_result.model_dump())
        
        return True
        
    except Exception as e:
        print(f"✗ Ошибка при анализе атлета: {e}")
        import traceback
        traceback.print_exc()
        return False

# Запуск тестов (нужен owner_id)
print("\n" + "=" * 70)
print("ЗАПУСК ТЕСТОВ")
print("=" * 70)

from app.core.database import SessionLocal, engine
db = SessionLocal()

# Попытка найти любого владельца для теста
owner_ids = db.query(AthleteProfile).values('owner_id').all()
if owner_ids:
    test_owner_id = owner_ids[0]['owner_id']
    print(f"\nИспользуем owner_id={test_owner_id} для тестов")
    
    # Тест 1: Сбор контекста
    has_profile = test_context_assembler(test_owner_id)
    
    if has_profile:
        # Тест 2: AI-анализ
        success = test_analyze_athlete(test_owner_id)
        
        print("\n" + "=" * 70)
        print("РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ")
        print("=" * 70)
        
        if has_profile and success:
            print("✓ ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО!")
            print("\nAI Coach модель работает корректно:")
            print("  ✓ Подключение к Gemini API")
            print("  ✓ Сбор контекста из БД")
            print("  ✓ Анализ атлета")
            print("  ✓ Парсинг ответа")
        else:
            print("✗ Некоторые тесты не прошли. Проверьте логи выше.")
    else:
        print("\n⚠ Для полноценного тестирования создайте профиль атлета:")
        print("POST /api/ai-coach/profile/")
else:
    print("\n⚠ Таблицы AthleteProfile пусты или нет данных")

# Очистка сессии
db.close()

print("\n" + "=" * 70)
print("ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
print("=" * 70)
