# Reading Routes

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from api import models
from api.database import get_db
from api.schemas import (
    PressureMatReadingCreate,
    PressureMatReadingResponse,
    PressureMatReadingUpdate,
)

router = APIRouter(prefix="/api/readings", tags=["Readings"])


@router.put("/{reading_id}", response_model=PressureMatReadingResponse)
async def update_reading_full(
    reading_id: int,
    reading_data: PressureMatReadingCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(models.PressureMatReading)
        .options(selectinload(models.PressureMatReading.author))
        .where(models.PressureMatReading.id == reading_id)
    )
    reading = result.scalars().first()
    if not reading:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reading not found")

    if reading_data.user_id != reading.user_id:
        result = await db.execute(select(models.User).where(models.User.id == reading_data.user_id))
        user = result.scalars().first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    reading.pressure_detected = reading_data.pressure_detected
    reading.event_type = reading_data.event_type
    reading.user_id = reading_data.user_id

    await db.commit()
    await db.refresh(reading, attribute_names=["author"])
    return reading


@router.patch("/{reading_id}", response_model=PressureMatReadingResponse)
async def update_reading_partial(
    reading_id: int,
    reading_data: PressureMatReadingUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(models.PressureMatReading)
        .options(selectinload(models.PressureMatReading.author))
        .where(models.PressureMatReading.id == reading_id)
    )
    reading = result.scalars().first()
    if not reading:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reading not found")

    update_data = reading_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(reading, field, value)

    await db.commit()
    await db.refresh(reading, attribute_names=["author"])
    return reading


@router.delete("/{reading_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_reading(
    reading_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(models.PressureMatReading).where(models.PressureMatReading.id == reading_id)
    )
    reading = result.scalars().first()
    if not reading:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reading not found")

    await db.delete(reading)
    await db.commit()


@router.get("/", response_model=list[PressureMatReadingResponse])
async def get_all_readings(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(models.PressureMatReading)
        .options(selectinload(models.PressureMatReading.author))
        .order_by(models.PressureMatReading.date_timestamp.desc())
    )
    readings = result.scalars().all()
    return readings


@router.get("/{reading_id}", response_model=PressureMatReadingResponse)
async def get_reading(
    reading_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(models.PressureMatReading)
        .options(selectinload(models.PressureMatReading.author))
        .where(models.PressureMatReading.id == reading_id)
    )
    reading = result.scalars().first()
    if reading:
        return reading
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sensor reading not found")


@router.get("/{user_id}/readings", response_model=list[PressureMatReadingResponse])
async def get_user_readings(
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(models.User).where(models.User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    result = await db.execute(
        select(models.PressureMatReading)
        .options(selectinload(models.PressureMatReading.author))
        .where(models.PressureMatReading.user_id == user_id)
        .order_by(models.PressureMatReading.date_timestamp.desc())
    )
    readings = result.scalars().all()
    return readings


@router.post("/", response_model=PressureMatReadingResponse, status_code=status.HTTP_201_CREATED)
async def create_reading(
    reading: PressureMatReadingCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(models.User).where(models.User.id == reading.user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    new_reading = models.PressureMatReading(
        pressure_detected=reading.pressure_detected,
        event_type=reading.event_type,
        user_id=reading.user_id,
    )
    db.add(new_reading)
    await db.commit()
    await db.refresh(new_reading, attribute_names=["author"])
    return new_reading
