import httpx

from app.services.notifications.base import (
    NotificationConfigurationError,
    NotificationDeliveryError,
    NotificationMessage,
)


class TelegramNotifier:
    def __init__(
        self,
        token: str,
        chat_id: str | None,
        timeout: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.token = token
        self.chat_id = chat_id
        self.timeout = timeout
        self.client = client

    async def send(self, message: NotificationMessage) -> None:
        if not self.token:
            raise NotificationConfigurationError("Не настроен токен Telegram-бота")
        if not self.chat_id:
            raise NotificationConfigurationError("Не указан Telegram Chat ID")

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": message.text,
        }

        try:
            response = await self._post(url, payload)
        except httpx.HTTPError as exc:
            raise NotificationDeliveryError("Не удалось отправить Telegram-уведомление") from exc

        if response.status_code >= 400:
            raise NotificationDeliveryError(f"Telegram API вернул HTTP {response.status_code}")

        try:
            data = response.json()
        except ValueError as exc:
            raise NotificationDeliveryError("Telegram API вернул некорректный ответ") from exc

        if data.get("ok") is not True:
            raise NotificationDeliveryError("Telegram API вернул ошибку отправки")

    async def _post(self, url: str, payload: dict[str, str]) -> httpx.Response:
        if self.client is not None:
            return await self.client.post(url, json=payload, timeout=self.timeout)

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            return await client.post(url, json=payload)
