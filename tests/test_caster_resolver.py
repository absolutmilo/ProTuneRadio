import io
import json
import unittest
from unittest.mock import patch

from caster_resolver import is_casterfm_page, resolve_casterfm_page


class CasterResolverTests(unittest.TestCase):
    def test_caster_domain_matching_is_exact_or_subdomain(self):
        self.assertTrue(is_casterfm_page("https://station.ismyradio.com"))
        self.assertTrue(is_casterfm_page("https://caster.fm"))
        self.assertFalse(is_casterfm_page("https://caster.fm.attacker.example"))
        self.assertFalse(is_casterfm_page("https://example.com/?next=caster.fm"))

    @patch("caster_resolver.validate_http_url", side_effect=lambda url: url)
    @patch("caster_resolver.open_public_url")
    def test_resolves_valid_casterfm_account(self, open_url, validate_url):
        account = {
            "streaming_server": {"domain": "stream.example.net"},
            "streaming_server_port": 8080,
            "channels": [{
                "streaming_server_mountpoint": "live",
                "name": "Test Radio",
                "genre": "Jazz",
                "country": "CO"
            }],
            "subscription": {"protected_stream": True}
        }
        encoded_account = json.dumps(account, separators=(",", ":"))
        html = (
            "window.casterfmCloud.account = JSON.parse('"
            + encoded_account
            + "')"
        ).encode("utf-8")
        open_url.return_value = io.BytesIO(html)

        result = resolve_casterfm_page("https://station.ismyradio.com")

        self.assertIsNotNone(result)
        self.assertEqual(result["name"], "Test Radio")
        self.assertEqual(result["stream_base"], "http://stream.example.net:8080/live")
        validate_url.assert_any_call("https://station.ismyradio.com")
        validate_url.assert_any_call("http://stream.example.net:8080/live")

    def test_rejects_non_caster_pages_without_network_access(self):
        with patch("caster_resolver.open_public_url") as open_url:
            self.assertIsNone(resolve_casterfm_page("https://example.com"))
            open_url.assert_not_called()


if __name__ == "__main__":
    unittest.main()
