from app.db.models import Base
from app.db.session import engine


def init_database() -> None:
    Base.metadata.create_all(engine)


def main() -> None:
    init_database()
    print("Database tables are ready.")


if __name__ == "__main__":
    main()
