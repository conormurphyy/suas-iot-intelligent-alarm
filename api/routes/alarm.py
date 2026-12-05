# Alarm Routes

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from api import models
from api.auth import OptionalUser
from api.database import get_db
from api.schemas import AlarmCreate, AlarmResponse, AlarmUpdate
from api.services.alarm_scheduler import remove_alarm, schedule_alarm

router = APIRouter(prefix="/api/alarms", tags=["Alarms"])


@router.put("/{alarm_id}", response_model=AlarmResponse)
async def update_alarm_full(
    alarm_id: int,
    alarm_data: AlarmCreate,
    current_user: OptionalUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(models.Alarm)
        .options(selectinload(models.Alarm.author))
        .where(models.Alarm.id == alarm_id)
    )
    alarm = result.scalars().first()
    if not alarm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alarm not found")

    if current_user and alarm.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to update this alarm")

    target_user_id = alarm_data.user_id if alarm_data.user_id is not None else alarm.user_id
    if target_user_id != alarm.user_id:
        result = await db.execute(select(models.User).where(models.User.id == target_user_id))
        user = result.scalars().first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    alarm.alarm_time = alarm_data.alarm_time
    alarm.enabled = alarm_data.enabled
    alarm.sound_file = alarm_data.sound_file
    alarm.user_id = target_user_id

    await db.commit()
    await db.refresh(alarm, attribute_names=["author"])

    schedule_alarm(alarm)
    return alarm


@router.patch("/{alarm_id}", response_model=AlarmResponse)
async def update_alarm_partial(
    alarm_id: int,
    alarm_data: AlarmUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(models.Alarm)
        .options(selectinload(models.Alarm.author))
        .where(models.Alarm.id == alarm_id)
    )
    alarm = result.scalars().first()
    if not alarm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alarm not found")

    update_data = alarm_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(alarm, field, value)

    await db.commit()
    await db.refresh(alarm, attribute_names=["author"])

    schedule_alarm(alarm)
    return alarm


@router.delete("/{alarm_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alarm(
    alarm_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(models.Alarm).where(models.Alarm.id == alarm_id))
    alarm = result.scalars().first()
    if not alarm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alarm not found")

    await db.delete(alarm)
    await db.commit()

    remove_alarm(alarm_id)


@router.get("/", response_model=list[AlarmResponse])
async def get_all_alarms(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(models.Alarm)
        .options(selectinload(models.Alarm.author))
        .order_by(models.Alarm.date_timestamp.desc())
    )
    alarms = result.scalars().all()
    return alarms


@router.get("/{alarm_id}", response_model=AlarmResponse)
async def get_alarm(
    alarm_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(models.Alarm)
        .options(selectinload(models.Alarm.author))
        .where(models.Alarm.id == alarm_id)
    )
    alarm = result.scalars().first()
    if alarm:
        return alarm
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alarm not found")


@router.get("/{user_id}/alarms", response_model=list[AlarmResponse])
async def get_user_alarms(
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(models.User).where(models.User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    result = await db.execute(
        select(models.Alarm)
        .options(selectinload(models.Alarm.author))
        .where(models.Alarm.user_id == user_id)
        .order_by(models.Alarm.date_timestamp.desc())
    )
    alarms = result.scalars().all()
    return alarms


@router.post("/", response_model=AlarmResponse, status_code=status.HTTP_201_CREATED)
async def create_alarm(
    alarm: AlarmCreate,
    current_user: OptionalUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    target_user_id = alarm.user_id if alarm.user_id is not None else (current_user.id if current_user else None)
    if target_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please sign in to create an alarm",
        )

    result = await db.execute(select(models.User).where(models.User.id == target_user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    new_alarm = models.Alarm(
        user_id=target_user_id,
        alarm_time=alarm.alarm_time,
        enabled=alarm.enabled,
        sound_file=alarm.sound_file,
    )
    db.add(new_alarm)
    await db.commit()
    await db.refresh(new_alarm, attribute_names=["author"])

    schedule_alarm(new_alarm)
    return new_alarm
