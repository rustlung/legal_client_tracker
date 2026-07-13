from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.init_db import init_db
from app.routers import clients_router, notification_settings_router, stats_router

templates = Jinja2Templates(directory="app/templates")


def create_app(init_database: bool = True) -> FastAPI:
    lifespan_context = None
    if init_database:

        @asynccontextmanager
        async def lifespan(app: FastAPI):
            init_db()
            yield

        lifespan_context = lifespan

    application = FastAPI(
        title=settings.APP_NAME,
        debug=settings.DEBUG,
        lifespan=lifespan_context,
    )

    application.mount("/static", StaticFiles(directory="app/static"), name="static")
    application.include_router(clients_router)
    application.include_router(stats_router)
    application.include_router(notification_settings_router)

    @application.get("/", response_class=HTMLResponse)
    async def index(request: Request):
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "request": request,
                "app_name": settings.APP_NAME,
            },
        )

    @application.get("/settings/notifications", response_class=HTMLResponse)
    async def notification_settings_page(request: Request):
        return templates.TemplateResponse(
            request=request,
            name="notification_settings.html",
            context={
                "request": request,
                "app_name": settings.APP_NAME,
            },
        )

    @application.get("/health")
    async def health():
        return {"status": "ok"}

    return application


app = create_app()

