# Docker

## First start

Docker and the Docker Compose plugin are required.

1. If `.env` does not already exist, copy `.env.example` to `.env`. Do not
   overwrite an existing `.env`; keep its current secrets.
2. You may set `SECRET_KEY` and separate Fernet keys for
   `GEMINI_CREDENTIALS_KEY` and `GARMIN_CREDENTIALS_KEY`. If a key is blank or
   missing (for example, when starting the image directly from Docker
   Desktop), the container generates a cryptographically random key and
   persists it with mode `0600` in the `/data` volume.

   To generate keys explicitly:

   ```sh
   openssl rand -hex 32
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

4. Create the persistent volume (first install only) and start the app:

   ```sh
   docker volume create sport_diary_data
   docker compose up --build -d
   docker compose logs -f app
   ```

Open <http://127.0.0.1:8000/>. The app applies Alembic migrations before
starting Uvicorn. The health check is available in `docker compose ps`.

The SQLite database is stored in the `sport_diary_data` named volume at
`/data/sql_app.db`, so it survives container replacement. To stop the app
without deleting its data, run `docker compose down`. The volume is external to
Compose and is not deleted by `docker compose down -v`. Remove it manually with
`docker volume rm sport_diary_data` only when intentionally deleting the database.
Garmin Connect token files are also persisted in this volume under
`/data/.secrets/garmin`.

## Existing local database

The Compose setup starts with a new named volume; it does not overwrite or
automatically import the local `sql_app.db`. Back up the local database before
migrating it, then copy it into the named volume before the first container
start:

```sh
docker run --rm \
  -v sport_diary_data:/data \
  -v "$PWD:/source:ro" \
  alpine \
  cp /source/sql_app.db /data/sql_app.db
docker compose up --build -d
```

The Compose file uses the explicit volume name `sport_diary_data`. The
container applies pending migrations at startup; keep an independent backup
before migrating a production database.

## Operations

```sh
docker compose logs -f app
docker compose ps
docker compose down
```

The container runs as an unprivileged user. Secrets are provided through the
ignored `.env` file and are not copied into the image or build context. Generated
secrets live in the `/data` volume. Back up the volume and any supplied
encryption keys together: losing or changing an encryption key makes
previously stored provider credentials unreadable.

When starting the image using Docker Desktop's **Run** action instead of
Compose, attach the existing `sport_diary_data` volume at `/data`. Otherwise,
Docker may create an anonymous volume; generated keys and database data then
will not be available if that volume is removed or replaced.

For production behind HTTPS, set `COOKIE_SECURE=true` and terminate TLS at a
trusted reverse proxy. Do not expose the app directly to the public internet
without HTTPS and appropriate network controls.
