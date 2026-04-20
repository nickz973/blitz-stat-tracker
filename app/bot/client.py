import discord

from app.bot.commands.scrims import register_scrim_commands
from app.core.config import get_settings


class BlitzStatBot(discord.Client):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.tree = discord.app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        settings = get_settings()
        register_scrim_commands(self.tree)
        if settings.discord_guild_id:
            guild = discord.Object(id=int(settings.discord_guild_id))
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            self.tree.clear_commands(guild=None)
            await self.tree.sync()
            print(f"Synced {len(synced)} slash commands to guild {settings.discord_guild_id}.")
            return

        synced = await self.tree.sync()
        print(f"Synced {len(synced)} global slash commands.")


def create_bot() -> BlitzStatBot:
    return BlitzStatBot()


def main() -> None:
    settings = get_settings()
    if not settings.discord_bot_token:
        raise RuntimeError("DISCORD_BOT_TOKEN is required to start the Discord bot.")

    bot = create_bot()
    bot.run(settings.discord_bot_token)


if __name__ == "__main__":
    main()
