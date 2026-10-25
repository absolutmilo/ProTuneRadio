import unittest
from unittest.mock import patch
from urllib.request import Request

from network_utils import PublicUrlRedirectHandler, validate_http_url


class NetworkUrlTests(unittest.TestCase):
    def test_rejects_non_http_schemes_and_local_addresses(self):
        for url in (
            "file:///etc/passwd",
            "ftp://example.com/radio",
            "http://127.0.0.1:5055/",
            "http://localhost/",
            "https://user:password@example.com/stream",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_http_url(url)

    @patch("network_utils.socket.getaddrinfo")
    def test_accepts_public_host(self, getaddrinfo):
        getaddrinfo.return_value = [
            (2, 1, 6, "", ("93.184.216.34", 443))
        ]
        self.assertEqual(
            validate_http_url("https://radio.example/stream"),
            "https://radio.example/stream"
        )

    @patch("network_utils.socket.getaddrinfo")
    def test_rejects_host_that_resolves_to_private_address(self, getaddrinfo):
        getaddrinfo.return_value = [
            (2, 1, 6, "", ("10.0.0.5", 80))
        ]
        with self.assertRaisesRegex(ValueError, "dirección pública"):
            validate_http_url("http://radio.example/stream")

    def test_redirect_cannot_target_local_address(self):
        handler = PublicUrlRedirectHandler()
        request = Request("https://radio.example/stream")
        with self.assertRaises(ValueError):
            handler.redirect_request(
                request, None, 302, "Found", {}, "http://127.0.0.1/admin"
            )


if __name__ == "__main__":
    unittest.main()
