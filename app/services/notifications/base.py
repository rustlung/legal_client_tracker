from dataclasses import dataclass
from typing import Protocol


@dataclass(slots=True)
class NotificationMessage:
    subject: str
    text: str
    html: str | None = None


class NotificationProvider(Protocol):
    async def send(self, message: NotificationMessage) -> None:
        pass


class NotificationConfigurationError(Exception):
    pass


class NotificationDeliveryError(Exception):
    pass
