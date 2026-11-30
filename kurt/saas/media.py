"""Operator-configured fal generation for the hosted conversation."""
import asyncio
import re
from urllib.parse import urlsplit

import httpx

from .gateway import ProviderUnavailable
from .protocol import scrub


QUEUE = "https://queue.fal.run"
MODELS = {
    "image": "fal-ai/flux/schnell",
    "video": "fal-ai/kling-video/v3/standard/text-to-video",
}
CDN_HOSTS = {"fal.media", "storage.googleapis.com"}


def _https_url(value, *, hosts):
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError("Invalid media URL")
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or parsed.username or parsed.password or
            parsed.port not in (None, 443) or parsed.fragment or not parsed.hostname or
            not any(parsed.hostname == host or
                    (host == "fal.media" and parsed.hostname.endswith(".fal.media")) for host in hosts)):
        raise ValueError("Media origin is not allowed")
    return parsed


class HostedMedia:
    def __init__(self, key):
        self._key = key

    async def generate(self, kind, prompt):
        model = MODELS[kind]
        payload = {"prompt": scrub(prompt, (self._key,))}
        if kind == "video":
            payload.update(duration="3", generate_audio=False)
        headers = {"Authorization": "Key " + self._key}
        try:
            url = await asyncio.wait_for(self._generate(kind, model, payload, headers), timeout=250)
        except (asyncio.TimeoutError, ValueError, OSError, TypeError, KeyError, IndexError, httpx.HTTPError):
            raise ProviderUnavailable("The media request could not be verified.") from None
        return {
            "provider": "fal", "model": model,
            "content": "Handa na ang image mo." if kind == "image" else "Handa na ang video mo.",
            "media": {"kind": kind, "url": url},
        }

    async def _generate(self, kind, model, payload, headers):
        async with httpx.AsyncClient(timeout=25, follow_redirects=False, trust_env=False) as client:
            submitted = (await client.post(f"{QUEUE}/{model}", json=payload, headers=headers)).raise_for_status().json()
            job = submitted["request_id"]
            if not isinstance(job, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", job):
                raise ValueError("Invalid media request ID")
            status_url = self._job_url(submitted["status_url"], job, "/status")
            result_url = self._job_url(submitted["response_url"], job)
            while True:
                status = (await client.get(status_url, headers=headers)).raise_for_status().json()["status"]
                if status == "COMPLETED":
                    break
                if status not in ("IN_QUEUE", "IN_PROGRESS"):
                    raise ValueError("Media job did not complete")
                await asyncio.sleep(3)
            result = (await client.get(result_url, headers=headers)).raise_for_status().json()
            artifact = result["images"][0] if kind == "image" else result["video"]
            url = artifact["url"]
            await self._verify_artifact(client, url, kind)
            return url

    @staticmethod
    def _job_url(url, job, suffix=""):
        parsed = _https_url(url, hosts={"queue.fal.run"})
        if parsed.query or not parsed.path.endswith(f"/requests/{job}{suffix}"):
            raise ValueError("Invalid media job URL")
        return url

    @staticmethod
    async def _verify_artifact(client, url, kind):
        _https_url(url, hosts=CDN_HOSTS)
        async with client.stream("GET", url, headers={"Range": "bytes=0-63"}) as response:
            response.raise_for_status()
            mime = response.headers.get("content-type", "").partition(";")[0].strip().lower()
            if mime not in ({"image/png", "image/jpeg", "image/webp"} if kind == "image" else {"video/mp4"}):
                raise ValueError("Unexpected media data type")
            async for chunk in response.aiter_bytes():
                if chunk:
                    return
        raise ValueError("Empty media artifact")
