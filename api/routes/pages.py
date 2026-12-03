from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from api import models
from api.database import get_db

router = APIRouter()

templates = Jinja2Templates(directory="../frontend/templates")


@router.get("/", include_in_schema=False, name="home")
@router.get("/overview", include_in_schema=False, name="overview")
async def overview(request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(models.Alarm)
        .options(selectinload(models.Alarm.author))
        .order_by(models.Alarm.date_timestamp.desc())
    )
    alarms = result.scalars().all()

    result = await db.execute(
        select(models.PressureMatReading)
        .options(selectinload(models.PressureMatReading.author))
        .order_by(models.PressureMatReading.date_timestamp.desc())
    )
    readings = result.scalars().all()

    return templates.TemplateResponse(
        request,
        "pages/index.html",
        {"alarms": alarms, "readings": readings, "title": "Overview"},
    )


@router.get("/schedule", include_in_schema=False, name="schedule")
async def schedule(request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(models.Alarm)
        .options(selectinload(models.Alarm.author))
        .order_by(models.Alarm.date_timestamp.desc())
    )
    alarms = result.scalars().all()
    return templates.TemplateResponse(
        request,
        "pages/schedule.html",
        {"alarms": alarms, "title": "Schedule"},
    )


@router.get("/user/{user_id}/alarms", include_in_schema=False, name="user_alarms")
async def user_alarms_page(
    request: Request,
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
    return templates.TemplateResponse(
        request,
        "pages/schedule.html",
        {"alarms": alarms, "user": user, "title": f"{user.username}'s alarms"},
    )


@router.get("/profile", include_in_schema=False, name="profile")
async def profile(request: Request):
    return templates.TemplateResponse(
        request,
        "pages/profile.html",
        {"title": "Profile"},
    )


@router.get("/time", include_in_schema=False, name="time")
async def time(request: Request):
    return templates.TemplateResponse(
        request,
        "pages/time.html",
        {"title": "Time"},
    )


@router.get("/login", include_in_schema=False, name="login")
async def login(request: Request):
    return templates.TemplateResponse(
        request,
        "pages/login.html",
        {"title": "Login"},
    )


@router.get("/register", include_in_schema=False, name="register")
async def register(request: Request):
    return templates.TemplateResponse(
        request,
        "pages/register.html",
        {"title": "Register"},
    )
