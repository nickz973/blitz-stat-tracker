import discord
from discord import app_commands
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from app.bot.formatting import (
    format_comparison,
    format_leaderboard,
    format_player_report,
    format_team_report,
)
from app.bot.services import (
    BotServiceError,
    compare_players_for_guild,
    leaderboard_for_guild,
    player_report_for_guild,
    register_team_for_guild,
    scrim_name_choices_for_guild,
    team_report_for_guild,
    upload_scrim_replay_batch,
)
from app.db.session import SessionLocal
from app.services.uploads import UploadValidationError


def register_scrim_commands(tree: app_commands.CommandTree) -> None:
    tree.add_command(register_team)
    tree.add_command(upload_scrims)
    tree.add_command(player)
    tree.add_command(team_report)
    tree.add_command(leaderboard)
    tree.add_command(compare)


async def send_error(interaction: discord.Interaction, message: str) -> None:
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


async def scrim_name_autocomplete(
    interaction: discord.Interaction,
    current: str,
) -> list[app_commands.Choice[str]]:
    try:
        with SessionLocal() as db:
            names = scrim_name_choices_for_guild(
                db=db,
                discord_guild_id=interaction.guild_id,
                search=current,
            )
    except BotServiceError:
        return []
    return [app_commands.Choice(name=name, value=name) for name in names[:25]]


@app_commands.command(name="register-team", description="Link this Discord server to a team.")
@app_commands.checks.has_permissions(manage_guild=True)
async def register_team(interaction: discord.Interaction, team_name: str) -> None:
    await interaction.response.defer(thinking=True, ephemeral=True)
    try:
        with SessionLocal() as db:
            team = register_team_for_guild(
                db=db,
                discord_guild_id=interaction.guild_id,
                team_name=team_name,
            )
        await interaction.followup.send(
            f"`{team.name}` is linked to this Discord server. Team ID: `{team.id}`.",
            ephemeral=True,
        )
    except BotServiceError as exc:
        await send_error(interaction, str(exc))
    except SQLAlchemyError as exc:
        await send_error(
            interaction,
            "The bot could not reach its database. Check DATABASE_URL and run migrations.",
        )
        raise exc


@register_team.error
async def register_team_error(
    interaction: discord.Interaction,
    error: app_commands.AppCommandError,
) -> None:
    if isinstance(error, app_commands.MissingPermissions):
        await send_error(interaction, "You need Manage Server permission to register a team.")
        return
    await send_error(interaction, "The register-team command failed. Check the bot terminal logs.")
    raise error


@app_commands.command(
    name="upload-scrims",
    description="Upload a zip containing up to 16 WoT Blitz scrim replays.",
)
@app_commands.autocomplete(scrim_name=scrim_name_autocomplete)
async def upload_scrims(
    interaction: discord.Interaction,
    scrim_name: str,
    replay_zip: discord.Attachment,
) -> None:
    await interaction.response.defer(thinking=True, ephemeral=True)
    try:
        content = await replay_zip.read()
        with SessionLocal() as db:
            results = upload_scrim_replay_batch(
                db=db,
                discord_guild_id=interaction.guild_id,
                uploaded_by_discord_id=interaction.user.id if interaction.user else None,
                filename=replay_zip.filename,
                content=content,
                scrim_name=scrim_name,
            )
        lines = [
            f"Batch uploaded {len(results)} replay(s) to `{scrim_name}`.",
            *[
                f"- `{result.filename}` -> upload `{result.upload_id}`, job `{result.job_id}`"
                for result in results
            ],
        ]
        await interaction.followup.send("\n".join(lines), ephemeral=True)
    except (BotServiceError, UploadValidationError) as exc:
        await send_error(interaction, str(exc))
    except RedisError as exc:
        await send_error(
            interaction,
            "Batch uploaded, but Redis is not running so replays could not be queued. "
            "Start Redis or set REPLAY_PROCESSING_MODE=inline for local testing.",
        )
        raise exc


@app_commands.command(name="player", description="Show scrim stats and score for a player.")
@app_commands.autocomplete(scrim_name=scrim_name_autocomplete)
async def player(
    interaction: discord.Interaction,
    nickname: str,
    scrim_name: str | None = None,
) -> None:
    try:
        with SessionLocal() as db:
            report = player_report_for_guild(
                db=db,
                discord_guild_id=interaction.guild_id,
                player=nickname,
                scrim_name=scrim_name,
            )
        await interaction.response.send_message(format_player_report(report), ephemeral=True)
    except BotServiceError as exc:
        await send_error(interaction, str(exc))


@app_commands.command(name="team-report", description="Show a report for one named scrim.")
@app_commands.autocomplete(scrim_name=scrim_name_autocomplete)
async def team_report(
    interaction: discord.Interaction,
    scrim_name: str,
) -> None:
    try:
        with SessionLocal() as db:
            report = team_report_for_guild(
                db=db,
                discord_guild_id=interaction.guild_id,
                scrim_name=scrim_name,
            )
        await interaction.response.send_message(format_team_report(report), ephemeral=True)
    except BotServiceError as exc:
        await send_error(interaction, str(exc))


@app_commands.command(name="leaderboard", description="Show the leaderboard for one named scrim.")
@app_commands.autocomplete(scrim_name=scrim_name_autocomplete)
async def leaderboard(
    interaction: discord.Interaction,
    scrim_name: str,
) -> None:
    try:
        with SessionLocal() as db:
            reports = leaderboard_for_guild(
                db=db,
                discord_guild_id=interaction.guild_id,
                scrim_name=scrim_name,
            )
        await interaction.response.send_message(format_leaderboard(reports), ephemeral=True)
    except BotServiceError as exc:
        await send_error(interaction, str(exc))


@app_commands.command(name="compare", description="Compare two players using scrim stats.")
@app_commands.autocomplete(scrim_name=scrim_name_autocomplete)
async def compare(
    interaction: discord.Interaction,
    player_a: str,
    player_b: str,
    scrim_name: str | None = None,
) -> None:
    try:
        with SessionLocal() as db:
            comparison = compare_players_for_guild(
                db=db,
                discord_guild_id=interaction.guild_id,
                player_a=player_a,
                player_b=player_b,
                scrim_name=scrim_name,
            )
        await interaction.response.send_message(format_comparison(comparison), ephemeral=True)
    except BotServiceError as exc:
        await send_error(interaction, str(exc))
