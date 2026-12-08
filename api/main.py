import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from api import models
from api.database import Base, engine
from api.routes import alarm, pages, readings, users
from api.services.alarm_scheduler import MQTT_HOST, MQTT_PORT, alarm_check_loop, mqtt

_repo_frontend = Path(__file__).resolve().parent.parent / "frontend"
FRONTEND_DIR = _repo_frontend if _repo_frontend.exists() else Path("/frontend")


@mqtt.on_connect()
def connect(client, flags, rc, properties):
    print(f"Connected to MQTT Broker ({MQTT_HOST}:{MQTT_PORT}) with result code {rc}")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await mqtt.mqtt_startup()

    scheduler_task = asyncio.create_task(alarm_check_loop())
    print("Alarm scheduler started")

    yield

    scheduler_task.cancel()
    try:
        await scheduler_task
    except asyncio.CancelledError:
        pass

    if mqtt.client.is_connected:
        await mqtt.mqtt_shutdown()

    await engine.dispose()


app = FastAPI(
    title="Suas IoT Intelligent Alarm API",
    lifespan=lifespan,
)

app.mount("/media", StaticFiles(directory=str(FRONTEND_DIR / "media")), name="media")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(FRONTEND_DIR / "templates"))

app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(readings.router, prefix="/api/readings", tags=["readings"])
app.include_router(alarm.router, prefix="/api/alarms", tags=["alarms"])
app.include_router(pages.router)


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
