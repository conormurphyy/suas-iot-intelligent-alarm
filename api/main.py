from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

import api.models
from api.database import Base, engine
from api.routes.alarm import router as alarm_router
from api.routes.pages import router as pages_router
from api.routes.readings import router as readings_router
from api.routes.users import router as users_router
from api.services.alarm_scheduler import MQTT_HOST, MQTT_PORT, load_alarms, mqtt, scheduler


@mqtt.on_connect()
def connect(client, flags, rc, properties):
    print(f"Connected to MQTT Broker ({MQTT_HOST}:{MQTT_PORT}) with result code {rc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await mqtt.mqtt_startup()
    await load_alarms()
    scheduler.start()

    print("Scheduler started")

    yield

    scheduler.shutdown(wait=False)
    if mqtt.client.is_connected:
        await mqtt.mqtt_shutdown()

    await engine.dispose()


templates = Jinja2Templates(directory="../frontend/templates")

app = FastAPI(
    title="Suas IoT Intelligent Alarm API",
    lifespan=lifespan,
)

app.mount("/media", StaticFiles(directory="../frontend/media"), name="media")
app.mount("/static", StaticFiles(directory="../frontend/static"), name="static")
app.mount("/templates", StaticFiles(directory="../frontend/templates"), name="templates")

app.include_router(pages_router)
app.include_router(users_router)
app.include_router(readings_router)
app.include_router(alarm_router)


@app.exception_handler(StarletteHTTPException)
async def general_http_exception_handler(request: Request, exception: StarletteHTTPException):
    if request.url.path.startswith("/api"):
        return await http_exception_handler(request, exception)
    message = (
        exception.detail
        if exception.detail
        else "An error occurred. Please check your request and try again"
    )
    return templates.TemplateResponse(
        request,
        "pages/error.html",
        {
            "status_code": exception.status_code,
            "title": exception.status_code,
            "message": message,
        },
        status_code=exception.status_code,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exception: RequestValidationError):
    if request.url.path.startswith("/api"):
        return await request_validation_exception_handler(request, exception)
    return templates.TemplateResponse(
        request,
        "pages/error.html",
        {
            "status_code": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "title": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "message": "Invalid request. Please check your input and try again",
        },
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )
