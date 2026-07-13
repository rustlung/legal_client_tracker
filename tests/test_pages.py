def test_index_page_returns_dashboard(api):
    response = api("GET", "/")

    assert response.status_code == 200
    assert "Legal Client Tracker" in response.text


def test_notification_settings_page_returns_html(api):
    response = api("GET", "/settings/notifications")

    assert response.status_code == 200
    assert "Настройки уведомлений" in response.text
