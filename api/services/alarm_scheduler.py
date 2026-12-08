import asyncio
import os
from datetime import UTC, datetime

from fastapi_mqtt import FastMQTT, MQTTConfig
from sqlalchemy import select

from api.database import AsyncSessionLocal
from api.models import Alarm

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
ALARM_TOPIC = "alarm/trigger"
CHECK_INTERVAL_SECONDS = 5

mqtt_config = MQTTConfig(
    host=MQTT_HOST,
    port=MQTT_PORT,
    username=os.getenv("MQTT_USERNAME"),
    password=os.getenv("MQTT_PASSWORD"),
)
mqtt = FastMQTT(config=mqtt_config)


def _to_utc(dt: datetime) -> datetime:
    """Normalize SQLite datetimes (which may be returned naive) to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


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
        mqtt.publish(ALARM_TOPIC, "on")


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
