import datetime

from pydantic import BaseModel, ConfigDict, Field, EmailStr

# Authentication schema
class Token(BaseModel):
    access_token: str
    token_type: str

# User schema
class UserBase(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    email: EmailStr = Field(max_length=300)

class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=100)
    image_file: str | None = None

class UserUpdate(BaseModel):
    username: str | None = Field(default = None, min_length=3, max_length=20)
    email: EmailStr | None = Field(default = None,  max_length=300)
    password: str | None = Field(default = None, min_length=6, max_length=100)
    image_file: str | None = None

class UserPublic(BaseModel):
    model_config =ConfigDict(from_attributes=True)
    id: int
    username: str
    date_timestamp: datetime.datetime
    image_file: str | None = None
    image_path: str

class UserPrivate(UserPublic):
    email: EmailStr = Field(max_length=300)


# Alarm Schema
class AlarmBase(BaseModel):
    alarm_time: datetime.datetime
    enabled: bool = True
    sound_file: str = Field(default="default_alarm.mp3", max_length=200)

class AlarmCreate(AlarmBase):
    user_id: int | None = None

class AlarmUpdate(BaseModel):
    alarm_time: datetime.datetime | None = None
    enabled: bool | None = None
    sound_file: str | None = Field(default=None, max_length=200)

class AlarmResponse(AlarmBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    date_timestamp: datetime.datetime
    author: UserPublic | None = None

# Pressure Mat Reading schema
class PressureMatReadingBase(BaseModel):
    pressure_detected: bool
    event_type: str = Field(max_length=50)

class PressureMatReadingCreate(PressureMatReadingBase):
    pass

class PressureMatReadingUpdate(BaseModel):
    pressure_detected: bool | None = None
    event_type: str | None = Field(default=None, max_length=50)

class PressureMatReadingResponse(PressureMatReadingBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    date_timestamp: datetime.datetime
    author: UserPublic | None = None

class Token(BaseModel):
    access_token: str
    token_type: str