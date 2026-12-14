
"""
Планировщик автоматической синхронизации Garmin Connect.

Расписание задаётся пользователями в настройках подключения Garmin.

Ручная и автоматическая синхронизация используют
единый Garmin orchestrator.
"""

import asyncio
import logging

from datetime import datetime, timezone
from app.services.garmin_orchestrator import (
    GarminSyncAlreadyRunning,
    run_due_configured_users_garmin_sync,
)

logger = logging.getLogger(__name__)

class SyncScheduler:
    """Планировщик Garmin-синхронизации."""

    def __init__(self):
        self._task: asyncio.Task | None = None
        self._stopping = False

    async def start(self):
        """Запускает фоновую задачу планировщика."""

        if self._task and not self._task.done():
            logger.warning("Garmin scheduler уже запущен")
            return

        self._stopping = False

        self._task = asyncio.create_task(
            self._schedule_sync_checks(),
            name="garmin_daily_scheduler",
        )

        logger.info("Garmin scheduler запущен (user timezones)")

    async def stop(self):
        """Останавливает планировщик."""

        self._stopping = True

        if self._task and not self._task.done():
            self._task.cancel()

            await asyncio.gather(
                self._task,
                return_exceptions=True,
            )

        self._task = None

        logger.info("Garmin scheduler остановлен")

    async def _schedule_sync_checks(self):
        """Проверяет персональные расписания с минутной точностью."""
        while not self._stopping:
            try:
                now = datetime.now(timezone.utc).replace(
                    second=0,
                    microsecond=0,
                )
                await self._execute_sync(now)

            except asyncio.CancelledError:
                break

            except Exception:
                logger.exception(
                    "Ошибка цикла Garmin scheduler"
                )

            if not self._stopping:
                await asyncio.sleep(30)

    async def _execute_sync(self, now: datetime):
        """Выполняет синхронизацию в рабочем потоке."""

        try:
            result = await asyncio.to_thread(
                run_due_configured_users_garmin_sync,
                now,
            )

            for user_result in result:
                logger.info(
                    "Garmin synchronization finished: user_id=%s, status=%s",
                    user_result["user_id"],
                    user_result["status"],
                )

            return result

        except GarminSyncAlreadyRunning:
            logger.warning(
                "Автоматическая синхронизация пропущена: "
                "другая синхронизация уже выполняется"
            )

        except Exception:
            logger.exception(
                "Garmin synchronization execution failed"
            )
            return None


scheduler = SyncScheduler()
