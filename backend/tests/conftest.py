from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, Feed

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def session() -> Iterator[Session]:
    # In-memory SQLite: models stay portable on purpose so unit tests need no
    # running Postgres. Anything Postgres-specific gets an integration test.
    # StaticPool + check_same_thread=False: FastAPI's TestClient runs the app
    # in another thread but must see the same in-memory database.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # embeddings uses a pgvector column SQLite can't create; the embedding
    # path is covered by live smoke tests against real Postgres instead.
    tables = [t for t in Base.metadata.sorted_tables if t.name != "embeddings"]
    Base.metadata.create_all(engine, tables=tables)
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
