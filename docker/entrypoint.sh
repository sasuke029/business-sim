#!/bin/sh
# Wait for the database, then (for the API only) apply migrations and load the agents.
set -e
python - <<'PY'
import sys, time
from sqlalchemy import create_engine, text
from src.api.settings import get_settings
url = get_settings().database_url
error = None
for attempt in range(60):
    try:
        with create_engine(url).connect() as c:
            c.execute(text("select 1"))
        break
    except Exception as e:
        error = str(e).splitlines()[0]
        if "password authentication failed" in error:
            sys.exit("The database rejected the password. Postgres keeps the password it was first created with, "
                     "so if POSTGRES_PASSWORD changed since then, either set it back or start a fresh database "
                     "with 'docker compose down -v' (this deletes saved businesses and results).")
        print(f"waiting for the database: {error}", flush=True)
        time.sleep(2)
else:
    sys.exit(f"The database could not be reached after 2 minutes: {error}")
PY
if [ "${BIZSIM_MIGRATE:-0}" = "1" ]; then
  alembic upgrade head
  python -m src.api.seed
fi
exec "$@"
