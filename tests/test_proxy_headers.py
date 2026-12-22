import httpx
import pytest
from fastapi import Request
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.main import create_app


@pytest.mark.anyio
@pytest.mark.parametrize("peer, expected_scheme, expected_client", [
    ("192.0.2.10", "https", "198.51.100.40"),
    ("198.51.100.90", "http", "198.51.100.90"),
])
async def test_forwarded_headers_are_used_only_from_trusted_proxy(peer, expected_scheme, expected_client):
    app = create_app(init_database=False)

    @app.get("/_proxy_probe")
    async def probe(request: Request):
        return {"scheme": request.url.scheme, "client": request.client.host}

    wrapped = ProxyHeadersMiddleware(app, trusted_hosts=["192.0.2.10"])
    transport = httpx.ASGITransport(app=wrapped, client=(peer, 12345))
    headers = {
        "X-Forwarded-Proto": "https",
        "X-Forwarded-For": "198.51.100.40",
    }
    async with httpx.AsyncClient(transport=transport, base_url="http://crm.example.test") as client:
        page = await client.get("/", headers=headers)
        probe_response = await client.get("/_proxy_probe", headers=headers)

    assert page.status_code == 200
    assert f'{expected_scheme}://crm.example.test/static/css/styles.css' in page.text
    assert f'{expected_scheme}://crm.example.test/static/js/app.js' in page.text
    assert probe_response.json() == {"scheme": expected_scheme, "client": expected_client}
