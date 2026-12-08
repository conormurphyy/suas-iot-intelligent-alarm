import asyncio
import os
from datetime import UTC, datetime

from paho.mqtt import publish
from sqlalchemy import select

from api.database import AsyncSessionLocal
from api.models import Alarm

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USERNAME = os.getenv("MQTT_USERNAME")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD")
ALARM_TOPIC = "alarm/trigger"
CHECK_INTERVAL_SECONDS = 5


def _to_utc(dt: datetime) -> datetime:
    """Normalize SQLite datetimes (which may be returned naive) to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def publish_alarm_trigger() -> None:
    """Publish an alarm trigger message to the MQTT broker using paho-mqtt."""
    auth = {"username": MQTT_USERNAME, "password": MQTT_PASSWORD} if MQTT_USERNAME else None
    publish.single(
        ALARM_TOPIC,
        payload="on",
        hostname=MQTT_HOST,
        port=MQTT_PORT,
        auth=auth,
    )


async def check_due_alarms() -> None:
    """Find enabled alarms due now or earlier, disable them, and trigger MQTT."""
    now = datetime.now(UTC)
    due_alarm_ids: list[int] = []

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Alarm).where(Alarm.enabled == True))  # noqa: E712
        alarms = result.scalars().all()

        for alarm in alarms:
            if _to_utc(alarm.alarm_time) <= now:
                alarm.enabled = False
                due_alarm_ids.append(alarm.id)

        if due_alarm_ids:
            await db.commit()

    for alarm_id in due_alarm_ids:
        print(f"Alarm {alarm_id} triggered!")
        try:
            await asyncio.to_thread(publish_alarm_trigger)
        except Exception as exc:
            print(f"Failed to publish MQTT trigger for alarm {alarm_id}: {exc}")


async def alarm_check_loop() -> None:
    """Background loop that checks SQLite for due alarms every 5 seconds."""
    while True:
        try:
            await check_due_alarms()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"Error checking alarms: {exc}")

        await asyncio.sleep(CHECK_INTERVAL_SECONDS)
 