#!/bin/sh
set -e

# Persist SQLite on a mounted volume if present
if [ -d /app/data_db ]; then
  export DJANGO_DB_PATH=/app/data_db/db.sqlite3
fi

python manage.py migrate --noinput
python manage.py load_stations
python manage.py load_station_coordinates
python manage.py collectstatic --noinput

exec python manage.py runserver 0.0.0.0:8000
