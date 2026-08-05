from datetime import UTC, datetime

import pytest

from app.ingest.fetcher import FeedParseError, parse_feed
from tests.conftest import load_fixture


class TestParseRss2:
    def test_parses_entries_and_skips_unusable(self):
        entries = parse_feed(load_fixture("rss2.xml"))
        # Third item has an empty title -> skipped, not fatal
        assert len(entries) == 2
        assert entries[0].title == "First article title"
        assert entries[0].url == "https://example.com/articles/first?utm_source=rss"
        assert entries[0].summary == "Summary of the first article."

    def test_parses_published_date_as_utc(self):
        entries = parse_feed(load_fixture("rss2.xml"))
        assert entries[0].published_at == datetime(2026, 8, 4, 10, 30, tzinfo=UTC)


class TestParseAtom:
    def test_parses_atom_format(self):
        entries = parse_feed(load_fixture("atom.xml"))
        assert len(entries) == 1
        assert entries[0].title == "Atom entry one"
        assert entries[0].url == "https://example.org/2026/08/atom-entry-one"
        assert entries[0].published_at is not None


class TestBrokenFeed:
    def test_raises_on_unparseable_input(self):
        with pytest.raises(FeedParseError):
            parse_feed(load_fixture("broken.xml"))
