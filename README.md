# Fuel Route Optimizer API

Django REST API that plans a US driving route and suggests **cost-effective fuel stops** using the assessment truck-stop price CSV.

## Stack

- **Django 5.2** + **Django REST Framework**
- **SQLite** (simple for the assessment)
- **OSRM** (free routing — ideally **1 call** per request)
- **Nominatim** (optional start/finish address geocoding; prefer lat/lng to stay at 1 external call)
- Fuel prices from `data/fuel-prices.csv`