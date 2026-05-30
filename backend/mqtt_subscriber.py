"""
MQTT subscriber — runs in a background daemon thread.
Listens to smartcity/sensors/# and stores every message to Firebase.
"""

import json
import logging
import os
import random
import time

import paho.mqtt.client as mqtt

from .firebase_client import store_reading

logger = logging.getLogger(__name__)

MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.hivemq.com")
MQTT_PORT   = int(os.getenv("MQTT_PORT", "1883"))
TOPIC       = "smartcity/sensors/#"

REQUIRED_FIELDS = {"location", "sensor_type", "value", "unit"}


def _validate(payload: dict) -> bool:
    return REQUIRED_FIELDS.issubset(payload.keys())


def on_connect(client: mqtt.Client, userdata, flags, rc: int) -> None:
    if rc == 0:
        client.subscribe(TOPIC, qos=1)
        logger.info("MQTT subscriber connected, listening on %s", TOPIC)
    else:
        logger.error("MQTT subscriber connect failed (rc=%d)", rc)


def on_message(client: mqtt.Client, userdata, msg: mqtt.MQTTMessage) -> None:
    try:
        payload = json.loads(msg.payload.decode())
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        logger.warning("Bad payload on %s: %s", msg.topic, exc)
        return

    if not _validate(payload):
        logger.warning("Missing fields in payload from %s: %s", msg.topic, payload)
        return

    try:
        store_reading(payload)
        logger.debug("Stored %s/%s = %s %s",
                     payload["location"], payload["sensor_type"],
                     payload["value"], payload["unit"])
    except Exception as exc:
        logger.error("Firebase write failed for %s: %s", msg.topic, exc)


def on_disconnect(client: mqtt.Client, userdata, rc: int) -> None:
    if rc != 0:
        logger.warning("MQTT subscriber disconnected unexpectedly (rc=%d)", rc)


def start_mqtt_subscriber() -> None:
    """
    Blocking function — call from a daemon thread.
    Reconnects automatically on failure.
    """
    client_id = f"smartcity-backend-{random.randint(10000, 99999)}"
    client = mqtt.Client(client_id=client_id)
    client.on_connect    = on_connect
    client.on_message    = on_message
    client.on_disconnect = on_disconnect

    while True:
        try:
            logger.info("Connecting MQTT subscriber to %s:%d", MQTT_BROKER, MQTT_PORT)
            client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
            client.loop_forever()
        except Exception as exc:
            logger.error("MQTT error: %s — retrying in 10 s", exc)
            time.sleep(10)
