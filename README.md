# Spotter — Weather-Aware Truck Routing

A full-stack React + Django application that compares 3 truck routes using ETA-based weather sampling, load-weight risk escalation rules, and a 0–48 hour corridor weather heatmap.

## Live Demo
- **Frontend:** <your-vercel-url>
- **Backend API:** <your-render-url>/api/plan-route/
- **Loom Walkthrough:** <your-loom-url>

## Tech Stack (Zero API Keys Required)
- **Backend:** Django, Django REST Framework, Gunicorn
- **Frontend:** React, Vite, Tailwind CSS, MapLibre GL JS
- **External APIs:** Nominatim (geocoding), OSRM (routing), Open-Meteo (batched hourly weather)

## Key Engineering Decisions
1. **3-Route Guarantee:** Uses OSRM alternatives with a deterministic perpendicular-midpoint detour fallback when fewer than 3 routes are returned.
2. **Batched Weather Calls:** Samples checkpoints every 10/25/50 miles using exact checkpoint ETAs, then fetches all checkpoints in a single batched Open-Meteo request (avoiding N+1 latency).
3. **Load-Aware Risk Engine:** Pure, unit-tested Python module (`routing/services/risk_engine.py`) enforcing all wind, rain, snow, and load-weight escalation rules (`>30,000 lb` and `>40,000 lb`), ranking routes by:
   `No Travel miles → Severe miles → High miles → Average Risk → Travel Time`.
4. **60fps 0–48h Heatmap:** Pre-fetches a single aspect-ratio-matched corridor grid (~48 points × 49 hours) and renders it on the GPU via MapLibre GL JS—zero network calls while scrubbing the slider.

## Local Setup

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py test routing
python manage.py runserver

# Spotter — Weather-Aware Truck Routing

A full-stack React + Django application that compares 3 truck routes using ETA-based weather sampling, load-weight risk escalation rules, and a 0–48 hour corridor weather heatmap.

## Live Demo
- **Frontend:** https://truck-routing-app-ashy.vercel.app/
- **Backend API:** https://truck-routing-app-ew2u.onrender.com/api/plan-route/
- **Loom Walkthrough:** https://www.loom.com/share/34418b65064e43528ae4c78b53c93881

## Tech Stack (Zero API Keys Required)
- **Backend:** Django, Django REST Framework, Gunicorn
- **Frontend:** React, Vite, Tailwind CSS, MapLibre GL JS
- **External APIs:** Nominatim (geocoding), OSRM (routing), Open-Meteo (batched hourly weather)

## Key Engineering Decisions
1. **3-Route Guarantee:** Uses OSRM alternatives with a deterministic perpendicular-midpoint detour fallback when fewer than 3 routes are returned.
2. **Batched Weather Calls:** Samples checkpoints every 10/25/50 miles using exact checkpoint ETAs, then fetches all checkpoints in a single batched Open-Meteo request (avoiding N+1 latency).
3. **Load-Aware Risk Engine:** Pure, unit-tested Python module (`routing/services/risk_engine.py`) enforcing all wind, rain, snow, and load-weight escalation rules (`>30,000 lb` and `>40,000 lb`), ranking routes by:
   `No Travel miles → Severe miles → High miles → Average Risk → Travel Time`.
4. **60fps 0–48h Heatmap:** Pre-fetches a single aspect-ratio-matched corridor grid (~48 points × 49 hours) and renders it on the GPU via MapLibre GL JS—zero network calls while scrubbing the slider.

## Local Setup

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py test routing
python manage.py runserver