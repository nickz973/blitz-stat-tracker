import argparse

from sqlalchemy import select

from app.db.models import Team
from app.db.session import SessionLocal


def create_test_team(name: str = "Test Team", discord_guild_id: str | None = None) -> Team:
    with SessionLocal() as db:
        existing = db.scalar(select(Team).where(Team.name == name))
        if existing is not None:
            return existing

        team = Team(name=name, discord_guild_id=discord_guild_id)
        db.add(team)
        db.commit()
        db.refresh(team)
        return team


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a development test team.")
    parser.add_argument("--name", default="Test Team")
    parser.add_argument("--discord-guild-id", default=None)
    args = parser.parse_args()

    team = create_test_team(name=args.name, discord_guild_id=args.discord_guild_id)
    print(f"Created or found team: {team.id} {team.name}")


if __name__ == "__main__":
    main()
