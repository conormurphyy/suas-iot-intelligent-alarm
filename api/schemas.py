from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Authentication schema
class Token(BaseModel):
    access_token: str
    token_type: str


# User schemas
class UserBase(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    email: EmailStr = Field(max_length=320)


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=100)
    image_file: str | None = Field(default=None, min_length=1, max_length=200)


class UserUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=20)
    email: EmailStr | None = Field(default=None, max_length=320)
    password: str | None = Field(default=None, min_length=8, max_length=100)
    image_file: str | None = Field(default=None, min_length=1, max_length=200)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    date_timestamp: datetime
    image_file: str | None
    image_path: str


class UserPrivate(UserPublic):
    email: EmailStr = Field(max_length=320)


# Alarm schemas
class AlarmBase(BaseModel):
    alarm_time: datetime
    enabled: bool = True
    sound_file: str = Field(default="default_alarm.mp3", max_length=200)


class AlarmCreate(AlarmBase):
    pass


class AlarmUpdate(BaseModel):
    alarm_time: datetime | None = None
    enabled: bool | None = None
    sound_file: str | None = Field(default=None, max_length=200)


class AlarmResponse(AlarmBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    date_timestamp: datetime
    author: UserPublic


# Pressure Mat Reading schemas
class PressureMatReadingBase(BaseModel):
    pressure_detected: bool
    event_type: str = Field(min_length=1, max_length=50)


class PressureMatReadingCreate(PressureMatReadingBase):
    pass


class PressureMatReadingUpdate(BaseModel):
    pressure_detected: bool | None = None
    event_type: str | None = Field(default=None, min_length=1, max_length=50)


class PressureMatReadingResponse(PressureMatReadingBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    date_timestamp: datetime
    author: UserPublic
