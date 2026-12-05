import os
from datetime import UTC, datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from fastapi_mqtt import FastMQTT, MQTTConfig
from sqlalchemy import select

from api.database import SessionLocal
from api.models import Alarm

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))

mqtt_config = MQTTConfig(
    host=MQTT_HOST,
    port=MQTT_PORT,
    username=os.getenv("MQTT_USERNAME"),
    password=os.getenv("MQTT_PASSWORD"),
)
mqtt = FastMQTT(config=mqtt_config)

# Initialise scheduler
scheduler = AsyncIOScheduler(timezone="Europe/Dublin")


# Trigger alarm
async def trigger_alarm(alarm_id: int):
    async with SessionLocal() as db:
        result = await db.execute(select(Alarm).where(Alarm.id == alarm_id))
        alarm = result.scalars().first()

        if alarm is None or not alarm.enabled:
            return

        # Disable one-shot alarm
        alarm.enabled = False
        await db.commit()

    print(f"Alarm {alarm_id} triggered!")
    mqtt.publish("alarm/trigger", "on")


# Schedule alarm
def schedule_alarm(alarm: Alarm):
    job_id = str(alarm.id)

    remove_alarm(alarm.id)

    if not alarm.enabled:
        return

    alarm_time = alarm.alarm_time

    # Handle SQLite timezone behaviour
    if alarm_time.tzinfo is None:
        alarm_time = alarm_time.replace(tzinfo=UTC)
    else:
        alarm_time = alarm_time.astimezone(UTC)

    if alarm_time <= datetime.now(UTC):
        return

    scheduler.add_job(
        trigger_alarm,
        trigger=DateTrigger(run_date=alarm_time),
        args=[alarm.id],
        id=job_id,
        replace_existing=True,
    )

    print(f"Alarm {alarm.id} scheduled for {alarm_time}")


# Remove alarm
def remove_alarm(alarm_id: int):
    job_id = str(alarm_id)

    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)


# Load existing alarms
async def load_alarms():
    async with SessionLocal() as db:
        result = await db.execute(select(Alarm).where(Alarm.enabled == True))
        alarms = result.scalars().all()

        for alarm in alarms:
            schedule_alarm(alarm)

    print("Existing alarms loaded")
