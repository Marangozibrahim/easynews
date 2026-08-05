from app.ingest.dedup import content_hash, normalize_url, url_hash


class TestNormalizeUrl:
    def test_strips_tracking_params(self):
        assert (
            normalize_url("https://ex.com/a?utm_source=rss&utm_medium=feed&fbclid=x")
            == "https://ex.com/a"
        )

    def test_keeps_meaningful_params(self):
        assert normalize_url("https://ex.com/a?id=42") == "https://ex.com/a?id=42"

    def test_sorts_params_for_stability(self):
        assert normalize_url("https://ex.com/a?b=2&a=1") == normalize_url(
            "https://ex.com/a?a=1&b=2"
        )

    def test_drops_fragment(self):
        assert normalize_url("https://ex.com/a#section") == "https://ex.com/a"

    def test_lowercases_host_not_path(self):
        assert normalize_url("HTTPS://Ex.COM/Article") == "https://ex.com/Article"

    def test_strips_default_port(self):
        assert normalize_url("https://ex.com:443/a") == "https://ex.com/a"

    def test_strips_trailing_slash_except_root(self):
        assert normalize_url("https://ex.com/a/") == "https://ex.com/a"
        assert normalize_url("https://ex.com/") == "https://ex.com/"


class TestHashes:
    def test_url_hash_stable_across_variants(self):
        assert url_hash("https://ex.com/a?utm_source=x") == url_hash("https://ex.com/a")

    def test_url_hash_differs_for_different_urls(self):
        assert url_hash("https://ex.com/a") != url_hash("https://ex.com/b")

    def test_content_hash_ignores_whitespace_and_case(self):
        assert content_hash("Title", "Some   body\ntext") == content_hash("title", "some body text")

    def test_content_hash_differs_on_content(self):
        assert content_hash("Title", "body one") != content_hash("Title", "body two")

    def test_content_hash_handles_none_content(self):
        assert content_hash("Title", None) == content_hash("Title", "")
