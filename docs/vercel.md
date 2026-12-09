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
  not run continuously. Manual sync remains available. Configured per-user
  schedules will not run automatically until a durable scheduled worker is
  added.
- Garmin token files use the Function's temporary directory on Vercel. They
  may disappear when an instance is recycled, so Garmin may need to
  reauthenticate. Do not rely on local files for persistent state.
- Python Functions can take longer than a short web request. If manual Garmin
  sync regularly exceeds your plan's Function execution limit, use a persistent
  worker host for sync jobs.
- Keep secrets in Vercel Environment Variables, not in GitHub or `.env.example`.

For applications that need reliable automatic Garmin synchronization and
persistent token files, deploy the worker on a persistent host alongside the
Vercel frontend/API, or use an external durable token store and scheduled job.
