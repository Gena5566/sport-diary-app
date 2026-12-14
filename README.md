# Sport Diary

Sport Diary is a web application for keeping a workout diary and tracking
athletic performance. It brings manual workouts, Garmin Connect data, and
personalized AI Coach insights together in one place.

![Sport Diary home page showing the activity diary and quick actions](./static/images/sport-diary-preview.png)

## Features

- User registration and sign-in, with workouts and connected services kept
  separate for each account.
- An activity calendar and workout diary for viewing and editing workouts,
  including exercises and sets.
- Garmin Connect integration to import workouts, health and sleep metrics, and
  run manual synchronization.
- Automatic Garmin synchronization settings for deployments on continuously
  running servers.
- An athlete profile, observations, and workout analysis with AI Coach.
- AI Coach chat with saved conversations and athlete context.
- A responsive interface for desktop and mobile screens.
- English (default), Russian, and Ukrainian interface languages. The selected
  language is saved to the account and can be set during registration or in
  profile settings.

Users provide their own Gemini API key for AI Coach. Garmin Connect credentials
are also configured individually for each account. Secrets are encrypted before
being stored; encryption keys must be kept separate from the database.

## Technology

- Python, FastAPI, SQLAlchemy, and Alembic
- SQLite for local development and Docker; PostgreSQL for Vercel
- HTML, CSS, and JavaScript
- Garmin Connect API via `garminconnect`
- Gemini API via `google-genai`

## Local development

Python 3.11 or newer and Git are required.

```sh
git clone https://github.com/Gena5566/sport-diary-app.git
cd sport-diary-app

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and set `SECRET_KEY`, `GEMINI_CREDENTIALS_KEY`, and
`GARMIN_CREDENTIALS_KEY`. Generate values with:

```sh
openssl rand -hex 32
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Use separate Fernet keys for `GEMINI_CREDENTIALS_KEY` and
`GARMIN_CREDENTIALS_KEY`. Do not publish `.env` or change encryption keys after
user credentials have been saved unless you first migrate the encrypted data.

Apply database migrations and start the application:

```sh
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. Locally, the application uses SQLite
(`./sql_app.db`) unless `DATABASE_URL` is set. The API is available under
`/api/v1`; interactive API documentation is at
<http://127.0.0.1:8000/docs>.

## Docker Compose

Docker and Docker Compose are required. For first-time setup, persistent
storage, and backup guidance, see the [Docker guide](./docs/docker.md).

Quick start:

```sh
cp .env.example .env
docker volume create sport_diary_data
docker compose up --build -d
```

Then open <http://127.0.0.1:8000>. The database and Garmin token files are
stored in a persistent Docker volume.

## Tests

Run the Python tests with `pytest`:

```sh
pytest
```

For JavaScript tests, install Node.js and the dependencies in
`package-lock.json`, then run:

```sh
npm ci
node --test tests/test_i18n.mjs tests/test_static_app.mjs tests/test_activity_ui.mjs
```

## Deployment

For Vercel deployment instructions, PostgreSQL requirements, environment
variables, and migrations, see the [Vercel guide](./docs/vercel.md).

Keep these platform details in mind:

- Vercel requires a persistent PostgreSQL database. The local SQLite database
  is not imported automatically.
- Apply migrations to the target database before using a new deployment.
- On Vercel, manual Garmin synchronization runs through sequential
  browser-triggered requests. Keep the application tab open while it runs.
- Automatic Garmin synchronization requires a continuously running server;
  the scheduler does not run in Vercel Functions.

## Documentation

- [Vercel deployment](./docs/vercel.md)
- [Docker and persistent storage](./docs/docker.md)
- [Multi-user Garmin integration](./docs/garmin-multi-user.md)
- [AI Coach chat](./docs/ai-coach-chat.md)
- [Garmin metrics API](./docs/garmin_metrics_api.md)

## Security

Do not commit `.env`, Garmin passwords, Gemini API keys, database files, or
encryption keys to Git. If a secret is accidentally published, revoke or
replace it with the relevant provider.
