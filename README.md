# Smart City IoT — Cloud Computing Project

Real-time IoT data pipeline: simulated city sensors → MQTT → Python backend → Firebase → live dashboard.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                         SMART CITY IOT SYSTEM                        │
└──────────────────────────────────────────────────────────────────────┘

  ┌─────────────────┐        MQTT (pub)        ┌───────────────────┐
  │  Sensor          │ ──────────────────────► │   MQTT Broker     │
  │  Simulator       │   smartcity/sensors/#   │ broker.hivemq.com │
  │  (Python)        │                         │  (public, free)   │
  │                  │                         └────────┬──────────┘
  │  5 locations:    │                                  │ MQTT (sub)
  │  • downtown      │                                  ▼
  │  • airport       │                         ┌───────────────────┐
  │  • university    │        REST API          │  FastAPI Backend  │
  │  • hospital      │ ◄──────────────────────  │  (Python)         │
  │  • park          │   /sensors/readings      │                   │
  │                  │   /analytics/summary     │  • MQTT subscriber│
  │  4 sensor types: │                          │  • Firestore write│
  │  • temperature   │                          │  • Realtime DB    │
  │  • humidity      │                          │    write (live)   │
  │  • traffic       │                          └────────┬──────────┘
  │  • air quality   │                                   │
  └──────────────────┘                                   │ Firebase Admin SDK
                                                         ▼
                                              ┌─────────────────────┐
                                              │      Firebase        │
                                              │                      │
                                              │  Firestore           │
                                              │  └ sensor_readings   │
                                              │    (historical log)  │
                                              │                      │
                                              │  Realtime Database   │
                                              │  └ live_sensors/…    │
                                              │    (current values)  │
                                              └────────┬────────────┘
                                                       │ Firebase Web SDK
                                                       │ (real-time listener)
                                                       ▼
                                              ┌─────────────────────┐
                                              │  Dashboard (HTML/JS) │
                                              │  Firebase Hosting    │
                                              │                      │
                                              │  • KPI cards         │
                                              │  • Location cards    │
                                              │  • Live Chart.js     │
                                              │    trend charts      │
                                              └─────────────────────┘
```

### Data flow

1. `sensors/simulator.py` generates realistic sensor readings every 5 s and publishes them to `smartcity/sensors/{location}/{sensor_type}` on HiveMQ's public broker.
2. `backend/mqtt_subscriber.py` subscribes to `smartcity/sensors/#`, validates each message, then calls `firebase_client.py`.
3. `firebase_client.py` writes to two Firebase products:
   - **Firestore** — append-only historical log (`sensor_readings` collection).
   - **Realtime Database** — overwritten "last known value" at `live_sensors/{location}/{sensor_type}`.
4. The FastAPI REST API (`backend/main.py`) queries Firestore for historical data.
5. The dashboard (`dashboard/public/`) uses the Firebase JS SDK to listen to Realtime Database changes and updates charts/cards instantly — no polling.

---

## Project structure

```
smart-city-iot-firebase/
├── sensors/
│   ├── simulator.py          # MQTT sensor publisher
│   └── requirements.txt
├── backend/
│   ├── __init__.py
│   ├── main.py               # FastAPI app + lifespan startup
│   ├── mqtt_subscriber.py    # MQTT → Firebase bridge
│   ├── firebase_client.py    # Firestore + Realtime DB helpers
│   ├── models.py             # Pydantic response models
│   └── requirements.txt
├── dashboard/
│   └── public/
│       ├── index.html        # Dashboard shell
│       ├── app.js            # Firebase listener + Chart.js
│       ├── style.css         # Dark theme UI
│       └── firebase-config.example.js
├── firebase.json             # Firebase Hosting config
├── .firebaserc.example
├── .env.example
└── .gitignore
```

---

## Prerequisites

| Tool | Version | Install |
|------|---------|---------|
| Python | ≥ 3.11 | python.org |
| Node.js | ≥ 18 | nodejs.org |
| Firebase CLI | latest | `npm install -g firebase-tools` |
| Firebase project | — | console.firebase.google.com |

---

## Setup

### 1 — Firebase project

1. Go to [console.firebase.google.com](https://console.firebase.google.com) → **Add project**.
2. Enable **Firestore Database** (Start in test mode for development).
3. Enable **Realtime Database** (Start in test mode).
4. Go to **Project Settings → Service Accounts → Generate new private key** → save as `serviceAccountKey.json` in the project root.
5. Copy your Realtime Database URL (format: `https://YOUR_PROJECT_ID-default-rtdb.firebaseio.com`).

### 2 — Environment variables

```bash
cp .env.example .env
```

Edit `.env`:

```
FIREBASE_SERVICE_ACCOUNT=serviceAccountKey.json
FIREBASE_DB_URL=https://YOUR_PROJECT_ID-default-rtdb.firebaseio.com
```

### 3 — Python virtual environment

```bash
# Create and activate venv (do once)
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

# Install backend deps
pip install -r backend/requirements.txt

# Install sensor deps
pip install -r sensors/requirements.txt
```

### 4 — Dashboard Firebase config

```bash
cp dashboard/public/firebase-config.example.js dashboard/public/firebase-config.js
```

Edit `firebase-config.js` with your Firebase web app config (found in **Project Settings → General → Your apps → SDK setup**).

---

## Running locally

Open **three terminals** (all with `.venv` activated):

**Terminal 1 — Backend API + MQTT subscriber**
```bash
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 — Sensor simulator**
```bash
python sensors/simulator.py
```

**Terminal 3 — Dashboard (optional local preview)**
```bash
# Serve the dashboard locally (Node's http-server or Python)
cd dashboard/public
python -m http.server 3000
# Then open http://localhost:3000
```

You should see sensor data flowing in the terminal and the dashboard updating in real time.

---

## REST API

Base URL: `http://localhost:8000`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Service health |
| GET | `/sensors` | List locations and sensor types |
| GET | `/sensors/readings` | All readings (query: `location`, `sensor_type`, `limit`) |
| GET | `/sensors/{location}` | Readings for one location |
| GET | `/analytics/summary` | Avg / min / max per sensor type |

**Examples**

```bash
# All readings for downtown
curl "http://localhost:8000/sensors/downtown"

# Last 20 temperature readings
curl "http://localhost:8000/sensors/readings?sensor_type=temperature&limit=20"

# City-wide analytics
curl "http://localhost:8000/analytics/summary"
```

Interactive docs: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## Deploy dashboard to Firebase Hosting

```bash
# Login and init (first time only)
firebase login
cp .firebaserc.example .firebaserc
# Edit .firebaserc → replace YOUR_FIREBASE_PROJECT_ID

# Deploy
firebase deploy --only hosting
```

The CLI prints a public URL like `https://YOUR_PROJECT_ID.web.app`.

---

## Firestore data model

```
sensor_readings/          ← collection
  {auto-id}/              ← document
    location:    "downtown"
    sensor_type: "temperature"
    value:       24.7
    unit:        "°C"
    timestamp:   <ServerTimestamp>
    category:    "Good"   ← only for air_quality
```

## Realtime Database structure

```json
{
  "live_sensors": {
    "downtown": {
      "temperature": { "value": 24.7, "unit": "°C", "timestamp": "..." },
      "humidity":    { "value": 61.2, "unit": "%",  "timestamp": "..." },
      "traffic":     { "value": 87,   "unit": "vehicles/min", "timestamp": "..." },
      "air_quality": { "value": 93,   "unit": "AQI", "category": "Moderate", "timestamp": "..." }
    },
    "airport": { ... },
    ...
  }
}
```

---

## Sensor simulation details

| Sensor | Range | Behaviour |
|--------|-------|-----------|
| Temperature | −5 to 45 °C | Diurnal cycle: warmest at 14:00, coolest at 04:00 |
| Humidity | 10 – 100 % | Inversely correlated with temperature |
| Traffic | 0 – 250 veh/min | Morning rush 08:00, evening rush 17:30 |
| Air Quality (AQI) | 0 – 500 | Rises with traffic (combustion emissions) |

Categories: Good (0-50) · Moderate (51-100) · Unhealthy for Sensitive (101-150) · Unhealthy (151-200) · Hazardous (201+)
