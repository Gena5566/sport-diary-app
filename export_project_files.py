import os

# Список путей файлов относительно корня проекта Sport_Diary_app
FILES_TO_EXPORT = [
    "app/models/models.py",
    "app/services/garmin_daily_sync_service.py",
    "app/repositories/garmin_metrics_repo.py",
    "app/services/garmin_metrics_service.py",
    "app/api/garmin.py",
    "static/app.js",
    "app/core/database.py",
    "app/services/garmin_service.py",
    "app/services/garmin_sync_service.py"
]

OUTPUT_FILENAME = "project_code_bundle.txt"

def export_files():
    exported_count = 0
    missing_count = 0

    with open(OUTPUT_FILENAME, "w", encoding="utf-8") as outfile:
        outfile.write("=" * 80 + "\n")
        outfile.write(" SPORT DIARY APP - CODE BUNDLE\n")
        outfile.write("=" * 80 + "\n\n")

        for file_path in FILES_TO_EXPORT:
            if os.path.exists(file_path):
                outfile.write(f"\n{'=' * 80}\n")
                outfile.write(f"FILE: {file_path}\n")
                outfile.write(f"{'=' * 80}\n\n")
                
                try:
                    with open(file_path, "r", encoding="utf-8") as infile:
                        outfile.write(infile.read())
                    outfile.write("\n\n")
                    print(f"[Успешно] Добавлен: {file_path}")
                    exported_count += 1
                except Exception as e:
                    print(f"[Ошибка] Не удалось прочитать {file_path}: {e}")
            else:
                print(f"[Пропущен] Файл не найден: {file_path}")
                outfile.write(f"\n{'=' * 80}\n")
                outfile.write(f"FILE: {file_path} (NOT FOUND)\n")
                outfile.write(f"{'=' * 80}\n\n")
                missing_count += 1

    print("\n" + "=" * 50)
    print(f" Экспорт завершен!")
    print(f" Создан файл: {OUTPUT_FILENAME}")
    print(f" Успешно добавлено: {exported_count}, пропущено (нет файла): {missing_count}")
    print("=" * 50)

if __name__ == "__main__":
    export_files()