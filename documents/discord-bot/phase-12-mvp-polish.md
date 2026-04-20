# Phase 12 MVP Polish

## Status

Completed for MVP readiness.

## Changes

- Added `/register-team` so a Discord server can be linked to a team without manual database edits.
- Expanded README setup instructions for backend, worker, bot, parser, Wargaming API, and smoke testing.
- Added troubleshooting notes for common local setup failures.
- Made low-sample Discord score messaging clearer.
- Added lightweight logs for replay uploads, replay processing, and report generation.
- Improved replay processing failure messages while preserving the original parser error detail.

## Score Weight Review

The MVP score remains intentionally simple and explainable:

```text
35% damage output
20% survival
15% spotting
15% win contribution
10% consistency
5% kills
```

No weight changes were made in Phase 12 because the current formula is good enough for alpha testing. The right next step is to collect several scrim blocks from one real team, compare rankings against team-lead expectations, then tune role-based scoring after there is enough evidence.

## Manual Smoke Test

Before private alpha, run the real processes together:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
.\.venv\Scripts\python.exe -m app.workers.worker
.\.venv\Scripts\python.exe -m app.bot.client
```

Then verify these Discord commands in a test server:

```text
/register-team
/upload-scrims
/team-report
/player
/leaderboard
/compare
```

## Remaining Risk

The automated suite covers the product loop, but Discord permissions, slash-command sync, and real Redis process wiring should still be checked manually before inviting an outside tester.
