# Fuel Route Optimizer API

Django REST API that plans a US driving route and suggests **cost-effective fuel stops** using the assessment truck-stop price CSV.

## Stack

- **Django 5.2** + **Django REST Framework**
- **SQLite**
- **OSRM** (free routing — ideally **1 call** per request)
- **drf-spectacular** Swagger UI at `/api/docs/`
- Route response caching (in-memory)
- Pre-geocoded station coordinates fixture for fast setup
- Optional **Docker** / docker-compose

---

## Option A — Local setup (venv)

Use this if you want to run the API on your machine with Python.

### 1. Clone and enter the project

```bash
git clone https://github.com/NitinV84/fuel-route-optimizer-api.git
cd fuel-route-optimizer-api
```

### 2. Create and activate a virtualenv

```bash
python3 -m venv venv
source venv/bin/activate          # macOS / Linux
# .venv\Scripts\activate           # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
cp .env.example .env
```

Edit `.env` only if you need to change defaults (optional for local demo).

### 5. Prepare the database and fuel data

```bash
python manage.py migrate
python manage.py load_stations
python manage.py load_station_coordinates
```

What these do:

| Command | Purpose |
|---------|---------|
| `migrate` | Create DB tables |
| `load_stations` | Import prices from `data/fuel-prices.csv` |
| `load_station_coordinates` | Apply lat/lng from `data/stations_coordinates.json` (~6.6k stations) |

> You do **not** need `geocode_stations` for a normal demo. Coordinates are already in the repo fixture.

### 6. Start the server

```bash
python manage.py runserver
```

### 7. Verify

| What | URL |
|------|-----|
| Health | http://127.0.0.1:8000/api/health/ |
| Swagger | http://127.0.0.1:8000/api/docs/ |
| Route API | `POST` http://127.0.0.1:8000/api/route/ |

Health should show `"geocoded_stations":` around **6614**. If it is `0`, re-run step 5.

### 8. Example request (Postman / curl) — 1 external OSRM call

```json
{
  "start": {"lat": 41.8781, "lng": -87.6298},
  "finish": {"lat": 32.7767, "lng": -96.7970}
}
```

```bash
curl -X POST http://127.0.0.1:8000/api/route/ \
  -H "Content-Type: application/json" \
  -d '{"start":{"lat":41.8781,"lng":-87.6298},"finish":{"lat":32.7767,"lng":-96.7970}}'
```

### 9. Run tests (optional)

```bash
python manage.py test routing.tests
```

---

## Option B — Docker Compose

Use this if you prefer one command and do not want to manage a local venv.

### Prerequisites

- Docker Desktop (or Docker Engine + Compose plugin)

### 1. Clone and enter the project

```bash
git clone https://github.com/NitinV84/fuel-route-optimizer-api.git
cd fuel-route-optimizer-api
```

### 2. Build and start

```bash
docker compose up --build
```

On first start the container automatically runs:

1. `migrate`
2. `load_stations`
3. `load_station_coordinates`
4. `runserver` on port **8000**

You do **not** need to run those commands manually when using Docker.

### 3. Verify

| What | URL |
|------|-----|
| Health | http://127.0.0.1:8000/api/health/ |
| Swagger | http://127.0.0.1:8000/api/docs/ |
| Route API | `POST` http://127.0.0.1:8000/api/route/ |

### 4. Stop

```bash
# Ctrl+C in the terminal, or:
docker compose down
```

### 5. Rebuild after code changes

```bash
docker compose up --build
```

---

## Which option should I use?

| | Local venv | Docker Compose |
|--|------------|----------------|
| Best for | Development, debugging, Loom | Quick reviewer / one-command run |
| Needs Python installed | Yes (3.12+ recommended) | No (only Docker) |
| Manual data load | Yes (step 5) | No (automatic) |

---

## Geocoding notes (optional advanced)

| Method | Command | When to use |
|--------|---------|-------------|
| **Recommended** | `load_station_coordinates` | Normal setup (already committed fixture) |
| Regenerate fixture | `geocode_from_cities` | Only if rebuilding coords from `data/us_cities.csv` |
| Street-level (slow) | `geocode_stations` | Optional Nominatim refinement (~1 req/sec) |

City centroids are approximate; route corridor defaults to **20 miles**.

Unmatched stations (~124) have no coordinates and are skipped. Prefer major US city-to-city routes for demos.

---

## Caching

Identical start/finish (rounded lat/lng) responses are cached in memory (`ROUTE_CACHE_TTL_SECONDS`, default 1 hour).  
Response `meta.cache_hit` is `true` on cache hits — no extra OSRM call.

Disable with:

```env
ROUTE_CACHE_ENABLED=false
```

---

## Validation & errors

| Status | When |
|--------|------|
| `400` | Invalid input, non-USA coords, same start/finish, geocode miss |
| `422` | Route OK but fuel stops cannot be planned |
| `502` | OSRM failed |
| `503` | No geocoded stations loaded — run `load_station_coordinates` |
| `500` | Unexpected error |

---

## Assumptions

- Vehicle starts with a **full tank**
- Max range **500 miles**, **10 mpg**
- `total_fuel_cost` = money **spent at fuel stops** (not imputed cost of the starting tank)
- Greedy cheapest-in-reach, fill-to-full strategy
- Prefer **lat/lng** inputs so the live request makes **1** OSRM call (addresses can use up to 3 external calls)
- Route map in the response uses a **simplified GeoJSON** (default max ~200 points) plus `map_url`; full OSRM polyline is used only internally for fuel-stop matching
