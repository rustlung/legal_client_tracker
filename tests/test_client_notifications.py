class SuccessfulNotificationService:
    called = False

    async def send(self, settings, message):
        SuccessfulNotificationService.called = True
        return {
            "telegram": {"enabled": False, "success": False, "error": None},
            "email": {"enabled": False, "success": False, "error": None},
        }


class FailingNotificationService:
    async def send(self, settings, message):
        raise RuntimeError("notification failed")


def test_client_creation_calls_notification_service(api, monkeypatch):
    SuccessfulNotificationService.called = False
    monkeypatch.setattr("app.services.clients.NotificationService", SuccessfulNotificationService)

    response = api("POST", "/api/clients", json={"name": "Notify", "phone": "+100"})

    assert response.status_code == 201
    assert SuccessfulNotificationService.called is True


def test_notification_error_does_not_cancel_client_creation(api, monkeypatch):
    monkeypatch.setattr("app.services.clients.NotificationService", FailingNotificationService)

    response = api("POST", "/api/clients", json={"name": "Saved", "phone": "+200"})

    assert response.status_code == 201
    created = response.json()
    clients = api("GET", "/api/clients").json()
    assert any(client["id"] == created["id"] for client in clients)
