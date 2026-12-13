# Sport Diary

Sport Diary — веб-приложение для ведения тренировочного дневника и отслеживания
спортивных показателей. Оно объединяет ручные тренировки, данные Garmin Connect
и персональные рекомендации AI Coach в одном интерфейсе.

![Главная страница Sport Diary с дневником активности и быстрыми действиями](./static/images/sport-diary-preview.png)

## Возможности

- Регистрация и вход пользователей; данные тренировок и подключений изолированы
  по аккаунтам.
- Календарь активности и дневник тренировок с просмотром и редактированием
  записей, включая упражнения и подходы.
- Подключение Garmin Connect, импорт тренировок, показателей здоровья и сна,
  а также ручная синхронизация.
- Настройки автоматической синхронизации Garmin на постоянно работающем сервере.
- Профиль спортсмена, наблюдения и анализ тренировок с помощью AI Coach.
- Чат AI Coach с сохранением бесед и контекста спортсмена.
- Адаптивный веб-интерфейс для настольных и мобильных экранов.

Для AI Coach пользователь указывает собственный Gemini API key. Учетные данные
Garmin Connect также настраиваются отдельно в аккаунте пользователя. Секреты
шифруются перед сохранением; ключи шифрования должны храниться отдельно от базы
данных.

## Технологии

- Python, FastAPI, SQLAlchemy и Alembic
- SQLite для локальной разработки и Docker; PostgreSQL для Vercel
- HTML, CSS и JavaScript
- Garmin Connect API через `garminconnect`
- Gemini API через пакет `google-genai`

## Локальный запуск

Требуются Python 3.11 или новее и Git.

```sh
git clone https://github.com/Gena5566/sport-diary-app.git
cd sport-diary-app

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Откройте `.env` и задайте `SECRET_KEY`, `GEMINI_CREDENTIALS_KEY` и
`GARMIN_CREDENTIALS_KEY`. Сгенерировать значения можно командами:

```sh
openssl rand -hex 32
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Для `GEMINI_CREDENTIALS_KEY` и `GARMIN_CREDENTIALS_KEY` используйте разные
Fernet-ключи. Не публикуйте `.env` и не меняйте ключи шифрования после
сохранения пользовательских учетных данных без предварительной миграции этих
данных.

Примените миграции и запустите приложение:

```sh
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
```

Откройте <http://127.0.0.1:8000>. Локально приложение использует SQLite
(`./sql_app.db`), если не задан `DATABASE_URL`. API доступно по префиксу
`/api/v1`; интерактивная документация — <http://127.0.0.1:8000/docs>.

## Запуск через Docker Compose

Docker и Docker Compose требуются для контейнерного запуска. Инструкции по
первому запуску, постоянному хранению данных и резервному копированию описаны
в [руководстве Docker](./docs/docker.md).

Краткий запуск:

```sh
cp .env.example .env
docker volume create sport_diary_data
docker compose up --build -d
```

После запуска откройте <http://127.0.0.1:8000>. База данных и файлы токенов
Garmin хранятся в постоянном Docker volume.

## Тесты

Python-тесты запускаются через `pytest`:

```sh
pytest
```

Для тестов JavaScript установите Node.js и зависимости из `package-lock.json`,
затем запустите:

```sh
npm ci
node --test tests/test_static_app.mjs
```

## Развертывание

Подробные шаги для Vercel, требования к PostgreSQL, переменным окружения и
миграциям находятся в [руководстве по Vercel](./docs/vercel.md).

Важно учитывать особенности платформы:

- Для Vercel необходима постоянная PostgreSQL-база; локальная SQLite-база
  автоматически туда не переносится.
- Перед первым использованием развернутого приложения примените миграции к
  целевой базе данных.
- На Vercel ручная синхронизация Garmin выполняется последовательными
  браузерными запросами. Во время синхронизации оставьте вкладку приложения
  открытой.
- Автоматическая синхронизация Garmin требует постоянно работающего сервера;
  планировщик не запускается в Vercel Functions.

## Документация

- [Развертывание на Vercel](./docs/vercel.md)
- [Docker и постоянное хранение данных](./docs/docker.md)
- [Многопользовательская работа с Garmin](./docs/garmin-multi-user.md)
- [Чат AI Coach](./docs/ai-coach-chat.md)
- [API показателей Garmin](./docs/garmin_metrics_api.md)

## Безопасность

Не добавляйте в Git `.env`, пароли Garmin, Gemini API keys, базу данных или
ключи шифрования. При обнаружении случайно опубликованного секрета отзовите
или замените его у соответствующего провайдера.
