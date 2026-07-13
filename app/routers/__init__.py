from app.routers.clients import router as clients_router
from app.routers.notification_settings import router as notification_settings_router
from app.routers.stats import router as stats_router

__all__ = ["clients_router", "notification_settings_router", "stats_router"]
