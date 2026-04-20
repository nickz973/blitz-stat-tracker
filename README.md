# Blitz Stat Tracker

Discord-first scrim analytics for World of Tanks Blitz teams.

The MVP goal is to let a team upload Blitz replay files, parse scrim performance, calculate player stats, and return useful reports through Discord.

## Current Status

The MVP backend path is implemented and tested:

- Replay upload API
- Background replay processing flow
- Real replay parser adapter
- Scrim-only player and team stats
- Explainable 0-100 performance score
- Report API
- Discord bot commands
- Optional Wargaming public account lookup
- Automated end-to-end test with a real `.wotbreplay` fixture

## Local Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -e ".[dev]"
```

Create a local environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set the values you have:

```text
DISCORD_BOT_TOKEN=
DISCORD_GUILD_ID=
WARGAMING_APPLICATION_ID=
REPLAY_PARSER_MODE=external
REPLAY_PARSER_COMMAND=wotbreplay-inspector battle-results
REPLAY_PARSER_VERSION=0.1.2
```

For a no-Redis local Discord smoke test, also set:

```text
REPLAY_PROCESSING_MODE=inline
```

In production or when Redis is running, use:

```text
REPLAY_PROCESSING_MODE=queue
```

Run the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open the health check:

```text
http://127.0.0.1:8000/health
```

Run tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m compileall app tests
```

## Database

The default database URL points at local PostgreSQL:

```text
postgresql+psycopg://postgres:postgres@localhost:5432/blitz_stat_tracker
```

Run migrations after the database exists:

```powershell
alembic upgrade head
```

For a quick local smoke test without PostgreSQL, set this in `.env`:

```text
DATABASE_URL=sqlite:///./storage/local-dev.db
```

Then create the SQLite tables:

```powershell
.\.venv\Scripts\python.exe -m app.db.init
```

Create a development test team:

```powershell
.\.venv\Scripts\python.exe -m app.db.seed --name "Test Team"
```

## Replay Uploads

Upload one replay file for a team:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/teams/{team_id}/replays" `
  -F "file=@C:\path\to\scrim.wotbreplay" `
  -F "uploaded_by_discord_id=123456789"
```

Uploaded replay files are stored under `REPLAY_STORAGE_PATH` and begin in `pending` status.

Run the replay-processing worker:

```powershell
.\.venv\Scripts\python.exe -m app.workers.worker
```

The worker expects Redis to be reachable at `REDIS_URL`.

## Discord Bot

Set `DISCORD_BOT_TOKEN` and run:

```powershell
.\.venv\Scripts\python.exe -m app.bot.client
```

In your Discord test server, run `/register-team` first to link that server to a team.
The command requires the Discord `Manage Server` permission.

For private testing, set `DISCORD_GUILD_ID` to your Discord server ID. That makes slash commands sync to that server immediately instead of waiting for global command propagation.

Available commands:

```text
/register-team
/upload-scrims
/player
/team-report
/leaderboard
/compare
```

## Wargaming API Support

Public account lookup is optional and separate from scrim reports. To enable it, create a Wargaming developer application and set:

```text
WARGAMING_APPLICATION_ID=your-application-id
WARGAMING_API_BASE_URL=https://api.wotblitz.com/wotb
WARGAMING_CACHE_TTL_SECONDS=3600
```

Useful endpoints:

```text
POST /wargaming/accounts/resolve
GET /wargaming/accounts/{account_id}
GET /wargaming/accounts/{account_id}/vehicles
```

Account resolution stores the Wargaming account ID on the local `Player` record. The Discord bot and scrim reports still work when the Wargaming API is not configured.

## Replay Parser Mode

The app defaults to the fake parser for local development:

```text
REPLAY_PARSER_MODE=fake
```

To use an external parser command, install a compatible parser such as `wotbreplay-inspector` and set:

```text
REPLAY_PARSER_MODE=external
REPLAY_PARSER_COMMAND=wotbreplay-inspector battle-results
REPLAY_PARSER_VERSION=0.1.2
```

## Manual MVP Smoke Test

Use three PowerShell terminals:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

```powershell
.\.venv\Scripts\python.exe -m app.workers.worker
```

```powershell
.\.venv\Scripts\python.exe -m app.bot.client
```

Then in Discord:

```text
/register-team team_name: Your Team
/upload-scrims scrim_name: 4/18 Scrim replay_zip: scrim-block.zip
/team-report scrim_name: 4/18 Scrim
/player nickname: KroKoDiIiLY_DZhaviLy scrim_name: 4/18 Scrim
/leaderboard scrim_name: 4/18 Scrim
/compare player_a: KroKoDiIiLY_DZhaviLy player_b: OtherPlayer scrim_name: 4/18 Scrim
```

The `scrim_name` option autocompletes from saved scrims for that Discord server. `/team-report` and `/leaderboard` require a scrim name so reports do not accidentally mix different scrim days.

## Troubleshooting

`DISCORD_BOT_TOKEN is required`

Set `DISCORD_BOT_TOKEN` in `.env`, then restart the bot process.

`This Discord server is not linked to a team yet.`

Run `/register-team` in the server before using scrim commands.

`wotbreplay-inspector` is not recognized

Install the Rust/Cargo tool and make sure `wotbreplay-inspector.exe` is on your PATH, or set `REPLAY_PARSER_COMMAND` to the full executable path.

`WARGAMING_APPLICATION_ID is not configured.`

Public account lookup needs the Wargaming application ID in `.env`. Scrim replay reports still work without it.

Redis connection errors

Start Redis and confirm `REDIS_URL` matches your local Redis instance. For local Discord smoke testing without Redis, set `REPLAY_PROCESSING_MODE=inline`.

Parser errors on a replay

Check that `REPLAY_PARSER_MODE=external`, the parser command works in PowerShell, and the uploaded file is a valid `.wotbreplay`.

Batch upload rejected

`/upload-scrims` expects one `.zip` file containing `.wotbreplay` files. The MVP limit is controlled by `MAX_BATCH_REPLAY_UPLOAD_COUNT` and defaults to 16.

## Documents

- [MVP Plan](documents/mvp-plan.md)
- [Technical Plan](documents/technical-plan.md)
- [Build Plan](documents/build-plan.md)
- [Phase 11 End-to-End Testing](documents/phase-11-end-to-end-testing.md)
- [Phase 12 MVP Polish](documents/phase-12-mvp-polish.md)
