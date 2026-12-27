"""Optional read-only RSS headlines. Only these four public URLs are fetched."""

import re
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html import unescape
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

# Exact article hosts are independent of feed hosts. Article links are never fetched.
_FEEDS = {
    "中国新闻网": (
        "https://www.chinanews.com.cn/rss/scroll-news.xml",
        {"www.chinanews.com.cn"},
    ),
    "BBC": (
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        {"www.bbc.co.uk", "www.bbc.com"},
    ),
    "NPR": ("https://feeds.npr.org/1001/rss.xml", {"www.npr.org"}),
    "NASA": ("https://www.nasa.gov/feed/", {"www.nasa.gov", "science.nasa.gov"}),
}
_MAX_BYTES = 1024 * 1024
_TIMEOUT = 8
_POOL = ThreadPoolExecutor(max_workers=len(_FEEDS), thread_name_prefix="rss")
_LOCK = Lock()
_CACHE = {}


def register(app):
    @app.post("/api/news/preview")
    def preview(payload: dict):
        # The owner can inspect the same tool before sending a goal to a model.
        return app.state.engine.assets.invoke("root", "news", payload)

    app.state.engine.assets.attach(
        "news",
        "Search today's public RSS headlines with publisher, publication time and URL.",
        search,
        parameters={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "timezone": {
                    "type": "string",
                    "description": "IANA timezone for the publication date. Default UTC.",
                },
                "title_contains": {
                    "type": "string",
                    "maxLength": 100,
                    "description": "Optional literal substring of a headline. Empty includes all topics.",
                },
                "limit": {"type": "integer", "minimum": 1, "maximum": 8, "default": 3},
            },
        },
    )


class _RSSBuilder(ET.TreeBuilder):
    # Reject XML DTDs, leaving strings like "<!DOCTYPE html>" in an article's
    # ignored CDATA body alone. No HTML or stylesheets are interpreted.
    def doctype(self, name, pubid, system):
        raise ValueError("Unsupported XML")


def _parse(source, data):
    parser = ET.XMLParser(target=_RSSBuilder())
    channel = ET.fromstring(data.decode("utf-8-sig"), parser).find("channel")
    if channel is None:
        raise ValueError("Missing RSS channel")
    articles = []
    for item in channel.findall("item"):
        try:
            when = parsedate_to_datetime(item.findtext("pubDate", ""))
            if when.tzinfo is None:
                continue
            when = when.astimezone(UTC)
            title = " ".join(unescape(item.findtext("title", "")).split())
            link = urlsplit(item.findtext("link", "").strip())
            if (
                not title
                or "<" in title
                or ">" in title
                or link.scheme not in ("https", "http")
                or link.netloc.lower() not in _FEEDS[source][1]
                or not link.path.startswith("/")
                or len(link.path) > 440
                or re.search(r'[\s\\<>"\x00-\x1f]', link.path)
            ):
                continue
            # The selected publishers use path-based links and RSS tracking queries.
            url = "https://" + link.netloc.lower() + link.path
            articles.append((when, title[:200], url))
        except (ValueError, OverflowError, TypeError):
            continue
    return sorted(articles, reverse=True)


def _fetch(source):
    started = monotonic()
    try:
        with (
            httpx.Client(
                trust_env=True,
                follow_redirects=False,
                timeout=5,
                headers={"Accept-Encoding": "identity"},
            ) as client,
            client.stream("GET", _FEEDS[source][0]) as response,
        ):
            response.raise_for_status()
            if response.headers.get("content-encoding", "identity") != "identity":
                return [], "unsupported encoding"
            body = bytearray()
            for chunk in response.iter_raw():
                if monotonic() - started >= _TIMEOUT:
                    return [], "timeout"
                if len(body) + len(chunk) > _MAX_BYTES:
                    return [], "feed too large"
                body.extend(chunk)
        return _parse(source, body), None
    except httpx.HTTPStatusError as exc:
        return [], f"HTTP {exc.response.status_code}"
    except httpx.TimeoutException:
        return [], "timeout"
    except (httpx.HTTPError, OSError):
        return [], "unavailable"
    except (ValueError, ET.ParseError):
        return [], "invalid feed"


def _feeds():
    # One cached future per source. Concurrent callers share in-flight fetches.
    # A slow network or resolver must not hold up the other sources.
    now = monotonic()
    jobs = {}
    with _LOCK:
        for source in _FEEDS:
            stamp, job = _CACHE.get(source, (0, None))
            if job is None or (job.done() and now - stamp >= 180):
                job = _POOL.submit(_fetch, source)
                _CACHE[source] = (now, job)
            jobs[source] = job
    done, _ = wait(jobs.values(), timeout=_TIMEOUT)
    for source, job in jobs.items():
        if job not in done:
            yield source, [], "timeout"
        elif job.exception() is not None:
            yield source, [], "unavailable"
        else:
            yield source, *job.result()


def search(payload):
    if not isinstance(payload, dict) or payload.keys() - {
        "timezone",
        "title_contains",
        "limit",
    }:
        raise ValueError("Expected optional timezone, title_contains and limit")
    limit = payload.get("limit", 3)
    query = payload.get("title_contains", "")
    zone = payload.get("timezone", "UTC")
    if type(limit) is not int or not 1 <= limit <= 8:
        raise ValueError("limit must be an integer from 1 to 8")
    if not isinstance(query, str) or len(query) > 100:
        raise ValueError("title_contains must be at most 100 characters")
    if not isinstance(zone, str) or not re.fullmatch(r"[A-Za-z0-9_+/-]{1,64}", zone):
        raise ValueError("Invalid timezone")
    try:
        tz = ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Unknown IANA timezone") from None

    feeds = list(_feeds())
    now = datetime.now(tz)
    query = query.strip().casefold()
    errors, candidates, seen = {}, [], set()
    for source, rows, error in feeds:
        if error:
            errors[source] = error
            continue
        rank = 0
        for when, title, url in rows:
            local = when.astimezone(tz)
            if local.date() != now.date() or when > now:
                continue
            if url in seen:
                continue
            seen.add(url)
            if query not in title.casefold():
                continue
            candidates.append(
                (
                    rank,
                    when,
                    {
                        "source": source,
                        "title": title,
                        "published_at": local.isoformat(),
                        "url": url,
                    },
                )
            )
            rank += 1
    # Take one headline per source, newest first, before taking seconds.
    candidates.sort(key=lambda x: (x[0], -x[1].timestamp()))
    return {
        "date": now.date().isoformat(),
        "timezone": zone,
        "as_of": now.isoformat(timespec="seconds"),
        "available_today": len(seen),
        "title_contains": query,
        "items": [row for _, _, row in candidates[:limit]],
        "errors": errors,
    }
