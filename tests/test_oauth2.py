"""No real network or credentials. Exercise the OAuth 2 adapter in isolation."""

import base64
import hashlib
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from integrations import http_tools, oauth2

CONFIG = {
    "authorization_url": "https://login.example.org/oauth/authorize",
    "token_url": "https://auth.example.org/oauth/token",
    "client_auth": "basic",
    "scopes": ["read:data", "offline.access"],
}
REDIRECT = "http://127.0.0.1:3000/oauth/callback/test"
CLIENT = "test:id"
SECRET = "test+secret/="
TOKEN = {"token_type": "Bearer", "access_token": "token"}


class OAuthAdapter(unittest.TestCase):
    def setUp(self):
        self.transport = self.enterContext(patch("mimico.egress.PublicHTTPSConnection"))
        self.client = self.transport.return_value
        self.response = self.client.getresponse.return_value
        self.response.status = 200
        self.reply()
        self.clock = self.enterContext(
            patch("integrations.oauth2.time.time", return_value=100)
        )
        self.verifier = oauth2.begin(CONFIG, CLIENT, REDIRECT, "state")[1]

    def reply(self, **values):
        self.response.read.return_value = json.dumps({**TOKEN, **values}).encode()

    def exchange(self, secret=SECRET, **patches):
        return oauth2.exchange(
            {**CONFIG, **patches}, CLIENT, secret, REDIRECT, "code+&", self.verifier
        )

    def posted(self):
        args, kwargs = self.client.request.call_args
        self.assertEqual(args, ("POST", "/oauth/token"))
        self.assertEqual(
            kwargs["headers"]["Content-Type"], "application/x-www-form-urlencoded"
        )
        return kwargs["headers"], parse_qs(kwargs["body"].decode())

    def test_authorization_uses_a_fresh_pkce_verifier(self):
        url, verifier = oauth2.begin(CONFIG, CLIENT, REDIRECT, "random-state")
        self.assertNotEqual(verifier, self.verifier)
        self.assertRegex(verifier, r"^[A-Za-z0-9._~-]{43,128}$")
        self.assertNotIn(verifier, url)
        self.assertEqual(url.split("?")[0], CONFIG["authorization_url"])
        digest = hashlib.sha256(verifier.encode()).digest()
        self.assertEqual(
            parse_qs(urlsplit(url).query),
            {
                "state": ["random-state"],
                "response_type": ["code"],
                "client_id": [CLIENT],
                "scope": ["read:data offline.access"],
                "redirect_uri": [REDIRECT],
                "code_challenge_method": ["S256"],
                "code_challenge": [
                    base64.urlsafe_b64encode(digest).decode().rstrip("=")
                ],
            },
        )
        url, _ = oauth2.begin({**CONFIG, "scopes": []}, CLIENT, REDIRECT, "s")
        self.assertNotIn("scope", parse_qs(urlsplit(url).query))
        self.transport.assert_not_called()

    def test_resource_cannot_return_current_or_new_tokens_to_the_model(self):
        grant = {
            "client_secret": SECRET,
            "tokens": {
                "access_token": "current-credential",
                "refresh_token": "current-refresh",
            },
        }
        spec = {
            "method": "GET",
            "url": "https://api.example.org/records",
            "oauth2": CONFIG,
        }
        self.response.read.return_value = (
            b'{"data":[{"refresh_token":"new-secret","count":4}]}'
        )
        result = http_tools._request(spec, grant, {})
        self.assertEqual(
            result["data"]["data"][0], {"refresh_token": "[withheld]", "count": 4}
        )
        self.response.read.return_value = b'{"echo":"current-refresh"}'
        self.assertIn("withheld", http_tools._request(spec, grant, {})["error"])

    def test_invalid_proposals_and_client_credentials_never_connect(self):
        for values in (
            {"authorization_url": CONFIG["token_url"]},
            {
                "authorization_url": "https://login.example.org",
                "token_url": "https://login.example.org/",
            },
            {"token_url": "http://auth.example.org/token"},
            {"token_url": "https://127.0.0.1/token"},
            {"authorization_url": "https://login.example.org/authorize?state=x"},
            {"client_secret": SECRET},
            {"client_auth": "other"},
            {"scopes": ["a", "a"]},
            {"scopes": ["read write"]},
            {"scopes": ["a\n"]},
        ):
            with (
                self.subTest(values=values),
                self.assertRaises(oauth2.OAuthError) as error,
            ):
                self.exchange(**values)
            self.assertNotIn(SECRET, str(error.exception))
        with self.assertRaises(oauth2.OAuthError):
            self.exchange(client_auth="none")
        with self.assertRaises(oauth2.OAuthError):
            self.exchange(secret="")
        with self.assertRaises(oauth2.OAuthError):
            oauth2.refresh(CONFIG, CLIENT, SECRET, {"refresh_token": ""})
        self.transport.assert_not_called()

    def test_exchange_basic_secret_never_in_form(self):
        self.reply(
            token_type="bEaReR",
            scope="offline.access read:data",
            expires_in="3600",
            refresh_token="old",
            id_token="not retained",
        )
        tokens = self.exchange()
        self.transport.assert_called_once_with("auth.example.org", timeout=15)
        headers, form = self.posted()
        pair = base64.b64encode(b"test%3Aid:test%2Bsecret%2F%3D").decode()
        self.assertEqual(headers["Authorization"], "Basic " + pair)
        self.assertEqual(
            form,
            {
                "grant_type": ["authorization_code"],
                "code": ["code+&"],
                "code_verifier": [self.verifier],
                "redirect_uri": [REDIRECT],
            },
        )
        self.assertEqual(
            tokens,
            {
                "access_token": "token",
                "refresh_token": "old",
                "expires_at": 3700,
                "refresh_at": 3640,
            },
        )
        self.client.close.assert_called_once()

    def test_post_and_public_clients(self):
        for auth, secret in (("post", SECRET), ("none", "")):
            tokens = self.exchange(secret=secret, client_auth=auth)
            headers, form = self.posted()
            self.assertNotIn("Authorization", headers)
            self.assertEqual(form["client_id"], [CLIENT])
            self.assertEqual(form.get("client_secret"), [secret] if secret else None)
            self.assertIsNone(tokens["expires_at"])
            self.assertEqual(tokens["refresh_token"], "")
            self.assertFalse(oauth2.needs_refresh(tokens))

    def test_short_expiry_and_refresh_rotation(self):
        self.reply(refresh_token="old", expires_in=10)
        first = self.exchange()
        self.assertFalse(oauth2.needs_refresh(first))
        self.clock.return_value = 109
        self.assertTrue(oauth2.needs_refresh(first))
        self.reply(refresh_token="rotated", access_token="next", expires_in=600)
        second = oauth2.refresh(CONFIG, CLIENT, SECRET, first)
        self.assertEqual(
            self.posted()[1],
            {"grant_type": ["refresh_token"], "refresh_token": ["old"]},
        )
        self.assertEqual(second["access_token"], "next")
        self.assertEqual(second["refresh_token"], "rotated")
        self.assertEqual(second["expires_at"], 709)
        self.reply()
        third = oauth2.refresh(CONFIG, CLIENT, SECRET, second)
        self.assertEqual(self.posted()[1]["refresh_token"], ["rotated"])
        self.assertEqual(third["refresh_token"], "rotated")
        self.assertEqual(first["refresh_token"], "old")

    def test_reject_bad_or_excessive_token_responses(self):
        for values in (
            {"token_type": "mac"},
            {"scope": "read:data offline.access write"},
            {"scope": "read:data"},
            {"error": SECRET},
            {"access_token": SECRET},
            {"access_token": self.verifier},
            {"access_token": "a\r\nb"},
            {"refresh_token": "token"},
            {"expires_in": -1},
            {"expires_in": False},
        ):
            self.reply(**values)
            with (
                self.subTest(values=values),
                self.assertRaises(oauth2.OAuthError) as error,
            ):
                self.exchange()
            self.assertFalse(error.exception.temporary)
            self.assertNotIn(SECRET, str(error.exception))
        for raw in (
            b"not JSON",
            b'["token"]',
            b'{"access_token":"first","access_token":"second","token_type":"bearer"}',
            b" " * 65536 + b"{}",
        ):
            self.response.read.return_value = raw
            with self.assertRaises(oauth2.OAuthError):
                self.exchange()
            self.response.read.assert_called_with(65537)

    def test_failures_do_not_leak_or_retry(self):
        self.response.read.return_value = SECRET.encode()
        for n, status in enumerate((307, 400, 401, 408, 429, 503), 1):
            self.response.status = status
            with (
                self.subTest(status=status),
                self.assertRaises(oauth2.OAuthError) as error,
            ):
                self.exchange()
            self.assertEqual(error.exception.temporary, status in (408, 429, 503))
            self.assertNotIn(SECRET, str(error.exception))
            self.assertEqual(self.client.request.call_count, n)
            self.response.read.assert_not_called()
        self.client.request.side_effect = OSError(SECRET)
        with self.assertRaises(oauth2.OAuthError) as error:
            self.exchange()
        self.assertTrue(error.exception.temporary)
        self.assertNotIn(SECRET, str(error.exception))
        self.assertEqual(self.client.request.call_count, 7)
