"""
Smart City IoT Sensor Simulator
Publishes simulated sensor data to MQTT broker.
Topics: smartcity/sensors/{location}/{sensor_type}
"""

import json
import math
import os
import random
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv()

MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.hivemq.com")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
PUBLISH_INTERVAL = float(os.getenv("PUBLISH_INTERVAL", "5"))

# Each location has baseline values for each sensor type
LOCATIONS = {
    "downtown":   {"temp": 26, "humidity": 55, "traffic": 85, "aqi": 95},
    "airport":    {"temp": 22, "humidity": 45, "traffic": 90, "aqi": 130},
    "university": {"temp": 23, "humidity": 62, "traffic": 45, "aqi": 48},
    "hospital":   {"temp": 21, "humidity": 68, "traffic": 60, "aqi": 38},
    "park":       {"temp": 20, "humidity": 72, "traffic": 18, "aqi": 22},
}


def time_factor(hour: int, peak_hour: int, width: float = 3.0) -> float:
    """Gaussian bump centered on peak_hour (wraps around midnight)."""
    diff = min(abs(hour - peak_hour), 24 - abs(hour - peak_hour))
    return math.exp(-0.5 * (diff / width) ** 2)


def generate_temperature(base: float) -> float:
    hour = datetime.now().hour
    # Warmest ~14:00, coolest ~04:00
    daily = 6 * math.sin((hour - 4) * math.pi / 12)
    noise = random.gauss(0, 0.8)
    return round(max(-5, min(45, base + daily + noise)), 1)


def generate_humidity(base: float, temp_delta: float) -> float:
    """Humidity inversely correlated with temperature."""
    noise = random.gauss(0, 2)
    value = base - temp_delta * 0.8 + noise
    return round(max(10, min(100, value)), 1)


def generate_traffic(base: float) -> float:
    hour = datetime.now().hour
    # Morning rush 08:00, evening rush 17:30
    morning = time_factor(hour, 8, 1.5)
    evening = time_factor(hour, 17, 2.0)
    rush = base * (morning * 0.5 + evening * 0.6)
    noise = random.gauss(0, 4)
    value = base * 0.3 + rush + noise
    return round(max(0, min(250, value)))


def generate_aqi(base: float, traffic: float) -> float:
    """AQI rises with traffic (combustion emissions)."""
    traffic_contribution = (traffic / 200) * 60
    noise = random.gauss(0, 5)
    value = base * 0.6 + traffic_contribution + noise
    return round(max(0, min(500, value)))


def aqi_category(aqi: float) -> str:
    if aqi <= 50:   return "Good"
    if aqi <= 100:  return "Moderate"
    if aqi <= 150:  return "Unhealthy (Sensitive)"
    if aqi <= 200:  return "Unhealthy"
    if aqi <= 300:  return "Very Unhealthy"
    return "Hazardous"


def build_readings(location: str, bases: dict) -> dict:
    temp = generate_temperature(bases["temp"])
    base_temp_delta = temp - bases["temp"]
    humidity = generate_humidity(bases["humidity"], base_temp_delta)
    traffic = generate_traffic(bases["traffic"])
    aqi = generate_aqi(bases["aqi"], traffic)

    ts = datetime.now(timezone.utc).isoformat()

    return {
        "temperature": {
            "location": location, "sensor_type": "temperature",
            "value": temp, "unit": "°C", "timestamp": ts,
        },
        "humidity": {
            "location": location, "sensor_type": "humidity",
            "value": humidity, "unit": "%", "timestamp": ts,
        },
        "traffic": {
            "location": location, "sensor_type": "traffic",
            "value": traffic, "unit": "vehicles/min", "timestamp": ts,
        },
        "air_quality": {
            "location": location, "sensor_type": "air_quality",
            "value": aqi, "unit": "AQI",
            "category": aqi_category(aqi), "timestamp": ts,
        },
    }


def publish_all(client: mqtt.Client) -> None:
    now_str = datetime.now().strftime("%H:%M:%S")
    for location, bases in LOCATIONS.items():
        readings = build_readings(location, bases)
        for sensor_type, payload in readings.items():
            topic = f"smartcity/sensors/{location}/{sensor_type}"
            client.publish(topic, json.dumps(payload), qos=1)
            print(f"[{now_str}] {topic}: {payload['value']} {payload['unit']}")


def main() -> None:
    client_id = f"simulator-{random.randint(10000, 99999)}"
    client = mqtt.Client(client_id=client_id)

    connected = {"ok": False}

    def on_connect(c, userdata, flags, rc):
        if rc == 0:
            connected["ok"] = True
            print(f"✓ Connected to MQTT broker {MQTT_BROKER}:{MQTT_PORT}")
        else:
            print(f"✗ MQTT connect failed (rc={rc})")

    def on_disconnect(c, userdata, rc):
        connected["ok"] = False
        if rc != 0:
            print(f"! Disconnected (rc={rc})")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect

    print(f"Connecting to {MQTT_BROKER}:{MQTT_PORT} ...")
    client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    client.loop_start()

    # Wait up to 10 s for connection
    for _ in range(20):
        if connected["ok"]:
            break
        time.sleep(0.5)
    else:
        print("Could not connect to broker. Exiting.")
        return

    print(f"Publishing sensor data every {PUBLISH_INTERVAL}s  (Ctrl+C to stop)\n")
    try:
        while True:
            publish_all(client)
            print()
            time.sleep(PUBLISH_INTERVAL)
    except KeyboardInterrupt:
        print("\nSimulator stopped.")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
