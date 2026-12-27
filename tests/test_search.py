"""Web search uses fake credentials and MockTransport here. No network calls."""

import json
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import httpx

from integrations import search
from mimico.assets import Assets
from mimico.store import Store

KEY = "test-subscription-key"
HIT = {"title": "A title", "url": "https://example.org/read"}


class WebSearchTests(TestCase):
    def setUp(self):
        self.env = {}
        self.requests = []
        self.options = []
        self.response = httpx.Response(200, json=[])
        client = httpx.Client

        def reply(request):
            self.requests.append(request)
            if isinstance(self.response, Exception):
                raise self.response
            return self.response

        def offline(**options):
            self.options.append(options)
            return client(transport=httpx.MockTransport(reply), **options)

        for obj, name, replacement in [
            (search.os, "getenv", self.env.get),
            (httpx, "Client", offline),
        ]:
            override = patch.object(obj, name, replacement)
            override.start()
            self.addCleanup(override.stop)
        self.service = search.WebSearch()

    def test_registration_is_opt_in_and_cannot_shadow_custom_tools(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        store = Store(home.name)
        assets = Assets(store)
        app = SimpleNamespace(
            state=SimpleNamespace(engine=SimpleNamespace(assets=assets))
        )
        assets.attach("existing", "Test", lambda payload: {})
        search.register(app)
        service = app.state.web_search
        self.assertFalse(service.status()["enabled"])
        self.assertEqual([a["name"] for a in assets.catalog("root")], ["existing"])
        before = assets.external
        self.assertEqual(service.configure("mwmbl")["provider"], "mwmbl")
        self.assertNotIn("web_search", before)
        cap = next(x for x in assets.catalog("root") if x["name"] == "web_search")
        self.assertEqual(cap["parameters"]["required"], ["q"])
        with self.assertRaises(ValueError):
            assets.invoke("child", "web_search", {"q": "restricted"})
        old = assets.external
        service.configure("off")
        self.assertIn("web_search", old)
        self.assertNotIn("web_search", assets.external)
        with store.db(True) as db:
            db.execute(
                "INSERT INTO versions(name,kind,active) VALUES ('web_search','tool',1)"
            )
        with self.assertRaises(ValueError):
            service.configure("brave", KEY)
        self.assertFalse(service.status()["enabled"])
        self.assertEqual(list(assets.external), ["existing"])
        self.assertFalse(self.requests)

    def test_switching_is_atomic_and_keys_never_appear_in_status(self):
        self.assertEqual(self.service.status()["provider"], "off")
        with self.assertRaises(ValueError):
            self.service.search({"q": "offline"})
        status = self.service.configure("brave", KEY)
        self.assertNotIn(KEY, json.dumps(status))
        self.assertTrue(status["enabled"])
        for provider, key in [
            ("invalid", KEY),
            ("searxng", ""),
            ("mwmbl", KEY),
            ("tavily", ""),
            ("brave", "key\r\n" + KEY),
        ]:
            with self.assertRaises(ValueError) as err:
                self.service.configure(provider, key)
            self.assertNotIn(KEY, str(err.exception))
            self.assertEqual(self.service.status(), status)
        self.service.configure("off")
        self.assertFalse(self.service._key)
        self.assertFalse(self.requests)

    def test_mwmbl_text_attribution_and_throttle(self):
        self.response = httpx.Response(
            200,
            json=[
                {
                    "url": "http://www.example.com/",
                    "title": [{"value": "Public "}, {"value": "web", "is_bold": True}],
                    "extract": [{"value": "A &amp; B"}],
                },
                HIT,
            ],
        )
        self.service.configure("mwmbl")
        out = self.service.search({"q": "web", "limit": 1})
        req = self.requests[0]
        self.assertEqual(str(req.url), "https://api.mwmbl.org/search/?s=web")
        self.assertNotIn("authorization", req.headers)
        self.assertIn("CC BY-NC-SA 4.0", out["attribution"])
        self.assertEqual(
            out["items"],
            [
                {
                    "url": "http://www.example.com/",
                    "title": "Public web",
                    "snippet": "A & B",
                }
            ],
        )
        self.service.configure("off")
        self.service.configure("mwmbl")
        with self.assertRaisesRegex(ValueError, "limit"):
            self.service.search({"q": "another"})
        self.assertEqual(len(self.requests), 1)

    def test_searxng_admin_endpoint_and_plain_results(self):
        for url in [
            "http://example.net",
            "https://user:pass@host/",
            "https://host/path?key=demo",
            "file:///secret",
            "https://host:bad",
        ]:
            self.env["MIMICO_SEARXNG_URL"] = url
            self.assertFalse(search.WebSearch().status()["enabled"])
        self.env["MIMICO_SEARXNG_URL"] = "http://127.0.0.1:9090/proxy/"
        service = search.WebSearch()
        self.assertEqual(service.status()["provider"], "searxng")
        self.assertNotIn("127.0.0.1", json.dumps(service.status()))
        self.response = httpx.Response(
            200,
            json={
                "results": [
                    dict(HIT, content="<b>Example</b>  page"),
                    HIT,
                    {"url": "javascript:alert(0)", "title": "Invalid"},
                    dict(HIT, url="https://user:pw@example.org/"),
                ]
            },
        )
        result = service.search({"q": "a b&c"})
        req = self.requests[0]
        self.assertEqual(req.url.path, "/proxy/search")
        self.assertEqual(dict(req.url.params), {"q": "a b&c", "format": "json"})
        self.assertFalse(self.options[0]["trust_env"])
        self.assertEqual(result["items"], [dict(HIT, snippet="Example page")])

    def test_paid_provider_contracts_and_isolation(self):
        self.service.configure("brave", KEY)
        self.response = httpx.Response(
            200,
            json={
                "web": {
                    "results": [
                        dict(HIT, description="short"),
                        dict(HIT, url="https://other.org", title=KEY),
                    ]
                }
            },
        )
        out = self.service.search({"q": "public", "limit": 2})
        self.assertEqual(out["items"], [dict(HIT, snippet="short")])
        req = self.requests[0]
        self.assertEqual(req.method, "GET")
        self.assertEqual(req.url.host, "api.search.brave.com")
        self.assertEqual(req.url.params["count"], "2")
        self.assertNotIn(KEY, str(req.url))
        self.assertEqual(req.headers["X-Subscription-Token"], KEY)
        self.assertFalse(self.options[0]["trust_env"])
        self.env["MIMICO_SEARCH_TRUST_ENV"] = "1"
        self.service.configure("tavily", "second-test-key")
        self.response = httpx.Response(
            200, json={"results": [dict(HIT, content="sample")]}
        )
        out = self.service.search({"q": "public"})
        req = self.requests[1]
        self.assertEqual(out["items"][0]["snippet"], "sample")
        self.assertEqual(req.method, "POST")
        self.assertEqual(str(req.url), "https://api.tavily.com/search")
        self.assertEqual(req.headers["authorization"], "Bearer second-test-key")
        self.assertNotIn("X-Subscription-Token", req.headers)
        self.assertTrue(self.options[1]["trust_env"])
        self.assertEqual(
            json.loads(req.content),
            {
                "query": "public",
                "max_results": 5,
                "search_depth": "basic",
            },
        )

    def test_untrusted_input_cannot_override_provider_or_include_key(self):
        self.service.configure("tavily", KEY)
        for payload in [
            None,
            [],
            {},
            {"q": "   "},
            {"q": "x" * 301},
            {"q": KEY},
            {"q": "a", "limit": -1},
            {"q": "a", "limit": 9},
            {"q": "a", "limit": True},
            {"q": "a", "url": "https://other.invalid"},
            {"q": "a", "key": KEY},
            {"q": "a", "provider": "brave"},
        ]:
            with self.assertRaises(ValueError):
                self.service.search(payload)
        self.assertFalse(self.requests)

    def test_errors_are_bounded_sanitized_and_never_retried(self):
        self.service.configure("tavily", KEY)
        for index, response in enumerate(
            [
                httpx.Response(302, headers={"location": "https://other.invalid"}),
                httpx.Response(403, text=KEY),
                httpx.Response(200, text=KEY),
                httpx.Response(200, json={"error": KEY}),
                httpx.Response(200, content=b"x" * (search._MAX_BYTES + 1)),
                httpx.ReadTimeout(KEY),
                httpx.ConnectError(KEY),
            ]
        ):
            self.response = response
            with self.assertRaises(ValueError) as err:
                self.service.search({"q": "public"})
            self.assertNotIn(KEY, str(err.exception))
            self.assertEqual(len(self.requests), index + 1)
            self.assertFalse(self.options[-1]["follow_redirects"])
