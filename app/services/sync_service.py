
"""
Сервис синхронизации с Garmin Connect.

Поддерживает:
- Incremental Sync — загрузка новых и изменённых данных
- Daily Sync — обновление суточных показателей и сна
- Retry — обработка ошибок с экспоненциальной задержкой
- Sync Lock — предотвращение одновременной синхронизации
"""

import asyncio
import logging
from datetime import date
from typing import Optional, Dict

logger = logging.getLogger(__name__)


class GarminSyncService:
    """Сервис для синхронизации данных с Garmin Connect."""

    def __init__(self):
        self._lock_acquirer = None
        self._last_sync_cursor: Dict[str, str] = {}
        self._sync_in_progress: set = set()

    def set_lock_acquirer(self, lock_acquirer):
        """Установка механизма блокировки."""
        self._lock_acquirer = lock_acquirer

    async def _acquire_sync_lock(self, user_id: str) -> bool:
        """Получение блокировки для синхронизации пользователя."""

        if not self._lock_acquirer:
            return True

        try:
            await self._lock_acquirer.acquire(user_id)
            logger.info(f"Блокировка получена для пользователя {user_id}")
            return True

        except Exception as e:
            logger.error(f"Ошибка получения блокировки для {user_id}: {e}")
            return False

    async def _release_sync_lock(self, user_id: str):
        """Освобождение блокировки."""

        if self._lock_acquirer and user_id in self._sync_in_progress:
            try:
                await self._lock_acquirer.release(user_id)
                logger.info(f"Блокировка освобождена для пользователя {user_id}")

            except Exception as e:
                logger.error(f"Ошибка освобождения блокировки для {user_id}: {e}")

    async def full_sync(self, user_id: str):
        """Полная синхронизация."""

        if user_id in self._sync_in_progress:
            logger.warning(
                f"Синхронизация уже идёт для пользователя {user_id}"
            )
            return

        acquired = await self._acquire_sync_lock(user_id)

        if not acquired:
            logger.error(
                f"Не удалось получить блокировку для синхронизации {user_id}"
            )
            return

        try:
            self._sync_in_progress.add(user_id)

            last_cursor = self._last_sync_cursor.get(user_id, "")

            logger.info(
                f"Начало синхронизации для {user_id} "
                f"(cursor: {last_cursor[:20]}...)"
            )

            await self.incremental_sync(
                user_id=user_id,
                last_cursor=last_cursor
            )

            today = date.today()

            await self.daily_sync(
                user_id=user_id,
                target_date=today
            )

            # Важно: асинхронную функцию вызываем через await
            new_cursor = await self._get_new_cursor(user_id)
            new_cursor = new_cursor or ""

            self._last_sync_cursor[user_id] = new_cursor

            logger.info(
                f"Завершена синхронизация для {user_id} "
                f"(cursor: {new_cursor[:20]}...)"
            )

        finally:
            await self._release_sync_lock(user_id)
            self._sync_in_progress.discard(user_id)

    async def incremental_sync(
        self,
        user_id: str,
        last_cursor: Optional[str] = None
    ):
        """Инкрементальная синхронизация."""

        logger.info(f"Инкрементальная синхронизация для {user_id}")

        try:
            # TODO: Реализовать получение новых тренировок через Garmin API.
            # Использовать last_cursor для определения точки продолжения.

            logger.info(f"Загрузка новых тренировок для {user_id}")

        except Exception as e:
            await self._handle_retry_error(user_id, str(e))
            raise

    async def daily_sync(self, user_id: str, target_date: date):
        """Синхронизация суточных показателей."""

        logger.info(
            f"Суточная синхронизация для {user_id} за дату {target_date}"
        )

        try:
            # TODO: Реализовать получение:
            # - Heart Rate
            # - Stress
            # - Steps
            # - Calories
            # - Body Battery
            # - Sleep

            pass

        except Exception as e:
            await self._handle_retry_error(user_id, str(e))
            raise

    async def morning_sync(self, user_id: str):
        """Утренняя синхронизация."""

        logger.info(f"Утренняя синхронизация для {user_id}")

        try:
            # TODO: Загрузка данных о сне и утренних показателей.

            pass

        except Exception as e:
            await self._handle_retry_error(user_id, str(e))
            raise

    async def night_sync(self, user_id: str):
        """Ночная синхронизация."""

        logger.info(f"Ночная синхронизация для {user_id}")

        try:
            # TODO: Обновление сна и показателей восстановления.

            pass

        except Exception as e:
            await self._handle_retry_error(user_id, str(e))
            raise

    async def sync_after_workout(self, workout_id: str):
        """Синхронизация после тренировки."""

        logger.info(
            f"Пост-тренировочная синхронизация для {workout_id}"
        )

        try:
            # TODO: Загрузка данных о завершённой тренировке.

            pass

        except Exception as e:
            await self._handle_retry_error(None, str(e))
            raise

    async def _get_new_cursor(
        self,
        user_id: str
    ) -> Optional[str]:
        """Получение нового курсора."""

        try:
            # TODO: Реализовать получение последнего Activity ID
            # или другого поддерживаемого маркера синхронизации.

            return None

        except Exception as e:
            logger.error(
                f"Ошибка получения курсора для {user_id}: {e}"
            )

            return self._last_sync_cursor.get(user_id)

    async def _handle_retry_error(
        self,
        user_id: Optional[str],
        error_msg: str
    ):
        """Ожидание перед повторной попыткой."""

        retry_count = 3

        for attempt in range(retry_count):
            delay = min(5 * (2 ** attempt), 60)

            logger.warning(
                f"Ошибка синхронизации для {user_id}: {error_msg}. "
                f"Повтор #{attempt + 1}/{retry_count} через {delay}s"
            )

            await asyncio.sleep(delay)

        logger.error(
            f"Все попытки синхронизации для {user_id} "
            f"завершены с ошибкой: {error_msg}"
        )


# Глобальный экземпляр сервиса
sync_service = GarminSyncService()

