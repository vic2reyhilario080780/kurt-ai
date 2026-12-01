"""SSRF guard for read_webpage/read_page: a hosted chat session must not be
able to use this tool to probe the server's own loopback/private network or
cloud metadata endpoint (see kurt/core/web_browse.py's _validate_public_url)."""
import socket
import unittest
from unittest.mock import patch

from kurt.core.web_browse import _validate_public_url


def _fake_addrinfo(ip):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, 0))]


class SSRFGuardTests(unittest.TestCase):
    def test_rejects_non_http_scheme_or_embedded_credentials(self):
        for url in ('ftp://example.com/file', 'http://user:pass@example.com/', 'not-a-url'):
            with self.assertRaises(ValueError):
                _validate_public_url(url)

    def test_rejects_loopback_link_local_and_private_addresses(self):
        cases = {
            'http://127.0.0.1:8080/': '127.0.0.1',
            'http://169.254.169.254/latest/meta-data/': '169.254.169.254',
            'http://10.0.0.5/': '10.0.0.5',
            'http://192.168.1.1/': '192.168.1.1',
            'http://localhost/': '127.0.0.1',
        }
        for url, ip in cases.items():
            with patch('socket.getaddrinfo', return_value=_fake_addrinfo(ip)):
                with self.assertRaises(ValueError, msg=url):
                    _validate_public_url(url)

    def test_allows_public_address(self):
        with patch('socket.getaddrinfo', return_value=_fake_addrinfo('93.184.216.34')):
            _validate_public_url('https://example.com/')  # must not raise

    def test_unresolvable_host_is_rejected(self):
        with patch('socket.getaddrinfo', side_effect=socket.gaierror('nope')):
            with self.assertRaises(ValueError):
                _validate_public_url('https://no-such-host.invalid/')

    def test_redirect_hop_is_revalidated_by_the_httpx_event_hook(self):
        from kurt.core.web_browse import read_page

        class FakeResponse:
            status_code = 200
            headers = {"content-type": "text/plain"}

            def raise_for_status(self):
                pass

            def iter_bytes(self):
                yield b"ignored"

            url = "https://example.com/redirected"
            encoding = "utf-8"

        class FakeStream:
            def __enter__(self):
                return FakeResponse()

            def __exit__(self, *args):
                return False

        class FakeClient:
            def __init__(self, *args, **kwargs):
                self.hook = kwargs["event_hooks"]["request"][0]

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def stream(self, method, url, headers=None):
                # Simulate httpx firing the request hook for an internal
                # redirect target -- this must raise before any data returns.
                class FakeRequest:
                    pass
                request = FakeRequest()
                request.url = "http://127.0.0.1:9999/internal"
                self.hook(request)
                return FakeStream()

        def resolve(hostname, *_args, **_kwargs):
            return _fake_addrinfo('127.0.0.1' if hostname == '127.0.0.1' else '93.184.216.34')

        with patch('socket.getaddrinfo', side_effect=resolve):
            with patch('httpx.Client', FakeClient):
                result = read_page('https://example.com/')
        self.assertFalse(result.success)
        self.assertIn('private, local, or reserved', result.error)


if __name__ == "__main__":
    unittest.main()
