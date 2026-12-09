#!/usr/bin/env python3
"""
Создаёт ZIP-архив с указанными файлами проекта Sport_Diary_app.
Запускать из корня проекта:
    python create_sport_diary_zip.py
"""

import zipfile
from pathlib import Path

# Файлы относительно корня Sport_Diary_app
FILES = [
    "app/models/models.py",
    "app/services/garmin_daily_sync_service.py",
    "app/repositories/garmin_metrics_repo.py",
    "app/services/garmin_metrics_service.py",
    "app/api/garmin.py",
    "static/app.js",
    "app/core/database.py",
    "app/services/garmin_service.py",
    "app/services/garmin_sync_service.py",
]

OUTPUT_ZIP = "sport_diary_selected_files.zip"


def main():
    root = Path.cwd()
    missing = []
    added = []

    with zipfile.ZipFile(OUTPUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_path in FILES:
            full_path = root / rel_path
            if full_path.is_file():
                # Сохраняем структуру папок внутри архива
                zf.write(full_path, arcname=rel_path)
                added.append(rel_path)
                print(f"  + {rel_path}")
            else:
                missing.append(rel_path)
                print(f"  ! отсутствует: {rel_path}")

    print()
    print(f"Архив создан: {OUTPUT_ZIP}")
    print(f"Добавлено файлов: {len(added)}")
    if missing:
        print(f"Не найдено: {len(missing)}")
        for m in missing:
            print(f"  - {m}")


if __name__ == "__main__":
    main()
