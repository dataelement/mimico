"""Offline checks for the optional, read-only news integration."""

from datetime import UTC, datetime
from unittest import TestCase
from unittest.mock import Mock, patch

import httpx

from integrations import news


class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 1, 2, 0, 30, tzinfo=UTC).astimezone(tz)


def item(title, link, date="Fri, 02 Jan 2026 00:12:00 GMT"):
    return (
        f"<item><title><![CDATA[{title}]]></title><link>{link}</link>"
        f"<pubDate>{date}</pubDate></item>"
    )


def rss(*rows):
    return ("<rss><channel>" + "".join(rows) + "</channel></rss>").encode()


class NewsTests(TestCase):
    def setUp(self):
        self.urls = {url: name for name, (url, _) in news._FEEDS.items()}
        self.responses = {}
        self.requests = []
        client = httpx.Client

        def respond(request):
            self.requests.append(request)
            source = self.urls[str(request.url)]
            body = self.responses.get(source, rss())
            if isinstance(body, Exception):
                raise body
            if isinstance(body, httpx.Response):
                return body
            return httpx.Response(200, stream=httpx.ByteStream(body))

        def offline(**options):
            return client(transport=httpx.MockTransport(respond), **options)

        for obj, key, value in (
            (news, "_CACHE", {}),
            (news, "datetime", Clock),
            (httpx, "Client", offline),
        ):
            override = patch.object(obj, key, value)
            override.start()
            self.addCleanup(override.stop)

    def test_register_and_round_robin(self):
        app = Mock()
        news.register(app)
        name, _description, handler = app.state.engine.assets.attach.call_args.args
        self.assertEqual(name, "news")
        self.assertIn(
            "timezone",
            app.state.engine.assets.attach.call_args.kwargs["parameters"]["properties"],
        )
        self.responses["BBC"] = rss(
            item("New Moon", "http://www.bbc.co.uk/a?at_source=rss#top"),
            item("Duplicate", "https://www.bbc.co.uk/a"),
            item("Second", "https://www.bbc.com/b", "Fri, 02 Jan 2026 00:10:00 GMT"),
        )
        self.responses["NPR"] = rss(
            item("NPR", "https://www.npr.org/n", "Thu, 01 Jan 2026 19:08:00 -0500")
        )
        self.responses["中国新闻网"] = rss(
            item(
                "本地新闻",
                "http://www.chinanews.com.cn/c",
                "Fri, 02 Jan 2026 08:03:00 +0800",
            )
        )
        result = handler({})
        self.assertEqual(result["errors"], {})
        self.assertEqual(result["timezone"], "UTC")
        self.assertEqual(result["date"], "2026-01-02")
        self.assertEqual(
            [x["source"] for x in result["items"]], ["BBC", "NPR", "中国新闻网"]
        )
        self.assertEqual(result["items"][0]["url"], "https://www.bbc.co.uk/a")
        self.assertEqual(
            result["items"][1]["published_at"], "2026-01-02T00:08:00+00:00"
        )
        self.assertEqual(len(handler({"limit": 8})["items"]), 4)
        self.assertEqual(len(handler({"title_contains": "mOoN"})["items"]), 1)
        filtered = handler({"title_contains": "not present"})
        self.assertEqual(filtered["available_today"], 4)
        self.assertEqual(filtered["items"], [])
        self.assertEqual(len(self.requests), len(self.urls))

    def test_day_boundary_future_records_and_no_results(self):
        self.responses["BBC"] = rss(
            item("Yesterday", "https://www.bbc.com/a", "Thu, 01 Jan 2026 16:00:00 GMT"),
            item("Future", "https://www.bbc.com/b", "Fri, 02 Jan 2026 00:30:01 GMT"),
            item("Unknown", "https://www.bbc.com/c", "invalid date"),
            item("No offset", "https://www.bbc.com/d", "Fri, 02 Jan 2026 00:10:00"),
        )
        self.assertEqual(news.search({})["items"], [])
        local = news.search({"timezone": "Asia/Shanghai"})["items"]
        self.assertEqual([x["title"] for x in local], ["Yesterday"])
        self.assertEqual(local[0]["published_at"], "2026-01-02T00:00:00+08:00")
        self.assertEqual(
            news.search({"timezone": "America/New_York"})["date"], "2026-01-01"
        )

    def test_public_fixed_gets_only_and_partial_failures(self):
        self.responses = {
            "中国新闻网": httpx.ConnectError("private proxy details"),
            "BBC": httpx.Response(
                302, headers={"location": "https://redirect.invalid/"}
            ),
            "NPR": b"x" * (news._MAX_BYTES + 1),
            "NASA": rss(
                item("A planet", "https://science.nasa.gov/planet").replace(
                    "</item>",
                    "<description><![CDATA[<!DOCTYPE html><script>text</script>]]></description></item>",
                )
            ),
        }
        result = news.search({"title_contains": "Private keyword"})
        self.assertEqual(result["items"], [])
        self.assertEqual(
            result["errors"],
            {
                "中国新闻网": "unavailable",
                "BBC": "HTTP 302",
                "NPR": "feed too large",
            },
        )
        self.assertEqual(news.search({})["items"][0]["title"], "A planet")
        self.assertCountEqual([str(r.url) for r in self.requests], self.urls)
        for r in self.requests:
            self.assertEqual(r.method, "GET")
            self.assertEqual(r.content, b"")
            self.assertNotIn("authorization", r.headers)
            self.assertNotIn("cookie", r.headers)
            self.assertNotIn("Private keyword", str(r.headers))

    def test_xml_and_untrusted_fields(self):
        self.responses["BBC"] = b'<!DOCTYPE rss [<!ENTITY x "x">]>' + rss()
        self.responses["NPR"] = b"<rss>"
        self.responses["NASA"] = httpx.ReadTimeout("private details")
        self.responses["中国新闻网"] = rss(
            item("Bad host", "https://www.chinanews.com.cn.invalid/a"),
            item("Userinfo", "https://www.chinanews.com.cn@other.invalid/a"),
            item("Bad scheme", "javascript:void(0)"),
            item("<script>bad</script>", "https://www.chinanews.com.cn/1"),
        )
        result = news.search({})
        self.assertEqual(result["items"], [])
        self.assertEqual(
            result["errors"],
            {
                "BBC": "invalid feed",
                "NPR": "invalid feed",
                "NASA": "timeout",
            },
        )

    def test_invalid_payload_never_makes_requests(self):
        for payload in [
            None,
            [],
            {"url": "https://example.invalid/"},
            {"limit": True},
            {"limit": 0},
            {"limit": 9},
            {"title_contains": 1},
            {"title_contains": "x" * 101},
            {"timezone": "../etc/localtime"},
            {"timezone": "Invalid/Zone"},
        ]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                news.search(payload)
        self.assertFalse(self.requests)

    def test_cache_expiry(self):
        with patch.object(news, "monotonic", return_value=100):
            news.search({})
            news.search({"limit": 1})
        self.assertEqual(len(self.requests), len(self.urls))
        with patch.object(news, "monotonic", return_value=300):
            news.search({})
        self.assertEqual(len(self.requests), 2 * len(self.urls))
