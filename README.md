# Smart City IoT

A city of five places, from the airport to the park, sends its temperature, humidity, traffic and air quality every five seconds. This project carries those readings through MQTT, Python and Firebase to a live dashboard. Built for a university Cloud Computing course.

<p align="center">
  <img src="docs/dashboard.png" alt="Dashboard cards with the live readings of five city locations" width="860">
</p>

<p align="center">
  <img src="docs/trends.png" alt="Live charts of temperature, humidity, traffic and air quality" width="860">
</p>

<p align="center"><sub>The dashboard fed with 14 rounds of readings from the simulator in this repo.</sub></p>

## The path of one reading

```
simulator.py ──MQTT──▶ HiveMQ ──▶ FastAPI backend ──▶ Firestore            the history
                                        │
                                        └──────────▶ Realtime Database     the latest value
                                                            │
                                                            ▼
                                                        dashboard
```

Two databases, two jobs. Firestore keeps every reading, and the REST API answers from it. The Realtime Database holds only the current value of each sensor, and pushes it to the browser as soon as it changes.

## The city is fake, but not random

| Sensor | Range | How it behaves |
|---|---|---|
| Temperature | −5 to 45 °C | Follows the time of day |
| Humidity | 10 to 100 % | Falls when it gets warmer |
| Traffic | 0 to 250 vehicles/min | Rush hours in the morning and in the evening |
| Air quality | 0 to 500 AQI | Gets worse with traffic |

Each place has its own baseline, so the park is quiet and downtown is not.

## Run it

You need Python 3.11 or newer and a Firebase project with **Firestore** and **Realtime Database** turned on.

<details>
<summary><b>1. Firebase and config files</b></summary>

**Firebase project**

1. Create a new project at [console.firebase.google.com](https://console.firebase.google.com).
2. Enable **Firestore Database** → Start in test mode.
3. Enable **Realtime Database** → Start in test mode → choose a region.
4. **Project Settings → Service Accounts → Generate new private key**: save the downloaded file as `serviceAccountKey.json` in the project root.
5. Copy your Realtime Database URL (e.g. `https://YOUR_PROJECT_ID-default-rtdb.europe-west1.firebasedatabase.app`).

**Config files**

**Backend**: create `.env` in the project root:

```env
MQTT_BROKER=broker.hivemq.com
MQTT_PORT=1883
PUBLISH_INTERVAL=5
FIREBASE_SERVICE_ACCOUNT=serviceAccountKey.json
FIREBASE_DB_URL=https://YOUR_PROJECT_ID-default-rtdb.europe-west1.firebasedatabase.app
```

**Dashboard**: copy and fill in:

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

</details>

**2. Install**

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r backend/requirements.txt
pip install -r sensors/requirements.txt
```

**3. Start**, each in its own terminal:

```bash
python -m uvicorn backend.main:app --port 8000 --reload
python sensors/simulator.py
python -m http.server 3000 --directory dashboard/public
```

The dashboard is on http://localhost:3000, the API docs on http://localhost:8000/docs.

<details>
<summary><b>REST API</b></summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Service info |
| GET | `/health` | Health check |
| GET | `/sensors` | List all locations and sensor types |
| GET | `/sensors/readings` | Recent readings: query params: `location`, `sensor_type`, `limit` |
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

</details>

<details>
<summary><b>Firebase data model</b></summary>

**Firestore**: `sensor_readings` collection (historical log):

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

**Realtime Database**: `live_sensors` tree (latest values):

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

</details>

<details>
<summary><b>Put the dashboard on Firebase Hosting</b></summary>

```bash
npm install -g firebase-tools
firebase login
firebase deploy --only hosting
```

</details>
