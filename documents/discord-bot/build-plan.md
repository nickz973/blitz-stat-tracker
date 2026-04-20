# MVP Build Plan

## Goal

Build the first usable version of Blitz Stat Tracker:

> A Discord-first scrim analytics bot that accepts World of Tanks Blitz replay uploads, parses player performance data, stores scrim-only stats, calculates player ratings, and returns team/player reports.

The MVP should prove the main product loop:

```text
Upload replay -> parse replay -> store battle data -> calculate stats -> show report
```

## MVP Definition

The MVP is complete when a team can:

1. Create or register a team.
2. Upload one or more replay files through Discord or an API endpoint.
3. Parse each replay into battle and player stats.
4. Store parsed scrim data in a database.
5. View player averages from uploaded scrims.
6. View a team report for a scrim session.
7. View a simple 0-100 player performance score.

## Non-MVP Items

These should wait until after the MVP works reliably:

- Full web dashboard
- Advanced role detection
- Best lineup suggestions
- Map-specific strategy analysis
- Opponent scouting
- Tournament mode
- Public leaderboards
- Payment system
- Complex permissions
- Machine-learning score model

## Build Principles

- Build the replay ingestion path first because it is the highest-risk part.
- Keep the scoring formula simple and explainable.
- Store raw parsed stats before creating advanced analysis.
- Use Discord as the first interface because teams already use it.
- Keep the parser behind an internal interface so it can be replaced later.
- Add tests around scoring, aggregation, and parsing fixtures as soon as those pieces exist.

## Phase Tracker

- [x] Phase 0: Project Setup
- [x] Phase 1: Database Foundation
- [x] Phase 2: Replay Upload Storage
- [x] Phase 3: Replay Parser Interface
- [x] Phase 4: Replay Processing Worker
- [x] Phase 5: Real Replay Parser Integration
- [x] Phase 6: Player and Team Stat Aggregation
- [x] Phase 7: MVP Performance Score
- [x] Phase 8: Report API
- [x] Phase 9: Discord Bot MVP
- [x] Phase 10: Wargaming API Support
- [x] Phase 11: End-to-End MVP Testing
- [x] Phase 12: MVP Polish
- [ ] Phase 13: Private Alpha

## Phase 0: Project Setup

Status: Completed

### Objective

Create the basic project structure, local environment, and configuration needed to build the backend, worker, and Discord bot.

### Tasks

- [x] Initialize the Python project.
- [x] Add dependency management with `pyproject.toml`.
- [x] Add base folders:

```text
app/
  api/
  bot/
  core/
  db/
  parser/
  scoring/
  services/
  workers/
tests/
documents/
```

- [x] Add environment configuration.
- [x] Add local `.env.example`.
- [x] Add formatting and linting tools.
- [x] Add a basic application health check.

### Recommended Dependencies

- FastAPI
- Uvicorn
- SQLAlchemy or SQLModel
- Alembic
- Pydantic
- psycopg
- Redis
- RQ, Celery, or Dramatiq
- discord.py or py-cord
- pytest
- httpx

### Acceptance Check

- [x] Backend starts locally.
- [x] Health endpoint returns success.
- [x] Tests can run, even if only one placeholder test exists.
- [x] Environment variables load correctly.

## Phase 1: Database Foundation

Status: Completed

### Objective

Create the database schema required to store teams, players, uploads, battles, participants, and scores.

### Tasks

- [x] Set up PostgreSQL connection.
- [x] Create database session handling.
- [x] Add migration tooling.
- [x] Create initial database models:

- [x] Team
- [x] Player
- [x] TeamPlayer
- [x] ReplayUpload
- [x] ScrimSession
- [x] Battle
- [x] BattleParticipant
- [x] PerformanceScore

- [x] Create first migration.
- [x] Add seed or dev utility for creating a test team.

### Acceptance Check

- [x] Migrations run successfully.
- [x] A test team can be created.
- [x] Database models can be inserted and queried in tests.

## Phase 2: Replay Upload Storage

Status: Completed

### Objective

Allow replay files to be uploaded and stored before parsing.

### Tasks

- [x] Create replay upload API endpoint.
- [x] Validate uploaded file extension.
- [x] Add file size limit.
- [x] Save uploaded replay to local storage for development.
- [x] Create `ReplayUpload` database record.
- [x] Track upload status:

```text
pending
processing
processed
failed
```

- [x] Return upload ID and status.

### API Endpoint

```text
POST /teams/{team_id}/replays
```

### Acceptance Check

- [x] A replay file can be uploaded.
- [x] The file is stored locally.
- [x] A database record is created.
- [x] Invalid file types are rejected.
- [x] Oversized files are rejected.

## Phase 3: Replay Parser Interface

Status: Completed

### Objective

Create a stable internal parser interface before integrating any specific replay parsing implementation.

### Tasks

- [x] Define parser data classes:

- [x] ParsedReplay
- [x] ParsedBattle
- [x] ParsedParticipant

- [x] Define `ReplayParser` interface.
- [x] Create a temporary fake parser for development.
- [x] Add tests for converting parsed data into database records.

### Parser Contract

```python
class ReplayParser:
    def parse(self, file_path: str) -> ParsedReplay:
        ...
```

### Acceptance Check

- [x] Parser interface exists.
- [x] Fake parser can return sample battle data.
- [x] Sample parsed data can be saved to the database.

## Phase 4: Replay Processing Worker

Status: Completed

### Objective

Process uploaded replay files asynchronously so uploads do not block while parsing happens.

### Tasks

- [x] Set up Redis.
- [x] Set up background job worker.
- [x] Create replay processing job.
- [x] Job should:

- [x] Mark upload as `processing`.
- [x] Load replay file.
- [x] Parse replay.
- [x] Save battle and participant records.
- [x] Mark upload as `processed`.
- [x] Mark upload as `failed` if parsing fails.

- [x] Add retry and error logging.

### Acceptance Check

- [x] Upload endpoint queues a processing job.
- [x] Worker processes the upload.
- [x] Parsed battle data appears in the database.
- [x] Failed parser results update upload status with an error message.

## Phase 5: Real Replay Parser Integration

Status: Completed

### Objective

Replace or supplement the fake parser with a real parser capable of extracting useful WoT Blitz replay data.

### Tasks

- [x] Research and select an existing Blitz replay parser or parser strategy.
- [x] Build an adapter that implements the internal `ReplayParser` interface.
- [x] Extract MVP fields:

- [x] Battle date
- [x] Map name, if available
- [x] Result
- [x] Player nickname or account ID
- [x] Tank name or tank ID
- [x] Damage dealt
- [x] Kills
- [x] Survival
- [x] Spots, if available

- [x] Normalize missing or unavailable fields.
- [x] Record parser version and any replay metadata available.
- [x] Add fixture replays for repeatable tests if file size and licensing allow.

### Acceptance Check

- [x] At least one real replay file can be parsed.
- [x] Parsed stats match known in-game results for the same replay.
- [x] Parser failures are understandable and do not crash the worker.

## Phase 6: Player and Team Stat Aggregation

Status: Completed

### Objective

Calculate scrim-only player and team stats from parsed battle records.

### Tasks

- [x] Build player stat aggregation service.
- [x] Calculate:

- [x] Battles played
- [x] Average damage
- [x] Average kills
- [x] Survival rate
- [x] Average spots
- [x] Win rate
- [x] Most used tanks

- [x] Build team stat aggregation service.
- [x] Calculate:

- [x] Team battles
- [x] Team average damage
- [x] Team survival rate
- [x] Team win rate
- [x] Team average spots

- [x] Add date range support.
- [x] Add minimum battle count support.

### Acceptance Check

- [x] Player stats are calculated correctly from sample battles.
- [x] Team averages are calculated correctly.
- [x] Date filters work.
- [x] Minimum battle threshold works.

## Phase 7: MVP Performance Score

Status: Completed

### Objective

Create the first version of the player rating system.

### Tasks

- [x] Implement scoring calculator.
- [x] Use MVP formula:

```text
score =
  0.35 * damage_index +
  0.20 * survival_index +
  0.15 * spotting_index +
  0.15 * win_index +
  0.10 * consistency_index +
  0.05 * kill_index
```

- [x] Scale final score to 0-100.
- [x] Clamp extreme values.
- [x] Add minimum battle threshold.
- [x] Store score snapshots.
- [x] Return score components so the rating is explainable.

### Acceptance Check

- [x] Scores are generated for players with enough battles.
- [x] Low-sample players are marked clearly.
- [x] Score components are visible.
- [x] Unit tests cover normal, low-sample, and outlier cases.

## Phase 8: Report API

Status: Completed

### Objective

Expose player stats, leaderboards, comparisons, and team reports through API endpoints.

### Tasks

- [x] Add player stats endpoint:

```text
GET /teams/{team_id}/players/{player_id}/stats
```

- [x] Add leaderboard endpoint:

```text
GET /teams/{team_id}/leaderboard
```

- [x] Add comparison endpoint:

```text
GET /teams/{team_id}/compare?player_a={id}&player_b={id}
```

- [x] Add latest team report endpoint:

```text
GET /teams/{team_id}/reports/latest
```

- [x] Add response schemas.
- [x] Add tests for each endpoint.

### Acceptance Check

- [x] API returns player stats.
- [x] API returns leaderboard sorted by score.
- [x] API compares two players.
- [x] API returns latest team report.

## Phase 9: Discord Bot MVP

Status: Completed

### Objective

Create the user-facing Discord bot commands needed for teams to use the MVP.

### Tasks

- [x] Create Discord bot client.
- [x] Register slash commands:

```text
/player
/team-report
/leaderboard
/compare
```

- [x] Link Discord server to a team record.
- [x] Implement `/upload-scrims`.
- [x] Implement `/player`.
- [x] Implement `/team-report`.
- [x] Implement `/leaderboard`.
- [x] Implement `/compare`.
- [x] Format responses for readability.
- [x] Add basic error messages.

### Acceptance Check

- [x] Bot can join a test server.
- [x] A user can upload a replay through Discord.
- [x] Bot reports processing status.
- [x] Bot returns player stats.
- [x] Bot returns team report.
- [x] Bot returns leaderboard.
- [x] Bot compares two players.

## Phase 10: Wargaming API Support

Status: Completed

### Objective

Add public account lookup as supporting context, not as the main analytics source.

### Tasks

- [x] Add Wargaming API client.
- [x] Add nickname-to-account-ID lookup.
- [x] Store account IDs on player records.
- [x] Cache API responses.
- [ ] Add optional public stats to player report:

- [x] Overall win rate
- [x] Total battles
- [x] Public average damage, if available
- [x] Tank-specific public stats, if available

### Acceptance Check

- [x] Nickname can resolve to Wargaming account ID.
- [x] Public stats can be fetched and cached.
- [x] Bot still works if Wargaming API is unavailable.

## Phase 11: End-to-End MVP Testing

Status: Completed

### Objective

Validate the entire product flow with real or realistic scrim data.

### Test Flow

- [x] Start backend through FastAPI `TestClient`.
- [x] Start worker flow through `process_replay_upload_with_session`.
- [x] Cover Discord command behavior through existing bot service tests.
- [x] Create a team.
- [x] Upload several replay files.
- [x] Confirm upload records are created.
- [x] Confirm files are parsed.
- [x] Confirm battle records are saved.
- [x] Confirm player aggregates are correct.
- [x] Confirm performance scores are generated.
- [x] Run `/team-report` equivalent through latest team report API.
- [x] Run `/player` equivalent through player stats API.
- [x] Run `/leaderboard` equivalent through leaderboard API.
- [x] Run `/compare` equivalent through compare API.

### Acceptance Check

- [x] Full flow works without manual database edits.
- [x] At least five uploaded replays can be processed in one session.
- [x] Reports are understandable to a team leader.
- [x] Parser errors do not break unrelated uploads.

## Phase 12: MVP Polish

Status: Completed

### Objective

Make the MVP reliable and understandable enough for a real team to test.

### Tasks

- [x] Improve Discord response formatting.
- [x] Add sample size warnings.
- [x] Add clearer parser failure messages.
- [x] Add basic admin command for registering a team.
- [x] Add README setup instructions.
- [x] Add troubleshooting notes.
- [x] Add logs for upload, parse, score, and report events.
- [x] Review score weights with sample data.

### Acceptance Check

- [x] A new developer can run the project from README instructions.
- [x] A test team can use the Discord bot without help.
- [x] Reports explain what the score means.
- [x] Common errors are clear.

## Phase 13: Private Alpha

Status: Not started

### Objective

Test the MVP with one real team before adding major features.

### Alpha Plan

- [ ] Pick one team or small group.
- [ ] Have them upload replays from several scrim blocks.
- [ ] Compare bot reports with their own expectations.
- [ ] Ask whether the score feels fair.
- [ ] Identify missing stats.
- [ ] Identify confusing command responses.
- [ ] Tune scoring weights.
- [ ] Fix parser issues.

### Feedback Questions

- Are the player rankings believable?
- Are any stats clearly wrong?
- Is the performance score easy to understand?
- What would make the team report more useful?
- What would make this worth using every scrim night?

### Acceptance Check

- [ ] One team can use the product repeatedly.
- [ ] Feedback identifies specific next improvements.
- [ ] No critical data correctness issues remain for supported replay files.

## Suggested Milestone Timeline

This is a practical order for building the MVP.

### Milestone 1: Local Skeleton

Includes:

- Project setup
- FastAPI health check
- Database connection
- Initial models
- Migrations

Result:

```text
The app starts, connects to the database, and can store basic records.
```

### Milestone 2: Upload and Fake Parse

Includes:

- Replay upload endpoint
- Local file storage
- Parser interface
- Fake parser
- Worker job

Result:

```text
Uploading a file creates fake battle data through the full processing path.
```

### Milestone 3: Real Replay Parse

Includes:

- Real parser adapter
- Parsed battle records
- Parsed participant records
- Parser error handling

Result:

```text
At least one real replay produces real battle and player stats.
```

### Milestone 4: Stats and Scoring

Includes:

- Player stat aggregation
- Team stat aggregation
- MVP score formula
- Score snapshots

Result:

```text
The system can rank players from uploaded scrim data.
```

### Milestone 5: Report API

Includes:

- Player stats endpoint
- Team report endpoint
- Leaderboard endpoint
- Compare endpoint

Result:

```text
The backend can serve every MVP report needed by Discord.
```

### Milestone 6: Discord MVP

Includes:

- Bot setup
- Upload command
- Player command
- Team report command
- Leaderboard command
- Compare command

Result:

```text
Teams can use the MVP from Discord.
```

### Milestone 7: Alpha Ready

Includes:

- README
- Better errors
- Sample size warnings
- End-to-end testing
- Score tuning pass

Result:

```text
The MVP is ready for one real team to test.
```

## Final MVP Checklist

- [x] Backend runs locally.
- [x] Database migrations work.
- [x] Discord bot starts.
- [x] Team records can be created.
- [x] Replay files can be uploaded.
- [x] Upload status is tracked.
- [x] Replay parser interface exists.
- [x] Real parser adapter extracts MVP stats.
- [x] Parser worker saves battle data.
- [x] Player aggregates are calculated.
- [x] Team aggregates are calculated.
- [x] Performance scores are calculated.
- [x] Low sample sizes are handled.
- [x] `/register-team` works.
- [x] `/upload-scrims` works.
- [x] `/player` works.
- [x] `/team-report` works.
- [x] `/leaderboard` works.
- [x] `/compare` works.
- [x] Wargaming account lookup works or is safely optional.
- [x] Invalid files fail gracefully.
- [x] Parser errors are visible.
- [x] End-to-end test with real replays passes.
- [x] README explains how to run the MVP.

## Recommended First Build Task

Start with the local skeleton:

```text
FastAPI app -> PostgreSQL connection -> initial models -> health check
```

Then immediately build upload plus fake parsing. Once fake parsing works end-to-end, replace the fake parser with real replay parsing. This keeps the whole product shape moving while the hardest technical piece is being solved.

## Later Map Name Handling

Map names should be implemented after the MVP parser path is stable.

Current finding:

- `wotbreplay-inspector battle-results` exposes `mode_map_id` / `arena_type_id`.
- `wotbreplay-inspector dump-data` can expose internal arena paths such as `spaces/mountain`.
- In the validated replay, `spaces/mountain` corresponds to the displayed map name `Black Goldville`.

Later implementation plan:

- Build a lookup table for all WoT Blitz maps.
- Map replay IDs or internal arena paths to user-facing map names.
- Prefer stable IDs if `mode_map_id` / `arena_type_id` can be verified across maps and modes.
- Fall back to internal paths like `spaces/mountain` when ID mapping is unclear.
- Keep map lookup separate from core replay parsing so unknown maps do not block battle ingestion.
