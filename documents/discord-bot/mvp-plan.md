# WoT Blitz Scrim Analytics MVP Plan

## Product Goal

Build a bot/program that helps World of Tanks Blitz teams evaluate player performance in organized scrimmages. The product should focus on scrim-specific performance rather than only public account stats, because teams need to know how players perform in coordinated matches, specific tanks, maps, and roles.

The first version should answer one clear question:

> After a team uploads scrim replays, how did each player perform?

## Target Users

- Competitive WoT Blitz teams
- Clan officers and scrim leaders
- Tournament rosters
- Tryout/evaluation groups
- Players who want objective feedback from organized matches

## MVP Scope

The MVP should be small enough to build quickly but useful enough that a team could use it after every scrim block.

### Core MVP Features

1. Replay Upload
   - Allow a team member to upload one or more replay files from scrims.
   - Store the original replay file.
   - Track upload date, uploader, and associated team.

2. Replay Parsing
   - Extract match-level data from each replay.
   - Extract player-level data for both teams where available.
   - Store parsed results in a database.

3. Player Scrim Stats
   - Damage dealt
   - Kills
   - Survival result
   - Spots or spotted tanks, if available from replay data
   - Tank used
   - Team result: win/loss/draw
   - Battle date
   - Map, if available

4. Player Aggregates
   - Average damage
   - Average kills
   - Survival rate
   - Average spots
   - Win rate in uploaded scrims
   - Battles played
   - Most used tanks

5. Basic Performance Score
   - Generate a 0-100 performance score for each player.
   - Use a transparent formula so team leaders can understand why a player scored highly or poorly.
   - Start with a simple weighted model:

```text
score =
  35% damage_index +
  20% survival_index +
  15% spotting_index +
  15% win_index +
  10% consistency_index +
   5% kill_index
```

Each index should compare a player's value to a relevant baseline, such as the team average, tank-class average, or uploaded-scrim average.

6. Team Report
   - Generate a summary after a scrim session.
   - Include top performers.
   - Include players with high damage but low survival.
   - Include players with strong spotting or support value.
   - Include team win rate and average damage.

7. Simple Dashboard or Discord Commands
   - MVP should support at least one primary interface.
   - Recommended first interface: Discord bot, because teams already organize scrims in Discord.
   - Optional lightweight web dashboard can be added if charts and filters are needed early.

## Recommended MVP Interface

Start with a Discord bot because it is easier for teams to adopt.

### MVP Commands

```text
/upload-scrims
/player <nickname>
/team-report
/leaderboard
/compare <player_a> <player_b>
```

### Command Behavior

`/upload-scrims`
- Accepts replay files.
- Queues them for parsing.
- Replies when processing is complete.

`/player <nickname>`
- Shows scrim-only averages.
- Shows recent form.
- Shows current performance score.

`/team-report`
- Shows a report for the most recent uploaded scrim session.
- Includes team averages and player rankings.

`/leaderboard`
- Lists players by performance score.
- Supports minimum battle threshold.

`/compare <player_a> <player_b>`
- Compares two players across core scrim metrics.

## MVP Data Model

At minimum, the MVP needs these concepts:

- Team
- Player
- Uploaded replay
- Battle
- Battle participant
- Tank
- Scrim session
- Performance score snapshot

## MVP Success Criteria

The MVP is successful when a team can:

1. Upload a set of scrim replays.
2. See player stat summaries from those replays.
3. Get a clear performance score per player.
4. Compare players using scrim-only data.
5. Generate a useful team report without manually building a spreadsheet.

## MVP Build Phases

### Phase 1: Foundation

- Set up project structure.
- Create database schema.
- Add replay upload endpoint or Discord upload command.
- Store uploaded files.
- Create processing queue.

### Phase 2: Replay Processing

- Integrate or build replay parser.
- Extract battle and player stats.
- Save parsed results.
- Add error handling for unsupported or malformed replay files.

### Phase 3: Basic Analytics

- Calculate player averages.
- Calculate survival rate and win rate.
- Calculate first version of performance score.
- Add minimum battle thresholds.

### Phase 4: User Interface

- Add Discord commands.
- Format player reports.
- Format team reports.
- Add leaderboard and comparison command.

### Phase 5: MVP Testing

- Test with real replay files.
- Validate parsed stats against in-game post-battle results.
- Tune scoring weights.
- Gather feedback from one team before expanding.

## Additional Feature Plan

These features should come after the MVP proves that replay upload, parsing, and scoring are useful.

### Better Scoring

- Role-adjusted scoring
- Tank-class normalization
- Map-adjusted scoring
- Tier-adjusted scoring
- Recent-form weighting
- Consistency score based on standard deviation
- Penalty for early deaths
- Bonus for strong performance in wins against strong opponents

### Role Detection

Suggest player roles based on scrim behavior:

- Scout
- Anchor
- Damage dealer
- Support
- Flex
- Closer

Role detection can use tank class, average spots, survival timing, damage share, and positioning-related stats if available.

### Advanced Team Reports

- Best 7-player lineup suggestions
- Tank lineup performance
- Player synergy reports
- Scrim block summaries
- Week-over-week improvement
- Weak map detection
- Team survival curve

### Player Development Tools

- Personal trend charts
- Recent form reports
- Strengths and weaknesses
- Tank-specific recommendations
- Tryout evaluation reports
- Performance alerts for sharp improvement or decline

### Competitive Tools

- Opponent tracking
- Tournament match reports
- Clan/team leaderboards
- Exportable CSV reports
- Public or private team dashboards
- Coach notes attached to battles or players

### Account API Integration

Use the Wargaming API to add public-account context:

- Account ID lookup by nickname
- Overall win rate
- Total battles
- Tank-specific public stats
- Historical account stats where available
- Comparison between public stats and scrim-only stats

This should support the scrim analytics rather than replace it. The main product value should remain replay-based scrim performance.

## Suggested First Milestone

The first milestone should be:

> A Discord bot that accepts uploaded replay files, parses core player stats, stores scrim-only results, and returns a team report plus player ratings.

This is the smallest useful version of the product and gives teams a real reason to try it.
