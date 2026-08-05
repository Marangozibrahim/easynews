from datetime import UTC, datetime

from sqlalchemy import select

from app.ingest.fetcher import FeedEntry
from app.ingest.service import ingest_entries, record_poll_failure, record_poll_success
from app.models import Article


def make_entry(url: str, title: str = "Title") -> FeedEntry:
    return FeedEntry(
        url=url, title=title, summary="s", published_at=datetime(2026, 8, 4, tzinfo=UTC)
    )


class TestIngestEntries:
    def test_inserts_new_entries(self, session, feed):
        new = ingest_entries(session, feed, [make_entry("https://ex.com/a")])
        assert len(new) == 1
        assert new[0].status == "pending"
        assert new[0].lang == feed.lang

    def test_skips_already_seen(self, session, feed):
        entry = make_entry("https://ex.com/a")
        ingest_entries(session, feed, [entry])
        new = ingest_entries(session, feed, [entry])
        assert new == []
        count = len(session.execute(select(Article)).scalars().all())
        assert count == 1

    def test_dedups_url_variants_within_batch(self, session, feed):
        entries = [
            make_entry("https://ex.com/a?utm_source=rss"),
            make_entry("https://ex.com/a"),
        ]
        new = ingest_entries(session, feed, entries)
        assert len(new) == 1

    def test_mixed_batch_inserts_only_unseen(self, session, feed):
        ingest_entries(session, feed, [make_entry("https://ex.com/a")])
        new = ingest_entries(
            session, feed, [make_entry("https://ex.com/a"), make_entry("https://ex.com/b")]
        )
        assert [a.url for a in new] == ["https://ex.com/b"]


class TestPollHealth:
    def test_success_resets_failures_and_stores_caching_headers(self, session, feed):
        feed.consecutive_failures = 3
        feed.last_error = "boom"
        record_poll_success(session, feed, etag='W/"abc"', last_modified="Mon, 03 Aug")
        assert feed.consecutive_failures == 0
        assert feed.last_error is None
        assert feed.etag == 'W/"abc"'
        assert feed.last_success_at is not None

    def test_failure_increments_counter_and_keeps_message(self, session, feed):
        record_poll_failure(session, feed, "timeout")
        record_poll_failure(session, feed, "timeout again")
        assert feed.consecutive_failures == 2
        assert feed.last_error == "timeout again"
