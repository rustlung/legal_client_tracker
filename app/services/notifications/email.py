import httpx

from app.services.notifications.base import (
    NotificationConfigurationError,
    NotificationDeliveryError,
    NotificationMessage,
)


class EmailNotifier:
    def __init__(
        self,
        api_key: str,
        email_from: str,
        email_to: str | None,
        timeout: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.email_from = email_from
        self.email_to = email_to
        self.timeout = timeout
        self.client = client

    async def send(self, message: NotificationMessage) -> None:
        if not self.api_key:
            raise NotificationConfigurationError("Не настроен API-ключ Resend")
        if not self.email_from:
            raise NotificationConfigurationError("Не указан email отправителя")
        if not self.email_to:
            raise NotificationConfigurationError("Не указан email получателя")

        payload = {
            "from": self.email_from,
            "to": [self.email_to],
            "subject": message.subject,
            "text": message.text,
        }
        if message.html:
            payload["html"] = message.html

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            response = await self._post("https://api.resend.com/emails", payload, headers)
        except httpx.HTTPError as exc:
            raise NotificationDeliveryError("Не удалось отправить email-уведомление") from exc

        if response.status_code >= 400:
            raise NotificationDeliveryError(f"Resend API вернул HTTP {response.status_code}")

    async def _post(
        self,
        url: str,
        payload: dict[str, object],
        headers: dict[str, str],
    ) -> httpx.Response:
        if self.client is not None:
            return await self.client.post(url, json=payload, headers=headers, timeout=self.timeout)

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            return await client.post(url, json=payload, headers=headers)
