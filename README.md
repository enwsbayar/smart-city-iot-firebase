# Smart City IoT — Firebase Cloud Platform

A real-time IoT data pipeline built for a university Cloud Computing course.  
Simulated city sensors publish data over MQTT, a Python backend ingests it into Firebase, and a live dashboard visualises everything.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        SMART CITY IoT SYSTEM                        │
└─────────────────────────────────────────────────────────────────────┘

   sensors/simulator.py
   ┌───────────────────┐   MQTT publish        ┌──────────────────┐
   │  Sensor Simulator │ ─────────────────────►│   MQTT Broker    │
   │                   │  smartcity/sensors/#  │  broker.hivemq   │
   │  5 locations:     │                       │  .com  (free)    │
   │  · downtown       │                       └────────┬─────────┘
   │  · airport        │                                │ MQTT subscribe
   │  · university     │                                ▼
   │  · hospital       │                       ┌──────────────────┐
   │  · park           │   REST API            │  FastAPI Backend │
   │                   │◄──────────────────────│                  │
   │  4 sensor types:  │  GET /sensors         │  · MQTT listener │
   │  · temperature    │  GET /analytics       │  · Firestore     │
   │  · humidity       │                       │    writes        │
   │  · traffic        │                       │  · Realtime DB   │
   │  · air quality    │                       │    writes        │
   └───────────────────┘                       └────────┬─────────┘
                                                        │ Firebase Admin SDK
                                                        ▼
                                             ┌────────────────────┐
                                             │      Firebase      │
                                             │                    │
                                             │  Firestore DB      │
                                             │  └ sensor_readings │
                                             │    (history log)   │
                                             │                    │
                                             │  Realtime Database │
                                             │  └ live_sensors/…  │
                                             │    (current state) │
                                             └────────┬───────────┘
                                                      │ Firebase JS SDK
                                                      │ (real-time listener)
                                                      ▼
                                             ┌────────────────────┐
                                             │  Dashboard         │
                                             │  Firebase Hosting  │
                                             │                    │
                                             │  · KPI averages    │
                                             │  · Location cards  │
                                             │  · Chart.js trends │
                                             └────────────────────┘
```

### Data flow (step by step)

| Step | What happens |
|------|-------------|
| 1 | `simulator.py` generates realistic sensor readings every 5 s (temperature, humidity, traffic, AQI) and publishes them to HiveMQ over MQTT |
| 2 | `mqtt_subscriber.py` (running inside the FastAPI process) subscribes to `smartcity/sensors/#` and validates every incoming message |
| 3 | `firebase_client.py` writes each reading to **Firestore** (historical log) and updates the **Realtime Database** (latest value per sensor) |
| 4 | The REST API exposes historical data from Firestore via `GET /sensors/readings` and `GET /analytics/summary` |
| 5 | The dashboard listens to the Realtime Database with the Firebase JS SDK and updates cards and Chart.js charts instantly |

---

## Project structure

```
smart-city-iot-firebase/
├── sensors/
│   ├── simulator.py          # MQTT sensor publisher
│   └── requirements.txt
├── backend/
│   ├── main.py               # FastAPI app — starts MQTT thread on startup
│   ├── mqtt_subscriber.py    # MQTT → Firebase bridge (daemon thread)
│   ├── firebase_client.py    # Firestore + Realtime DB helpers
│   ├── models.py             # Pydantic response models
│   └── requirements.txt
├── dashboard/
│   └── public/
│       ├── index.html        # Dashboard shell
│       ├── app.js            # Firebase listener + Chart.js charts
│       ├── style.css         # Dark-theme responsive UI
│       └── firebase-config.example.js
├── firebase.json             # Firebase Hosting config
├── .firebaserc               # Firebase project alias
└── .env                      # Environment variables (not committed)
```

---

## Prerequisites

| Tool | Install |
|------|---------|
| Python ≥ 3.11 | [python.org](https://python.org) |
| Node.js ≥ 18 | [nodejs.org](https://nodejs.org) |
| Firebase CLI | `npm install -g firebase-tools` |
| Firebase project | [console.firebase.google.com](https://console.firebase.google.com) |

---

## Setup

### 1 — Firebase project

1. Create a new project at [console.firebase.google.com](https://console.firebase.google.com).
2. Enable **Firestore Database** → Start in test mode.
3. Enable **Realtime Database** → Start in test mode → choose a region.
4. **Project Settings → Service Accounts → Generate new private key** — save the downloaded file as `serviceAccountKey.json` in the project root.
5. Copy your Realtime Database URL (e.g. `https://YOUR_PROJECT_ID-default-rtdb.europe-west1.firebasedatabase.app`).

### 2 — Environment & config files

**Backend** — create `.env` in the project root:

```env
MQTT_BROKER=broker.hivemq.com
MQTT_PORT=1883
PUBLISH_INTERVAL=5
FIREBASE_SERVICE_ACCOUNT=serviceAccountKey.json
FIREBASE_DB_URL=https://YOUR_PROJECT_ID-default-rtdb.europe-west1.firebasedatabase.app
```

**Dashboard** — copy and fill in:

```bash
cp dashboard/public/firebase-config.example.js dashboard/public/firebase-config.js
```

Paste your Firebase web app config (Project Settings → General → Your apps → SDK setup):

```js
window.FIREBASE_CONFIG = {
  apiKey:            "...",
  authDomain:        "YOUR_PROJECT_ID.firebaseapp.com",
  databaseURL:       "https://YOUR_PROJECT_ID-default-rtdb.europe-west1.firebasedatabase.app",
  projectId:         "YOUR_PROJECT_ID",
  storageBucket:     "YOUR_PROJECT_ID.firebasestorage.app",
  messagingSenderId: "...",
  appId:             "...",
};
```

### 3 — Python dependencies

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r backend/requirements.txt
pip install -r sensors/requirements.txt
```

---

## Running locally

Open **two terminals**, both with the venv activated:

```bash
# Terminal 1 — Backend API + MQTT subscriber
python -m uvicorn backend.main:app --port 8000 --reload

# Terminal 2 — Sensor simulator
python sensors/simulator.py
```

Preview the dashboard locally:

```bash
cd dashboard/public
python -m http.server 3000
# open http://localhost:3000
```

---

## REST API

Base URL: `http://localhost:8000`  
Interactive docs: `http://localhost:8000/docs`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Service info |
| GET | `/health` | Health check |
| GET | `/sensors` | List all locations and sensor types |
| GET | `/sensors/readings` | Recent readings — query params: `location`, `sensor_type`, `limit` |
| GET | `/sensors/{location}` | Readings for a specific location |
| GET | `/analytics/summary` | City-wide avg / min / max per sensor type |

**Example requests:**

```bash
# All readings for downtown
curl "http://localhost:8000/sensors/downtown"

# Last 20 temperature readings across all locations
curl "http://localhost:8000/sensors/readings?sensor_type=temperature&limit=20"

# City-wide analytics summary
curl "http://localhost:8000/analytics/summary"
```

---

## Deploy dashboard to Firebase Hosting

```bash
firebase login
firebase deploy --only hosting
# Dashboard live at https://YOUR_PROJECT_ID.web.app
```

---

## Firebase data model

**Firestore** — `sensor_readings` collection (historical log):

```
{
  location:    "downtown",
  sensor_type: "temperature",
  value:       24.7,
  unit:        "°C",
  timestamp:   <ServerTimestamp>,
  category:    "Good"            // air_quality only
}
```

**Realtime Database** — `live_sensors` tree (latest values):

```json
{
  "live_sensors": {
    "downtown": {
      "temperature": { "value": 24.7, "unit": "°C",          "timestamp": "..." },
      "humidity":    { "value": 61.2, "unit": "%",            "timestamp": "..." },
      "traffic":     { "value": 87,   "unit": "vehicles/min", "timestamp": "..." },
      "air_quality": { "value": 93,   "unit": "AQI", "category": "Moderate", "timestamp": "..." }
    }
  }
}
```

---

## Sensor simulation

| Sensor | Unit | Range | Behaviour |
|--------|------|-------|-----------|
| Temperature | °C | −5 to 45 | Diurnal cycle: peak at 14:00, trough at 04:00 |
| Humidity | % | 10 to 100 | Inversely correlated with temperature |
| Traffic | vehicles/min | 0 to 250 | Rush hours at 08:00 and 17:30 |
| Air Quality (AQI) | AQI | 0 to 500 | Rises with traffic (combustion proxy) |

AQI categories: **Good** (0–50) · **Moderate** (51–100) · **Unhealthy for Sensitive** (101–150) · **Unhealthy** (151–200) · **Hazardous** (201+)

---

## Tech stack

| Layer | Technology |
|-------|-----------|
| Sensor simulation | Python, paho-mqtt |
| Message broker | HiveMQ public broker (MQTT) |
| Backend API | Python, FastAPI, uvicorn |
| Cloud database | Firebase Firestore (history) |
| Real-time state | Firebase Realtime Database |
| Dashboard hosting | Firebase Hosting |
| Frontend charts | Chart.js |
