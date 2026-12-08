"""Create the tables (dev only) and insert the fictional demo columns."""

from __future__ import annotations

from app.db import Base, make_engine, make_session_factory
from app.config import get_settings
from app.seed import seed_demo


def main() -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    session_factory = make_session_factory(engine)
    with session_factory() as session:
        columns = seed_demo(session, settings)
        print("seeded columns:", ", ".join(column.code for column in columns))


if __name__ == "__main__":
    main()
