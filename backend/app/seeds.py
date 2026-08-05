"""Seed the feeds table with the verified starter set.

Idempotent upsert on URL — safe to run repeatedly.

    python -m app.seeds
"""

from sqlalchemy import select

from app.db import session_scope
from app.models import Feed

FEEDS: list[dict] = [
    # English — tech
    {"url": "https://techcrunch.com/feed", "name": "TechCrunch", "lang": "en", "category": "tech"},
    {
        "url": "https://www.theverge.com/rss/index.xml",
        "name": "The Verge",
        "lang": "en",
        "category": "tech",
    },
    {
        "url": "https://hnrss.org/frontpage?points=100",
        "name": "Hacker News (100+)",
        "lang": "en",
        "category": "tech",
    },
    {
        "url": "https://feeds.arstechnica.com/arstechnica/index",
        "name": "Ars Technica",
        "lang": "en",
        "category": "tech",
    },
    # English — world
    {
        "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "name": "BBC World",
        "lang": "en",
        "category": "world",
    },
    {
        "url": "https://www.theguardian.com/world/rss",
        "name": "Guardian World",
        "lang": "en",
        "category": "world",
    },
    {
        "url": "https://www.aljazeera.com/xml/rss/all.xml",
        "name": "Al Jazeera",
        "lang": "en",
        "category": "world",
    },
    # Turkish
    {
        "url": "https://www.aa.com.tr/tr/rss/default?cat=guncel",
        "name": "Anadolu Ajansı",
        "lang": "tr",
        "category": "gundem",
    },
    {
        "url": "https://www.hurriyet.com.tr/rss/anasayfa",
        "name": "Hürriyet",
        "lang": "tr",
        "category": "gundem",
    },
    {"url": "https://www.ntv.com.tr/gundem.rss", "name": "NTV", "lang": "tr", "category": "gundem"},
    {
        "url": "https://www.trthaber.com/sondakika.rss",
        "name": "TRT Haber",
        "lang": "tr",
        "category": "gundem",
    },
    # English about Turkey — pairs with Turkish sources for cross-language dedup cases
    {
        "url": "https://www.dailysabah.com/rss/turkey",
        "name": "Daily Sabah (Turkey)",
        "lang": "en",
        "category": "turkey",
    },
]


def seed_feeds() -> tuple[int, int]:
    created = updated = 0
    with session_scope() as session:
        for spec in FEEDS:
            feed = session.execute(select(Feed).where(Feed.url == spec["url"])).scalar_one_or_none()
            if feed is None:
                session.add(Feed(**spec))
                created += 1
            else:
                feed.name = spec["name"]
                feed.lang = spec["lang"]
                feed.category = spec["category"]
                updated += 1
    return created, updated


if __name__ == "__main__":
    created, updated = seed_feeds()
    print(f"feeds seeded: {created} created, {updated} updated")
