"""Read a fixed public feed for hosted world headlines."""

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx


WORLD_FEED = "https://feeds.bbci.co.uk/news/world/rss.xml"
WORLD_NEWS_TOOL = {
    "type": "function",
    "function": {
        "name": "world_news",
        "description": "Fetch current BBC World headlines with timestamps and source links.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
    },
}


def world_news():
    unavailable = {"status": "unavailable", "source": "BBC News"}
    try:
        with httpx.Client(timeout=7, follow_redirects=False, trust_env=False) as client:
            with client.stream("GET", WORLD_FEED) as response:
                response.raise_for_status()
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 256_000:
                        return unavailable
        if b"<!DOCTYPE" in body.upper():
            return unavailable
        feed = ElementTree.fromstring(body)
    except (httpx.HTTPError, ElementTree.ParseError):
        return unavailable

    now = datetime.now(timezone.utc)
    earliest = now - timedelta(hours=48)
    stories = []
    for item in feed.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        url = (item.findtext("link") or "").strip()
        try:
            publisher = urlsplit(url)
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (ValueError, OverflowError):
            continue
        if (not title or publisher.scheme != "https" or publisher.netloc not in
                {"www.bbc.com", "www.bbc.co.uk"} or not publisher.path.startswith("/news/") or
                published.tzinfo is None or not earliest <= published <= now + timedelta(minutes=10)):
            continue
        stories.append({"title": title[:300], "url": url[:600], "published": published.isoformat()})
        if len(stories) == 8:
            break
    return {"status": "ok", "source": "BBC News", "stories": stories} if stories else unavailable
