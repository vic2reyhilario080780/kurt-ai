"""Check the isolated API container before and after restarting it.

Run inside a disposable, network-isolated container with a dedicated volume.
The running server accepts forwarded HTTPS metadata from loopback only.
"""
import argparse
import asyncio
import tempfile
import time

import httpx

from kurt.saas.app import App, Store


TEST_ACCOUNT = {
    "email": "kurt-docker-smoke@example.com",
    "password": "disposable container test password",
}
TEST_CHAT = {"messages": [{"role": "user", "content": "container fixture"}]}
HTTPS = {"X-Forwarded-Proto": "https"}


def verify_server(phase):
    with httpx.Client(base_url="http://127.0.0.1:8080", timeout=4, trust_env=False) as client:
        for attempt in range(20):
            try:
                response = client.get("/health")
                if response.status_code == 200 and response.json()["status"] == "ok":
                    break
            except httpx.TransportError:
                pass
            time.sleep(0.5)
        else:
            raise RuntimeError("API container did not become ready.")

        assert client.get("/v1/me").json()["error"] == "https_required"
        assert client.get("/v1/me", headers=HTTPS).status_code == 401
        if phase == "signup":
            signup = client.post("/v1/signup", json=TEST_ACCOUNT, headers=HTTPS).raise_for_status()
            cookie = signup.headers["set-cookie"]
            assert all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=Strict"))
            session = {**HTTPS, "Cookie": cookie.split(";", 1)[0]}
        else:
            login = client.post(
                "/v1/login", json={**TEST_ACCOUNT, "client": "bearer"}, headers=HTTPS,
            ).raise_for_status()
            session = {**HTTPS, "Authorization": "Bearer " + login.json()["token"]}
        assert client.get("/v1/me", headers=session).raise_for_status().json()["tenant"]["plan"] == "trial"
        unavailable = client.post("/v1/chat", json=TEST_CHAT, headers=session)
        assert unavailable.status_code == 503 and unavailable.json()["error"] == "capability_unavailable"
        client.post("/v1/logout", headers=session).raise_for_status()
        assert client.get("/v1/me", headers=session).status_code == 401


class FixtureGateway:
    async def chat(self, messages):
        return {"content": messages[-1]["content"]}


async def verify_fixture_chat():
    with tempfile.TemporaryDirectory() as state:
        app = App(Store(state), FixtureGateway())
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://test",
        ) as client:
            await client.post("/v1/signup", json=TEST_ACCOUNT)
            response = await client.post("/v1/chat", json=TEST_CHAT)
            assert response.raise_for_status().json()["result"]["content"] == "container fixture"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("signup", "after-restart"))
    phase = parser.parse_args().phase
    verify_server(phase)
    if phase == "after-restart":
        asyncio.run(verify_fixture_chat())
    print(f"PASS: Docker API {phase}")
