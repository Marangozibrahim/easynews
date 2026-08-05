from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models import Base, Feed

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def session() -> Iterator[Session]:
    # In-memory SQLite: models stay portable on purpose so unit tests need no
    # running Postgres. Anything Postgres-specific gets an integration test.
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as s:
        yield s


@pytest.fixture
def feed(session: Session) -> Feed:
    f = Feed(url="https://example.com/rss", name="Example", lang="en")
    session.add(f)
    session.flush()
    return f


def load_fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()
