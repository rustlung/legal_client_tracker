import logging
from collections.abc import Awaitable, Callable

from app.config import settings as app_settings
from app.models import NotificationSettings
from app.services.notifications.base import NotificationMessage
from app.services.notifications.demo import DemoNotifier
from app.services.notifications.email import EmailNotifier
from app.services.notifications.telegram import TelegramNotifier

logger = logging.getLogger(__name__)

ChannelResult = dict[str, object]
NotificationResult = dict[str, ChannelResult]
ProviderFactory = Callable[[NotificationSettings], object]


class NotificationService:
    def __init__(
        self,
        telegram_factory: ProviderFactory | None = None,
        email_factory: ProviderFactory | None = None,
    ) -> None:
        if app_settings.DEMO_MODE:
            self.telegram_factory = lambda settings: DemoNotifier("telegram", settings.telegram_chat_id)
            self.email_factory = lambda settings: DemoNotifier("email", settings.email_to)
        else:
            self.telegram_factory = telegram_factory or self._create_telegram_provider
            self.email_factory = email_factory or self._create_email_provider

    async def send(self, settings: NotificationSettings, message: NotificationMessage) -> NotificationResult:
        result: NotificationResult = {
            "telegram": {"enabled": settings.telegram_enabled, "success": False, "error": None},
            "email": {"enabled": settings.email_enabled, "success": False, "error": None},
        }

        if settings.telegram_enabled:
            result["telegram"] = await self._send_channel("telegram", self.telegram_factory(settings), message)

        if settings.email_enabled:
            result["email"] = await self._send_channel("email", self.email_factory(settings), message)

        return result

    async def _send_channel(self, channel: str, provider: object, message: NotificationMessage) -> ChannelResult:
        try:
            send = getattr(provider, "send")
            maybe_awaitable = send(message)
            if isinstance(maybe_awaitable, Awaitable):
                await maybe_awaitable
        except Exception as exc:
            safe_error = str(exc) or "Ошибка отправки уведомления"
            logger.warning("Notification channel=%s success=false error=%s", channel, safe_error)
            return {"enabled": True, "success": False, "error": safe_error}

        logger.info("Notification channel=%s success=true", channel)
        if isinstance(provider, DemoNotifier):
            return {"enabled": True, "success": True, "error": None, "simulated": True, "preview": provider.preview(message)}
        return {"enabled": True, "success": True, "error": None}

    def _create_telegram_provider(self, settings: NotificationSettings) -> TelegramNotifier:
        return TelegramNotifier(
            gateway_url=app_settings.TELEGRAM_GATEWAY_URL,
            gateway_key=app_settings.TELEGRAM_GATEWAY_KEY,
            chat_id=settings.telegram_chat_id,
        )

    def _create_email_provider(self, settings: NotificationSettings) -> EmailNotifier:
        return EmailNotifier(
            api_key=app_settings.RESEND_API_KEY,
            email_from=app_settings.NOTIFICATION_EMAIL_FROM,
            email_to=settings.email_to,
        )


def has_enabled_channel(result: NotificationResult) -> bool:
    return any(channel["enabled"] for channel in result.values())
