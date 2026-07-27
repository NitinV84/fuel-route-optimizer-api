# Fuel Route Optimizer API

Django REST API that plans a US driving route and suggests **cost-effective fuel stops** using the assessment truck-stop price CSV.

## Stack

- **Django 5.2** + **Django REST Framework**
- **SQLite** (simple for the assessment)
- **OSRM** (free routing — ideally **1 call** per request)
- **Nominatim** (optional start/finish address geocoding; prefer lat/lng to stay at 1 external call)
- Fuel prices from `data/fuel-prices.csv`

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

python manage.py migrate
python manage.py load_stations
python manage.py geocode_stations --limit 50   # smoke test
# python manage.py geocode_stations            # full run (slow)
```

## Run

```bash
python manage.py runserver
```

- Health: `GET /api/health/`
- Route: `POST /api/route/`

### Postman example (1 external call)

```json
{
  "start": {"lat": 41.8781, "lng": -87.6298},
  "finish": {"lat": 32.7767, "lng": -96.7970}
}
```

## Tests

```bash
python manage.py test routing.tests
```

## Assumptions

- Vehicle starts with a **full tank**
- Max range **500 miles**, economy **10 mpg**
- Greedy **cheapest-in-reach, fill-to-full** fuel strategy
- Only geocoded stations within ~10 miles of the route corridor are considered
