# Garmin credentials and multi-user sync

Set `GARMIN_CREDENTIALS_KEY` in the server environment before configuring user
accounts. Generate a Fernet key with:

```sh
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep the key stable and back it up securely. Changing or losing it makes
previously stored Garmin credentials unreadable. Do not use the former global
`GARMIN_EMAIL`, `GARMIN_PASSWORD`, or `GARMINTOKENS` settings.

Set `GEMINI_CREDENTIALS_KEY` separately for Gemini credentials. Generate it
with the same Fernet command above, but use a different key from
`GARMIN_CREDENTIALS_KEY`. Keep both encryption keys stable and outside the
database. The application does not use the global `GEMINI_API_KEY` fallback.

In production, serve both the application and API over HTTPS. Configure the
trusted TLS-terminating proxy to forward the original HTTPS scheme to the ASGI
server, and set `COOKIE_SECURE=true` so authentication cookies are HTTPS-only.
The browser blocks credential changes over non-HTTPS connections except on
localhost, and the API rejects credential mutations when the request scheme is
not HTTPS.

Authenticated users manage Gemini keys through
`/api/v1/user-credentials/gemini` (GET status, POST replacement, DELETE key).
The browser sends the key only on POST with the session's `X-CSRF-Token`.
Responses contain only whether a key is configured, never the secret value.

An authenticated client saves each user's Garmin login with
`POST /api/v1/garmin/credentials`, sending `email` and `password` in JSON and
the session's `X-CSRF-Token` header. The API encrypts credentials before
storing them in that user's Garmin connection record. Credentials are never
included in API responses. Garmin Connect tokens are stored separately under
`.secrets/garmin/user-{id}/` with restricted directory/file permissions. The
profile's Connections tab shows only configured/connection state; replacing or
deleting Garmin credentials also clears that user's local token files.

Manual syncs are restricted to the logged-in user. The scheduled job at
06:00 and 18:00 Europe/Kyiv synchronizes each user who has saved Garmin
credentials.
