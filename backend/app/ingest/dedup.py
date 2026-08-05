"""URL normalization and hashing — the dedup gate's pure logic.

Feeds re-serve old items on every poll and the same story arrives with
varying tracking params. Normalizing before hashing keeps one canonical
identity per article; the DB's unique constraint on the hash does the
actual enforcement.
"""

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Params that never change identity: analytics/tracking junk.
_TRACKING_PARAMS = re.compile(
    r"^(utm_\w+|fbclid|gclid|igshid|mc_cid|mc_eid|ref|cmpid|ocid)$", re.IGNORECASE
)


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())

    scheme = parts.scheme.lower() or "https"
    netloc = parts.netloc.lower()
    # Strip default ports
    if (scheme == "https" and netloc.endswith(":443")) or (
        scheme == "http" and netloc.endswith(":80")
    ):
        netloc = netloc.rsplit(":", 1)[0]

    path = parts.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    query_pairs = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not _TRACKING_PARAMS.match(k)
    ]
    query = urlencode(sorted(query_pairs))

    # Fragment dropped: never part of the resource identity.
    return urlunsplit((scheme, netloc, path, query, ""))


def url_hash(url: str) -> str:
    return hashlib.sha256(normalize_url(url).encode("utf-8")).hexdigest()


def content_hash(title: str, content: str | None) -> str:
    """Identity of the article *text* — keys the LLM-result cache so the same
    story syndicated through several feeds is enriched once."""
    normalized = " ".join(f"{title} {content or ''}".lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
