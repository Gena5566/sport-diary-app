from datetime import datetime
from getpass import getpass
from pathlib import Path
import sqlite3
import sys

from pwdlib import PasswordHash
from sqlalchemy import func, or_, update

from app.core.database import SessionLocal, engine
from app.models.models import User


USER_ID = 1
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def create_database_backup():
    """Создаёт согласованную SQLite-копию через SQLite backup API."""

    if engine.url.get_backend_name() != "sqlite":
        raise RuntimeError(
            "Ожидалась SQLite база данных. Автоматический backup отменён."
        )

    backup_dir = PROJECT_ROOT / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"sql_app_before_password_{timestamp}.db"

    raw_connection = engine.raw_connection()

    try:
        source_connection = raw_connection.driver_connection

        with sqlite3.connect(str(backup_path)) as backup_connection:
            source_connection.backup(backup_connection)

        with sqlite3.connect(str(backup_path)) as check_connection:
            result = check_connection.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

        if result != "ok":
            backup_path.unlink(missing_ok=True)
            raise RuntimeError(
                f"Проверка резервной копии не пройдена: {result}"
            )

    finally:
        raw_connection.close()

    return backup_path


def main():
    print("Первичная установка пароля Sport Diary")
    print(f"Целевой пользователь: id={USER_ID}")
    print()

    db = SessionLocal()

    try:
        user = db.query(User).filter(User.id == USER_ID).first()

        if user is None:
            raise RuntimeError(
                f"Пользователь id={USER_ID} не найден. "
                "Никаких изменений не выполнено."
            )

        if user.hashed_password and user.hashed_password.strip():
            raise RuntimeError(
                "У пользователя уже установлен пароль. "
                "Перезапись запрещена."
            )

        password = getpass("Введите новый пароль (минимум 12 символов): ")
        password_confirmation = getpass("Повторите новый пароль: ")

        if password != password_confirmation:
            raise ValueError("Пароли не совпадают.")

        if len(password) < 12:
            raise ValueError("Пароль должен содержать минимум 12 символов.")

        if not password.strip():
            raise ValueError("Пароль не может состоять из пробелов.")

        hasher = PasswordHash.recommended()
        password_hash = hasher.hash(password)

        if not hasher.verify(password, password_hash):
            raise RuntimeError("Проверка созданного хеша не прошла.")

        # Резервная копия создаётся до изменения базы.
        backup_path = create_database_backup()
        print(f"\nРезервная копия создана: {backup_path}")

        # Обновляем только hashed_password и только если поле пустое.
        result = db.execute(
            update(User)
            .where(
                User.id == USER_ID,
                or_(
                    User.hashed_password.is_(None),
                    func.trim(User.hashed_password) == "",
                ),
            )
            .values(hashed_password=password_hash)
        )

        if result.rowcount != 1:
            db.rollback()
            raise RuntimeError(
                "Пароль не записан: запись изменилась или "
                "пароль уже был установлен."
            )

        db.commit()

        saved_user = db.query(User).filter(User.id == USER_ID).first()

        if (
            saved_user is None
            or not saved_user.hashed_password
            or not hasher.verify(password, saved_user.hashed_password)
        ):
            raise RuntimeError(
                "Не удалось подтвердить сохранение пароля."
            )

        print("\nУСПЕХ")
        print(f"Пользователь id={USER_ID}: сохранён")
        print("Пароль: установлен")
        print("Алгоритм: Argon2")
        print("Проверка хеша: пройдена")
        print("Другие поля пользователя: не изменялись")
        print("Новые пользователи: не создавались")
        print("Garmin API: не вызывался")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nОШИБКА: {exc}", file=sys.stderr)
        sys.exit(1)
