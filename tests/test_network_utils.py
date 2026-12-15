import unittest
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

    def test_accepts_public_ip_address(self):
        self.assertEqual(
            validate_http_url("https://93.184.216.34/stream"),
            "https://93.184.216.34/stream"
        )

    def test_rejects_private_ip_address(self):
        with self.assertRaisesRegex(ValueError, "dirección pública"):
            validate_http_url("http://10.0.0.5/stream")

    def test_redirect_cannot_target_local_address(self):
        handler = PublicUrlRedirectHandler()
        request = Request("https://radio.example/stream")
        with self.assertRaises(ValueError):
            handler.redirect_request(
                request, None, 302, "Found", {}, "http://127.0.0.1/admin"
            )


if __name__ == "__main__":
    unittest.main()
