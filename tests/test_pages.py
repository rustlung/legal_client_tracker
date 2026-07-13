def test_index_page_returns_dashboard(api):
    response = api("GET", "/")

    assert response.status_code == 200
    assert "Legal Client Tracker" in response.text
