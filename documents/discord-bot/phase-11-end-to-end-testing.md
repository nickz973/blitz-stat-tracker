# Phase 11 End-to-End MVP Testing

## Status

Automated backend MVP flow is covered and passing.

## Automated Test

Test file:

```text
tests/test_e2e_mvp.py
```

The test validates the main MVP loop:

```text
API upload -> queued upload ID -> worker processing -> real replay parser -> database records -> report API
```

## Covered Flow

- Creates a test team.
- Uploads the validated real `.wotbreplay` file five times through the replay upload API.
- Captures the queued upload IDs without requiring Redis.
- Processes each upload with `wotbreplay-inspector battle-results`.
- Verifies all uploads are marked `processed`.
- Verifies battle and participant records are saved.
- Verifies 14 players are created from the replay.
- Verifies `KroKoDiIiLY_DZhaviLy` resolves from replay data with account ID `1015031106`.
- Calls the latest team report endpoint.
- Calls the player stats endpoint with `minimum_battles=5`.
- Calls the leaderboard endpoint.
- Calls the compare endpoint.
- Uses a fake Wargaming client for optional public stats so the test is not dependent on live network access.

## Manual Smoke Test Still Useful

Before private alpha, run one manual smoke test with the actual backend, worker, Redis, and Discord bot processes:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
python -m app.workers.worker
python -m app.bot.client
```

Then in a Discord test server:

```text
/upload-scrims
/team-report
/player
/leaderboard
/compare
```

This manual pass confirms Discord permissions, bot token configuration, and live process wiring.

## Result

The automated MVP flow proves the core product loop works with real replay data and without manual database edits.
