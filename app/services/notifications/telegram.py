import httpx

from app.services.notifications.base import (
    NotificationConfigurationError,
    NotificationDeliveryError,
    NotificationMessage,
)


class TelegramNotifier:
    def __init__(
        self,
        gateway_url: str,
        gateway_key: str,
        chat_id: str | None,
        timeout: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.gateway_url = gateway_url
        self.gateway_key = gateway_key
        self.chat_id = chat_id
        self.timeout = timeout
        self.client = client

    async def send(self, message: NotificationMessage) -> None:
        if not self.gateway_url:
            raise NotificationConfigurationError("Не настроен адрес Telegram Gateway")
        try:
            url = httpx.URL(self.gateway_url)
        except (httpx.InvalidURL, ValueError):
            raise NotificationConfigurationError("Некорректный адрес Telegram Gateway") from None
        if url.scheme != "https" or not url.host or url.userinfo or url.query or url.fragment:
            raise NotificationConfigurationError("Некорректный адрес Telegram Gateway")
        if not self.gateway_key:
            raise NotificationConfigurationError("Не настроен ключ Telegram Gateway")
        if not self.chat_id:
            raise NotificationConfigurationError("Не указан Telegram Chat ID")

        payload = {
            "chat_id": self.chat_id,
            "text": message.text,
        }
        headers = {"Authorization": f"Bearer {self.gateway_key}"}

        try:
            response = await self._post(str(url), payload, headers)
        except httpx.TimeoutException:
            raise NotificationDeliveryError("Превышено время ожидания Telegram Gateway") from None
        except httpx.RequestError:
            raise NotificationDeliveryError("Не удалось связаться с Telegram Gateway") from None

        if not 200 <= response.status_code < 300:
            error_messages = {
                401: "Telegram Gateway отклонил авторизацию",
                404: "Метод Telegram Gateway недоступен",
                405: "Метод Telegram Gateway недоступен",
                429: "Telegram Gateway ограничил частоту запросов",
                502: "Telegram Gateway не смог связаться с Telegram",
                503: "Telegram Gateway не настроен или временно недоступен",
            }
            raise NotificationDeliveryError(
                error_messages.get(response.status_code, f"Telegram Gateway вернул HTTP {response.status_code}")
            )

        try:
            data = response.json()
        except ValueError:
            raise NotificationDeliveryError("Telegram Gateway вернул некорректный JSON") from None

        if not isinstance(data, dict):
            raise NotificationDeliveryError("Telegram Gateway вернул неожиданный формат ответа")
        if data.get("ok") is not True:
            raise NotificationDeliveryError("Telegram Gateway сообщил об ошибке отправки")
        result = data.get("result")
        if not isinstance(result, dict) or type(result.get("message_id")) is not int:
            raise NotificationDeliveryError("Telegram Gateway вернул неожиданный формат ответа")

    async def _post(self, url: str, payload: dict[str, str], headers: dict[str, str]) -> httpx.Response:
        if self.client is not None:
            return await self.client.post(url, json=payload, headers=headers, timeout=self.timeout, follow_redirects=False)

        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
            return await client.post(url, json=payload, headers=headers)
