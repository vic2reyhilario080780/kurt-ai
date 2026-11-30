import unittest
from unittest.mock import patch

import httpx

from kurt.saas import media
from kurt.saas.gateway import ProviderUnavailable


class HostedMediaTests(unittest.IsolatedAsyncioTestCase):
    async def test_queue_result_is_verified_without_sending_key_to_the_cdn(self):
        real_client = httpx.AsyncClient
        calls = []

        def handle(request):
            calls.append(request)
            if request.method == "POST":
                return httpx.Response(200, json={
                    "request_id": "job", "status_url": media.QUEUE + "/fal-ai/flux/requests/job/status",
                    "response_url": media.QUEUE + "/fal-ai/flux/requests/job",
                })
            if request.url.path.endswith("/status"):
                return httpx.Response(200, json={"status": "COMPLETED"})
            if request.url.host == "queue.fal.run":
                return httpx.Response(200, json={"images": [{"url": "https://v3.fal.media/test.png"}]})
            self.assertEqual(request.url.host, "v3.fal.media")
            self.assertNotIn("authorization", request.headers)
            return httpx.Response(206, content=b"test-image", headers={"content-type": "image/png"})

        with patch.object(media.httpx, "AsyncClient", side_effect=lambda **kw: real_client(
                transport=httpx.MockTransport(handle), **kw)):
            result = await media.HostedMedia("test-api-key").generate("image", "An illustration")
        self.assertEqual(result["media"], {"kind": "image", "url": "https://v3.fal.media/test.png"})
        self.assertEqual([request.method for request in calls], ["POST", "GET", "GET", "GET"])

    async def test_untrusted_poll_url_is_rejected_before_sending_credentials(self):
        real_client = httpx.AsyncClient

        def handle(request):
            self.assertEqual(request.method, "POST")
            return httpx.Response(200, json={"request_id": "job",
                "status_url": "https://wrong.example/requests/job/status",
                "response_url": media.QUEUE + "/fal-ai/flux/requests/job"})

        with patch.object(media.httpx, "AsyncClient", side_effect=lambda **kw: real_client(
                transport=httpx.MockTransport(handle), **kw)):
            with self.assertRaises(ProviderUnavailable):
                await media.HostedMedia("test-api-key").generate("image", "An illustration")
