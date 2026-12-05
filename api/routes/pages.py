from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from api import models
from api.auth import create_access_token, hash_password, verify_access_token, verify_password
from api.config import settings
from api.database import get_db

router = APIRouter()

FRONTEND_DIR = Path("frontend") if Path("frontend").exists() else Path("../frontend")
templates = Jinja2Templates(directory=str(FRONTEND_DIR / "templates"))


async def _get_logged_in_user(request: Request, db: AsyncSession) -> models.User | None:
    token = request.cookies.get("access_token")
    user_id = verify_access_token(token) if token else None
    if not user_id or not user_id.isdigit():
        return None
    result = await db.execute(select(models.User).where(models.User.id == int(user_id)))
    return result.scalars().first()


@router.get("/", include_in_schema=False, name="home")
@router.get("/overview", include_in_schema=False, name="overview")
async def overview(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    current_user = await _get_logged_in_user(request, db)
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    result = await db.execute(
        select(models.Alarm)
        .options(selectinload(models.Alarm.author))
        .where(models.Alarm.user_id == current_user.id)
        .order_by(models.Alarm.date_timestamp.desc())
    )
    alarms = result.scalars().all()

    enabled_alarms = [a for a in alarms if a.enabled and a.alarm_time]
    next_alarm = min(enabled_alarms, key=lambda a: a.alarm_time) if enabled_alarms else None

    result = await db.execute(
        select(models.PressureMatReading)
        .options(selectinload(models.PressureMatReading.author))
        .where(models.PressureMatReading.user_id == current_user.id)
        .order_by(models.PressureMatReading.date_timestamp.desc())
    )
    readings = result.scalars().all()

    return templates.TemplateResponse(
        request,
        "pages/index.html",
        {
            "alarms": alarms,
            "readings": readings,
            "next_alarm": next_alarm,
            "user": current_user,
            "title": "Overview",
        },
    )


@router.get("/schedule", include_in_schema=False, name="schedule")
async def schedule(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    current_user = await _get_logged_in_user(request, db)
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    result = await db.execute(
        select(models.Alarm)
        .options(selectinload(models.Alarm.author))
        .where(models.Alarm.user_id == current_user.id)
        .order_by(models.Alarm.date_timestamp.desc())
    )
    alarms = result.scalars().all()
    return templates.TemplateResponse(
        request,
        "pages/schedule.html",
        {"alarms": alarms, "user": current_user, "title": "Schedule"},
    )


@router.get("/user/{user_id}/alarms", include_in_schema=False, name="user_alarms")
async def user_alarms_page(
    request: Request,
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    current_user = await _get_logged_in_user(request, db)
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
        {"alarms": alarms, "user": current_user or user, "title": f"{user.username}'s alarms"},
    )


@router.get("/profile", include_in_schema=False, name="profile")
async def profile(request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    current_user = await _get_logged_in_user(request, db)
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request,
        "pages/profile.html",
        {"user": current_user, "title": "Profile"},
    )


@router.post("/profile", include_in_schema=False)
async def update_profile(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    username: Annotated[str, Form()] = "",
    email: Annotated[str, Form()] = "",
):
    current_user = await _get_logged_in_user(request, db)
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    clean_username = username.strip()
    clean_email = email.strip().lower()

    if len(clean_username) < 3 or len(clean_username) > 20:
        return templates.TemplateResponse(
            request,
            "pages/profile.html",
            {"user": current_user, "error": "Username must be between 3 and 20 characters.", "title": "Profile"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if clean_username.lower() != current_user.username.lower():
        existing = await db.execute(
            select(models.User).where(func.lower(models.User.username) == clean_username.lower())
        )
        if existing.scalars().first():
            return templates.TemplateResponse(
                request,
                "pages/profile.html",
                {"user": current_user, "error": "Username is already taken.", "title": "Profile"},
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    if clean_email != current_user.email.lower():
        existing = await db.execute(
            select(models.User).where(func.lower(models.User.email) == clean_email)
        )
        if existing.scalars().first():
            return templates.TemplateResponse(
                request,
                "pages/profile.html",
                {"user": current_user, "error": "Email is already in use.", "title": "Profile"},
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    current_user.username = clean_username
    current_user.email = clean_email
    await db.commit()
    await db.refresh(current_user)

    return templates.TemplateResponse(
        request,
        "pages/profile.html",
        {"user": current_user, "success": "Profile updated successfully.", "title": "Profile"},
    )


@router.post("/profile/password", include_in_schema=False)
async def update_profile_password(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_password: Annotated[str, Form()] = "",
    new_password: Annotated[str, Form()] = "",
    confirm_password: Annotated[str, Form()] = "",
):
    current_user = await _get_logged_in_user(request, db)
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    if not verify_password(current_password, current_user.password_hash):
        return templates.TemplateResponse(
            request,
            "pages/profile.html",
            {"user": current_user, "error": "Current password is incorrect.", "title": "Profile"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if len(new_password) < 8:
        return templates.TemplateResponse(
            request,
            "pages/profile.html",
            {"user": current_user, "error": "New password must be at least 8 characters.", "title": "Profile"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if new_password != confirm_password:
        return templates.TemplateResponse(
            request,
            "pages/profile.html",
            {"user": current_user, "error": "New passwords do not match.", "title": "Profile"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    current_user.password_hash = hash_password(new_password)
    await db.commit()

    return templates.TemplateResponse(
        request,
        "pages/profile.html",
        {"user": current_user, "success": "Password updated successfully.", "title": "Profile"},
    )


@router.get("/time", include_in_schema=False, name="time")
async def time(request: Request):
    return templates.TemplateResponse(
        request,
        "pages/time.html",
        {"title": "Time"},
    )


@router.get("/login", include_in_schema=False, name="login")
async def login(request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    current_user = await _get_logged_in_user(request, db)
    if current_user:
        return RedirectResponse(url="/overview", status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request,
        "pages/login.html",
        {"title": "Login"},
    )


@router.post("/login", include_in_schema=False)
async def login_submit(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    email: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    remember_me: Annotated[str | None, Form()] = None,
):
    clean_email = email.strip().lower()
    result = await db.execute(
        select(models.User).where(func.lower(models.User.email) == clean_email)
    )
    user = result.scalars().first()

    if not user or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request,
            "pages/login.html",
            {
                "field_errors": {"password": "Incorrect email or password."},
                "form_data": {"email": email},
                "title": "Login",
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    expires_minutes = 60 * 24 * 7 if remember_me else settings.access_token_expire_minutes
    token = create_access_token(
        data={"sub": str(user.id)},
        expires_delta=timedelta(minutes=expires_minutes),
    )

    response = RedirectResponse(url="/overview", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=expires_minutes * 60,
    )
    return response


@router.get("/register", include_in_schema=False, name="register")
async def register(request: Request, db: Annotated[AsyncSession, Depends(get_db)]):
    current_user = await _get_logged_in_user(request, db)
    if current_user:
        return RedirectResponse(url="/overview", status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request,
        "pages/register.html",
        {"title": "Register"},
    )


@router.post("/register", include_in_schema=False)
async def register_submit(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    username: Annotated[str, Form()] = "",
    email: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    confirm_password: Annotated[str, Form()] = "",
):
    clean_username = username.strip()
    clean_email = email.strip().lower()
    field_errors: dict[str, str] = {}

    if len(clean_username) < 3 or len(clean_username) > 20:
        field_errors["username"] = "Username must be between 3 and 20 characters."
    if "@" not in clean_email or "." not in clean_email:
        field_errors["email"] = "Enter a valid email address."
    if len(password) < 8:
        field_errors["password"] = "Password must be at least 8 characters."
    if password != confirm_password:
        field_errors["confirm_password"] = "Passwords do not match."

    if not field_errors:
        existing_user = await db.execute(
            select(models.User).where(func.lower(models.User.username) == clean_username.lower())
        )
        if existing_user.scalars().first():
            field_errors["username"] = "Username already exists."

        existing_email = await db.execute(
            select(models.User).where(func.lower(models.User.email) == clean_email)
        )
        if existing_email.scalars().first():
            field_errors["email"] = "Email already exists."

    if field_errors:
        return templates.TemplateResponse(
            request,
            "pages/register.html",
            {
                "field_errors": field_errors,
                "form_data": {"username": username, "email": email},
                "title": "Register",
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    new_user = models.User(
        username=clean_username,
        email=clean_email,
        password_hash=hash_password(password),
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    expires_minutes = settings.access_token_expire_minutes
    token = create_access_token(
        data={"sub": str(new_user.id)},
        expires_delta=timedelta(minutes=expires_minutes),
    )

    response = RedirectResponse(url="/overview", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=expires_minutes * 60,
    )
    return response


@router.post("/logout", include_in_schema=False)
async def logout():
    response = RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie("access_token")
    return response
