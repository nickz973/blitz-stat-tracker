# Phase 5 Real Replay Validation

## Replay

```text
20260413_2206__KroKoDiIiLY_DZhaviLy_G125_Spz_57_Rh_14182228600660285.wotbreplay
```

## Parser

```text
wotbreplay-inspector 0.1.2
command: wotbreplay-inspector battle-results
```

## In-Game Result Screen

Confirmed from the supplied battle result screenshot:

- Player: KroKoDiIiLY_DZhaviLy
- Result: Victory
- Map: Black Goldville
- Mode: Training Battle, Supremacy
- Date/time shown in client: 04/13/2026 at 22:06
- Tank: Rheinmetall Panzerwagen
- Survival: Survived
- Damage: 3267
- Damage assisted: 1071
- Destroyed: 1
- Damaged: 3

## Parsed Result

The external parser successfully returned battle results JSON from the replay.

The application adapter extracted:

- Parser: wotbreplay-inspector
- Battle timestamp: 2026-04-14 02:06:53 UTC
- Winning team: 1
- Players: 14
- Player: KroKoDiIiLY_DZhaviLy
- Account ID: 1015031106
- Team side: 1
- Tank ID: 28689
- Damage dealt: 3267
- Kills: 1
- Survived: true
- Result: win

## Validation Notes

- The parsed UTC timestamp matches the client-displayed local time of 04/13/2026 at 22:06 in America/New_York.
- The parsed damage, kills, result, and survival match the screenshot.
- The parser output does not include map name in `battle-results`; the map was confirmed manually from the screenshot as Black Goldville.
- The parser output does not include spots in this `battle-results` payload, so the application stores spots as `0` unless a later parser source provides that field.

## Outcome

Phase 5 real replay validation is complete for MVP parser integration.
