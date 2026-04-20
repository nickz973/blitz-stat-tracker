# WoT Blitz Scrim Analytics Technical Plan

## Recommended Stack

### Backend

- Python
- FastAPI
- PostgreSQL
- SQLAlchemy or SQLModel
- Alembic for migrations
- Redis for background jobs
- RQ, Celery, or Dramatiq for replay-processing workers

### Discord Bot

- Python
- discord.py or py-cord
- Slash commands for upload, reports, leaderboards, and comparisons

### Web Dashboard

- Next.js or React
- TypeScript
- Tailwind CSS or a small component library
- Charting library such as Recharts, ECharts, or Tremor

The dashboard can wait until after the Discord MVP unless charts and filtering are needed immediately.

### Storage

- Local filesystem for early development
- S3-compatible object storage for production replay files
- PostgreSQL for parsed match data, player stats, teams, and score snapshots

### External APIs

- Wargaming Public API for account lookup and public player/tank stats
- Replay parser library or custom parser for `.wotbreplay` files

## High-Level Architecture

```text
Discord Bot / Web Client
        |
        v
FastAPI Backend
        |
        +--> PostgreSQL
        |
        +--> Object Storage
        |
        +--> Redis Queue
                 |
                 v
          Replay Parser Worker
                 |
                 v
          Parsed Battle Results
```

## Main Services

### API Service

Responsibilities:

- Authenticate users and teams.
- Accept replay uploads.
- Create upload records.
- Store replay files.
- Queue replay parsing jobs.
- Serve player, team, and report data.
- Expose scoring and aggregate endpoints.

### Discord Bot Service

Responsibilities:

- Register slash commands.
- Receive replay file uploads.
- Send files to the backend.
- Display reports in Discord-friendly summaries.
- Link users, Discord servers, and teams.

### Parser Worker

Responsibilities:

- Download or read uploaded replay files.
- Parse replay metadata.
- Extract battle-level and player-level stats.
- Normalize player and tank identifiers.
- Save parsed results.
- Mark failed files with useful error messages.

### Scoring Service

Responsibilities:

- Calculate per-player performance scores.
- Calculate team averages and baselines.
- Apply minimum battle thresholds.
- Store score snapshots.
- Support future role-adjusted and tank-adjusted scoring.

## Suggested Repository Structure

```text
blitz-stat-tracker/
  app/
    api/
      routes/
      dependencies.py
    bot/
      commands/
      client.py
    core/
      config.py
      security.py
    db/
      models.py
      session.py
      migrations/
    parser/
      replay_parser.py
      adapters/
    scoring/
      calculator.py
      baselines.py
    services/
      uploads.py
      reports.py
      players.py
      teams.py
    workers/
      replay_jobs.py
  tests/
  documents/
  pyproject.toml
  README.md
```

## Database Model Plan

### teams

Stores each team or clan using the product.

Important fields:

- id
- name
- discord_guild_id
- created_at

### players

Stores known players.

Important fields:

- id
- nickname
- wargaming_account_id
- created_at

### team_players

Connects players to teams.

Important fields:

- team_id
- player_id
- active
- joined_at

### replay_uploads

Stores uploaded replay file records.

Important fields:

- id
- team_id
- uploaded_by_discord_id
- original_filename
- storage_path
- status
- error_message
- created_at
- processed_at

### scrim_sessions

Groups uploaded replays from the same scrim block.

Important fields:

- id
- team_id
- name
- started_at
- created_at

### battles

Stores one parsed battle.

Important fields:

- id
- replay_upload_id
- scrim_session_id
- map_name
- battle_started_at
- result
- tier
- game_mode

### battle_participants

Stores one player's result in one battle.

Important fields:

- id
- battle_id
- player_id
- team_side
- tank_name
- tank_id
- tank_class
- damage_dealt
- kills
- survived
- spots
- result

### performance_scores

Stores calculated score snapshots.

Important fields:

- id
- team_id
- player_id
- score
- damage_index
- survival_index
- spotting_index
- win_index
- consistency_index
- kill_index
- battles_counted
- date_range_start
- date_range_end
- created_at

## Replay Parsing Method

The replay parser is the riskiest technical part of the product, so it should be isolated behind a clean interface.

Create an internal parser contract like this:

```python
class ParsedReplay:
    battle: ParsedBattle
    participants: list[ParsedParticipant]

class ReplayParser:
    def parse(self, file_path: str) -> ParsedReplay:
        ...
```

The rest of the application should depend on this internal interface, not on a specific third-party parser. That makes it easier to swap parser implementations later.

### Parser Implementation Options

1. Use an existing community parser if it supports Blitz replay files well.
2. Build an adapter around an existing tool or command-line parser.
3. Create a custom parser only if existing tools cannot extract the needed data.

### Parser Validation

For each supported replay version:

- Parse a real replay.
- Compare extracted stats with the in-game post-battle screen.
- Store known replay fixtures in tests when licensing and file size allow it.
- Record parser failures with replay version and error details.

## Wargaming API Method

Use the Wargaming API for account and tank context.

Initial API uses:

- Resolve nickname to account ID.
- Fetch public account summary.
- Fetch public tank stats.
- Fetch encyclopedia data for tanks, if needed.

Recommended approach:

- Store Wargaming account IDs once resolved.
- Cache public API responses.
- Rate-limit API calls.
- Never block replay parsing on public API availability.

Public account stats should be treated as supporting context. Scrim-only replay stats should remain the source of truth for team analytics.

## Performance Score Implementation

### MVP Formula

```text
score =
  0.35 * damage_index +
  0.20 * survival_index +
  0.15 * spotting_index +
  0.15 * win_index +
  0.10 * consistency_index +
  0.05 * kill_index
```

Then scale the result to 0-100.

### Index Examples

```text
damage_index = player_avg_damage / team_avg_damage
survival_index = player_survival_rate / team_survival_rate
spotting_index = player_avg_spots / team_avg_spots
win_index = player_scrim_win_rate / team_scrim_win_rate
kill_index = player_avg_kills / team_avg_kills
```

Consistency can start simple:

```text
consistency_index = 1 - normalized_damage_variance
```

### Scoring Safeguards

- Require a minimum number of battles before showing a full score.
- Clamp extreme indexes so one outlier game does not dominate.
- Show "sample size warning" for low battle counts.
- Display score components so users can understand the rating.
- Recalculate scores when new replays are parsed.

## API Endpoint Plan

### Uploads

```text
POST /teams/{team_id}/replays
GET /teams/{team_id}/replays
GET /replays/{replay_id}
```

### Players

```text
GET /teams/{team_id}/players
GET /teams/{team_id}/players/{player_id}
GET /teams/{team_id}/players/{player_id}/stats
GET /teams/{team_id}/players/{player_id}/scores
```

### Reports

```text
GET /teams/{team_id}/reports/latest
GET /teams/{team_id}/reports/sessions/{session_id}
GET /teams/{team_id}/leaderboard
GET /teams/{team_id}/compare?player_a={id}&player_b={id}
```

### Wargaming

```text
POST /wargaming/accounts/resolve
GET /wargaming/accounts/{account_id}
GET /wargaming/accounts/{account_id}/vehicles
```

## Discord Command Implementation

### `/upload-scrims`

Flow:

1. User provides a scrim name and attaches a zip of replay files.
2. Bot validates zip contents, replay count, file extension, and size.
3. Bot creates or reuses the named scrim session.
4. Bot stores each replay and queues or inline-processes parser jobs.
5. Bot replies with processing status for each replay.

### `/player`

Flow:

1. Bot resolves nickname to player record.
2. Backend returns scrim stats and score.
3. Bot displays averages, survival rate, win rate, and score.

### `/team-report`

Flow:

1. Bot requests latest session report.
2. Backend returns team summary and player rankings.
3. Bot displays a compact report.

### `/leaderboard`

Flow:

1. Bot requests ranked players.
2. Backend applies minimum battle threshold.
3. Bot displays player scores and battle counts.

### `/compare`

Flow:

1. Bot resolves two players.
2. Backend returns side-by-side metrics.
3. Bot displays differences in damage, survival, spots, wins, and score.

## Testing Plan

### Unit Tests

- Scoring formula
- Stat aggregation
- Minimum battle threshold logic
- Parser adapter behavior with fixture data
- Wargaming API client response handling

### Integration Tests

- Upload replay and create database record.
- Queue parse job.
- Parse fixture replay into battle and participant records.
- Generate player stats from parsed battles.
- Generate team report.

### Manual Testing

- Upload real scrim replays.
- Compare parsed stats with the game client results.
- Test Discord commands in a private test server.
- Verify failure messages for invalid files.

## Deployment Plan

### MVP Deployment

- Backend and worker on one small VPS or container host
- PostgreSQL managed database or local Docker container
- Redis managed service or local Docker container
- Object storage for replay files
- Discord bot running as a long-lived process

### Environment Variables

```text
DATABASE_URL=
REDIS_URL=
DISCORD_BOT_TOKEN=
WARGAMING_APPLICATION_ID=
REPLAY_STORAGE_BUCKET=
REPLAY_STORAGE_REGION=
REPLAY_STORAGE_ACCESS_KEY=
REPLAY_STORAGE_SECRET_KEY=
```

## Security and Privacy

- Restrict team data by Discord server/team membership.
- Do not expose private scrim reports publicly by default.
- Validate uploaded file types.
- Enforce upload size limits.
- Store replay files outside the public web root.
- Avoid logging sensitive tokens or full replay contents.
- Allow teams to delete uploaded replays and parsed data.

## Technical Risks

### Replay Parser Reliability

Risk:
- Replay file formats may change between game versions.

Mitigation:
- Keep parser isolated behind an adapter.
- Store parser version and game version when possible.
- Add fixture tests for known replay versions.

### Missing Stats

Risk:
- Some desired stats may not be available from replay files.

Mitigation:
- Start with confirmed stats.
- Mark unsupported metrics clearly.
- Add advanced metrics only after validation.

### Score Trust

Risk:
- Players may distrust a single overall rating.

Mitigation:
- Show score components.
- Use role and tank-class normalization later.
- Keep the first formula simple and explainable.

### API Rate Limits

Risk:
- Wargaming API calls may hit rate limits.

Mitigation:
- Cache account and tank stats.
- Use background refresh jobs.
- Do not require API calls for core replay processing.

## Implementation Order

1. Create backend project and database models.
2. Implement replay upload storage.
3. Add parser interface and first parser adapter.
4. Save parsed battle and participant data.
5. Build stat aggregation service.
6. Build MVP scoring calculator.
7. Add Discord bot upload and report commands.
8. Add leaderboard and player comparison.
9. Test with real scrim replays.
10. Tune score weights based on team feedback.

## First Engineering Milestone

The first engineering milestone should produce this working path:

```text
Upload replay file -> parse replay -> save battle stats -> calculate player stats -> return Discord team report
```

Once this path works reliably, every additional feature becomes much easier to add.
