"""Exercise the SaaS API over loopback TLS using disposable state."""
import socket
import ssl
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn

from kurt.saas.app import App, Store


class FixtureGateway:
    async def chat(self, messages):
        return {"content": messages[-1]["content"]}


def verify(root):
    cert, key = root / "cert.pem", root / "key.pem"
    subprocess.run([
        "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
        "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
        "-keyout", str(key), "-out", str(cert),
    ], check=True, capture_output=True)
    web_origin = "https://app.staging.example"
    app = App(Store(root / "state"), FixtureGateway(), require_https=True, allowed_origin=web_origin)
    server = uvicorn.Server(uvicorn.Config(
        app, ssl_keyfile=str(key), ssl_certfile=str(cert), log_level="warning",
    ))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started and worker.is_alive() and time.monotonic() < deadline:
                time.sleep(0.05)
            if not server.started:
                raise RuntimeError("The fixture HTTPS server did not start.")
            context = ssl.create_default_context(cafile=str(cert))
            with httpx.Client(
                base_url=f"https://127.0.0.1:{port}", verify=context, trust_env=False,
            ) as client:
                check_sessions(client, web_origin)
        finally:
            server.should_exit = True
            worker.join(timeout=5)
            if worker.is_alive():
                raise RuntimeError("The fixture HTTPS server did not shut down.")


def check_sessions(client, web_origin):
    assert client.get("/health").raise_for_status().json()["status"] == "ok"
    origin = {"Origin": web_origin}
    preflight = client.options("/v1/chat", headers=origin).raise_for_status()
    assert preflight.headers["access-control-allow-origin"] == web_origin
    assert preflight.headers["access-control-allow-credentials"] == "true"
    denied = client.options("/v1/chat", headers={"Origin": "https://other.example"})
    assert "access-control-allow-origin" not in denied.headers

    identity = {"email": "fixture@example.com", "password": "disposable smoke fixture password"}
    signup = client.post("/v1/signup", json=identity, headers=origin).raise_for_status()
    cookie = signup.headers["set-cookie"]
    assert all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=Strict"))
    assert "token" not in signup.json()
    tenant = client.get("/v1/me", headers=origin).raise_for_status().json()["tenant"]
    payload = {"messages": [{"role": "user", "content": "staging fixture"}]}
    chat = client.post("/v1/chat", json=payload, headers=origin).raise_for_status().json()
    assert chat["result"]["content"] == "staging fixture"
    client.post("/v1/logout", headers=origin).raise_for_status()
    assert client.get("/v1/me", headers=origin).status_code == 401

    login = client.post("/v1/login", json={**identity, "client": "bearer"}).raise_for_status()
    assert "set-cookie" not in login.headers
    bearer = {"Authorization": "Bearer " + login.json()["token"]}
    assert client.get("/v1/me", headers=bearer).raise_for_status().json()["tenant"]["id"] == tenant["id"]
    chat = client.post("/v1/chat", json=payload, headers=bearer).raise_for_status().json()
    assert chat["result"]["content"] == "staging fixture"
    client.post("/v1/logout", headers=bearer).raise_for_status()
    assert client.get("/v1/me", headers=bearer).status_code == 401


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="kurt-staging-") as folder:
        verify(Path(folder))
    print("HTTPS smoke passed: health, CORS, cookie and bearer signup/login/chat/logout.")
