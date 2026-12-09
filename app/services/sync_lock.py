"""
Механизм блокировки для предотвращения одновременной синхронизации.
"""

import asyncio
from datetime import datetime
from typing import Optional, Dict
import logging

logger = logging.getLogger(__name__)


class SyncLockManager:
    """Управление блокировками для синхронизации."""
    
    def __init__(self):
        self._locks: Dict[str, asyncio.Lock] = {}
        self._lock_info: Dict[str, datetime] = {}  # {user_id: last_acquired_time}
    
    async def acquire(self, user_id: str) -> bool:
        """Получение блокировки для пользователя."""
        
        if user_id not in self._locks:
            self._locks[user_id] = asyncio.Lock()
        
        lock = self._locks[user_id]
        
        try:
            await lock.acquire()
            self._lock_info[user_id] = datetime.now()
            logger.info(f"Блокировка получена для {user_id} (с {self._lock_info[user_id].strftime('%H:%M')})")
            return True
            
        except asyncio.IncompleteReadError:
            # Ошибка блокировки — возможно, кто-то другой уже синхронизируется
            logger.error(f"Не удалось получить блокировку для {user_id}")
            return False
    
    async def release(self, user_id: str):
        """Освобождение блокировки."""
        
        if user_id in self._locks and not self._locks[user_id].locked():
            try:
                await asyncio.sleep(0)  # Уведомить ожидающие задачи
                logger.info(f"Блокировка освобождена для {user_id}")
            except Exception as e:
                logger.error(f"Ошибка при освобождении блокировки для {user_id}: {e}")
    
    def is_locked(self, user_id: str) -> bool:
        """Проверка наличия активной блокировки."""
        
        if user_id not in self._locks:
            return False
        
        lock = self._locks[user_id]
        
        # Если lock не заблокирован — значит свободен
        return lock.locked()
    
    def get_lock_info(self, user_id: str) -> Optional[datetime]:
        """Получение информации о блокировке."""
        
        return self._lock_info.get(user_id)


# Глобальный экземпляр менеджера блокировок
sync_lock_manager = SyncLockManager()
