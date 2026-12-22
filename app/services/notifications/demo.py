from app.services.notifications.base import NotificationMessage


class DemoNotifier:
    def __init__(self, channel: str, recipient: str | None) -> None:
        self.channel = channel
        self.recipient = recipient

    async def send(self, message: NotificationMessage) -> None:
        # Deliberately no network client or real provider reference.
        return None

    def preview(self, message: NotificationMessage) -> dict[str, str | None]:
        return {
            "channel": self.channel,
            "recipient": self.recipient,
            "subject": message.subject if self.channel == "email" else None,
            "text": message.text,
        }
