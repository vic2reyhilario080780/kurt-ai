"""CLI-side listen loop for Web -> CLI device pairing (v1).

Long-polls the hosted server for at most one pending action at a time and
executes it through a tightly restricted NativeToolRouter (REMOTE_TOOLS only:
set_task_goal, open_application, open_browser_url -- no files, shell, MCP, or
UI-clicking) before posting the result back. See docs/SAAS_FOUNDATION.md and
the approved device-pairing plan for the full design and the reasoning behind
the restricted allowlist.
"""
import asyncio
import json

from kurt.utils.env_loader import KURT_DIR
from kurt.utils.security import write_private_text
from .client import _request_json, cloud_origin
from .protocol import scrub

DEVICE_SESSION_PATH = KURT_DIR / "device-session.kurt-token"
POLL_IDLE_RETRY_SECONDS = 1


def save_device_session(url, device_id, token):
    write_private_text(DEVICE_SESSION_PATH,
                        json.dumps({"url": url, "device_id": device_id, "token": token}) + "\n")


def load_device_session():
    data = json.loads(DEVICE_SESSION_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data.get("url") or not data.get("token"):
        raise ValueError("Invalid saved device session")
    return data["url"], data["token"]


async def run_remote_action(task):
    """Execute one remotely-dispatched task headlessly through the same
    NativeToolRouter used by local chat, but with remote=True so only
    set_task_goal/open_application/open_browser_url are reachable."""
    from kurt.capabilities.bridge import NativeToolRouter
    from kurt.core.orchestrator import conversation_analysis
    from kurt.core.router import ModelRouter

    analysis = conversation_analysis()
    router = NativeToolRouter(ModelRouter(), max_tools=6, remote=True)
    messages = [{"role": "user", "content": task}]
    content = "".join([chunk async for chunk in router.route(analysis.provider, analysis.model, messages)])
    return {"content": content}


def listen(url, token, *, on_event=None):
    """Blocking long-poll loop; the caller runs this in the foreground
    (Ctrl+C to stop) via `kurt cloud listen`."""
    origin = cloud_origin(url)
    while True:
        response = _request_json(origin, "/v1/devices/poll", None, token)
        action = response.get("action") if isinstance(response, dict) else None
        if action is None:
            continue
        if on_event:
            on_event("received", action)
        try:
            result = asyncio.run(run_remote_action(action["task"]))
            status = "done"
        except Exception as exc:  # noqa: BLE001 -- always report a result, never crash the listen loop
            result, status = {"error": str(exc)[:500]}, "error"
        if on_event:
            on_event(status, action, result)
        _request_json(origin, f"/v1/devices/actions/{action['id']}/result",
                      {"status": status, "result": scrub(result, (token,))}, token)
