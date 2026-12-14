# Deploying on Vercel

Vercel detects the root `main.py` as the FastAPI entrypoint. It imports the
same application as `uvicorn app.main:app`, including the API routes and the
static frontend.

## Required services and settings

This application needs a persistent PostgreSQL database. SQLite files and
function-local files are not durable across Vercel Function instances.
Provision a PostgreSQL database and add these environment variables in the
Vercel project settings for Production (and Preview only if a separate
database is configured):

- `DATABASE_URL`: PostgreSQL connection URL. URLs beginning with `postgres://`
  or `postgresql://` are normalized to the `psycopg` driver automatically.
- `SECRET_KEY`: a long, random signing key. Keep it stable between deployments.
- `GEMINI_CREDENTIALS_KEY`: a Fernet key used to encrypt saved Gemini API keys.
- `GARMIN_CREDENTIALS_KEY`: a Fernet key used to encrypt saved Garmin passwords.
- `COOKIE_SECURE=true`: enables secure authentication cookies over HTTPS.

Generate keys locally without sharing them:

```sh
openssl rand -hex 32
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Generate a separate Fernet key for each credentials key. Do not rotate either
key without first migrating the encrypted credentials; otherwise saved provider
credentials cannot be decrypted.

## First deployment

1. Import the GitHub repository into Vercel. Use the repository root as the
   Root Directory; Vercel detects the Python runtime from `requirements.txt`
   and uses Python 3.12 from `.python-version`.
2. Provision PostgreSQL and configure the required environment variables.
3. Before using the deployed app, run the Alembic migrations against that
   database from a trusted local environment:

   ```sh
   DATABASE_URL='postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE' \
     .venv/bin/alembic upgrade head
   ```

   Replace the example URL locally; do not commit it or paste it into chat.
   The command requires the project dependencies to be installed in `.venv`.
4. Deploy the project. Verify `/api` responds and register a test account.

Vercel deploys an empty database; it does not import the local Docker/SQLite
database. Back up and migrate existing user data separately before directing
users to the deployment.

## Runtime differences

- The in-process Garmin scheduler is disabled on Vercel because Functions do
- Garmin credentials must be saved in the signed-in user's Garmin settings in
  the app. Vercel environment variables do not configure a user's Garmin
  account.
- On Vercel, manual Garmin sync is stored as a job in PostgreSQL and processed
  as small, sequential browser-triggered requests. Keep the app tab open while
  it runs. If interrupted, the saved job can continue when the user starts sync
  again. The initial activity history and daily metrics are split into bounded
  batches to stay within the Function execution limit.
- Garmin authentication tokens are encrypted with `GARMIN_CREDENTIALS_KEY`
  and stored on the user's `garmin_connections` row. Temporary files are only
  used while a single Function invocation is running.
- The in-process Garmin scheduler is disabled on Vercel because Functions do
  not run continuously. Configured per-user automatic schedules therefore do
  not run there.
- Keep secrets in Vercel Environment Variables, not in GitHub or `.env.example`.

Before deploying this change, apply the new Alembic migration to Neon from a
trusted local environment. It creates the persistent job table and encrypted
Garmin-token column. Do not run `alembic upgrade head` from a Vercel Function.

Later deployments that add database migrations must also apply
`.venv/bin/alembic upgrade head` to the configured PostgreSQL database before
the new application code is used. The preferred-language migration adds the
`users.preferred_language` column; existing accounts default to English.

Automatic Garmin schedules still require a persistent worker host; the
browser-triggered batch flow only runs when a user starts or resumes a manual
sync. For the persistent-host setup, see [docs/docker.md](./docker.md).
