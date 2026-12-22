from contextlib import asynccontextmanager
from email.utils import parseaddr

from email_validator import EmailNotValidError, validate_email
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.demo_limits import DemoRequestLimitMiddleware
from app.database import SessionLocal
from app.init_db import init_db
from app.routers import clients_router, notification_settings_router, stats_router

templates = Jinja2Templates(directory="app/templates")


def uses_resend_test_domain(sender: str) -> bool:
    address = parseaddr(sender)[1]
    try:
        normalized = validate_email(address, check_deliverability=False).normalized
    except EmailNotValidError:
        return False
    return normalized.rsplit("@", 1)[-1].lower() == "resend.dev"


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
    if settings.DEMO_MODE:
        application.add_middleware(DemoRequestLimitMiddleware)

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
                "demo_mode": settings.DEMO_MODE,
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
                "demo_mode": settings.DEMO_MODE,
                "resend_test_domain": not settings.DEMO_MODE and uses_resend_test_domain(settings.NOTIFICATION_EMAIL_FROM),
            },
        )

    @application.get("/health")
    async def health():
        return {"status": "ok"}

    @application.get("/ready")
    def ready():
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except SQLAlchemyError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database unavailable",
            ) from None
        return {"status": "ok"}

    return application


app = create_app()

