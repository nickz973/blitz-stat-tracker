# Website MVP Plan

## Product Goal

Build a website version of Blitz Stat Tracker so teams can upload replay files, view scrim analytics, compare players, and review team performance without relying on Discord slash commands.

The Discord bot should stay useful as a companion tool, but the website should become the main analytics experience.

Core product idea:

> Upload WoT Blitz scrim replays, organize them by team and scrim name, and get a clean dashboard with reports, leaderboards, player stats, and team trends.

## Why A Website

The Discord bot proved that the core system works:

- Replay uploads can be accepted.
- Replay files can be parsed.
- Scrim sessions can be grouped by name.
- Team reports can be generated.
- Leaderboards can be calculated.
- Player reports can be shown.
- Performance scores can be computed.

The website improves the experience by making upload, navigation, filtering, and visual analysis much easier.

## MVP Scope

The MVP website should focus on replacing the most important Discord bot workflows:

- Register or select a team.
- Create/select a scrim session.
- Upload replay files or zip files.
- View a team dashboard.
- View a scrim report.
- View a leaderboard.
- View individual player reports.
- See upload and processing status.

Do not start with advanced AI, public multi-team SaaS features, billing, or tournament tools. Those should come later.

## MVP Pages

### 1. Dashboard Home

Purpose:

Give the team a quick overview of recent scrim performance.

Content:

- Selected team name
- Total scrims
- Total battles uploaded
- Average damage
- Win rate
- Top player by score
- Recent scrims
- Recent uploads
- Quick link to upload replays

Useful cards:

- Battles tracked
- Win rate
- Average damage
- Active players
- Latest scrim score range

Charts:

- Recent scrim average damage trend
- Recent scrim win rate trend

### 2. Scrims Page

Purpose:

List every scrim session for a team.

Content:

- Scrim name
- Date created
- Battle count
- Win rate
- Average damage
- Number of players
- Upload status

Actions:

- Open scrim
- Upload more replays
- Delete/reset scrim
- Rename scrim

### 3. Scrim Detail Page

Purpose:

Show the full report for a single scrim.

Content:

- Scrim summary
- Battle count
- Win rate
- Average damage
- Survival rate, if known
- Average spots, if known
- Player leaderboard
- Player stat table
- Most used tanks
- Battle list

Important behavior:

- Unknown stats should display as unknown, not zero.
- Missing spots should not affect score.
- Missing survival should not be treated as death.

### 4. Upload Page

Purpose:

Make replay uploads easier than Discord.

Upload inputs:

- Team name or selected team
- Scrim name
- Replay files
- Zip file with multiple replay files

Upload behavior:

- Support up to 16 replay files per upload batch.
- Allow multiple upload batches to the same scrim.
- Show upload progress.
- Show processing status per replay.
- Show parser errors clearly.
- Link to the scrim report when processing is done.

Accepted files:

- `.wotbreplay`
- `.zip` containing `.wotbreplay` files

### 5. Leaderboard Page

Purpose:

Compare player performance within a selected scrim or across all scrims.

Filters:

- Scrim name
- Date range
- Minimum battles, later if needed
- Tank, later if needed

Columns:

- Rank
- Player
- Score
- Battles
- Average damage
- Average kills
- Survival, if known
- Win rate
- Average spots, if known
- Most used tank

Sorting:

- Score
- Average damage
- Win rate
- Battles played
- Average kills

### 6. Player Profile Page

Purpose:

Show one player's scrim performance over time.

Content:

- Player name
- Overall score
- Battles played
- Average damage
- Average kills
- Survival rate, if known
- Win rate
- Average spots, if known
- Most used tanks
- Scrim-by-scrim history
- Damage consistency

Charts:

- Damage over time
- Score over time
- Win/loss history
- Tank usage

### 7. Settings Page

Purpose:

Keep basic team setup manageable.

MVP settings:

- Team name
- Discord guild link, if available
- Parser mode/status
- Wargaming API status

Later settings:

- Team members
- Permissions
- Discord OAuth
- Role access

## MVP Navigation

Recommended sidebar:

- Overview
- Upload Replays
- Scrims
- Leaderboard
- Players
- Settings

Keep the first version focused. Avoid adding too many sections before the core workflow feels good.

## MVP User Flow

### First Use

1. User opens the website.
2. User creates or selects a team.
3. User creates a scrim name, such as `4-19 Scrim`.
4. User uploads replay files or a zip.
5. Website processes the replays.
6. User is sent to the scrim report.

### Returning Use

1. User opens dashboard.
2. User selects a recent scrim.
3. User reviews leaderboard and team report.
4. User opens player profiles for deeper review.
5. User uploads more replay batches to the same scrim if needed.

## Technical Stack

### Frontend

Recommended:

- Next.js
- React
- TypeScript
- Tailwind CSS
- shadcn/ui or custom dashboard components
- Recharts for charts
- TanStack Query for API requests and caching
- React Hook Form for forms

Why:

- Strong dashboard ecosystem
- Good routing
- Good API integration
- Easy deployment
- TypeScript helps keep API contracts clean

### Backend

Keep the current backend:

- FastAPI
- SQLAlchemy
- Existing parser service
- Existing scoring engine
- Existing report services

The website should call the backend through HTTP APIs instead of duplicating report logic in the frontend.

### Database

Local development:

- SQLite is fine

Production:

- PostgreSQL

Reason:

The website will eventually need multiple teams, auth, permissions, upload records, and reliable concurrent access.

### Replay Processing

MVP:

- Inline processing can work locally.

Better deployment:

- Redis queue
- Worker process
- Replay processing status table

The website should show processing states:

- Uploaded
- Processing
- Processed
- Failed

## Backend API Needs

Some endpoints already exist, but the website should have clean frontend-friendly routes.

Recommended API surface:

```text
GET    /teams
POST   /teams
GET    /teams/{team_id}
PATCH  /teams/{team_id}

GET    /teams/{team_id}/scrims
POST   /teams/{team_id}/scrims
GET    /teams/{team_id}/scrims/{scrim_id}
PATCH  /teams/{team_id}/scrims/{scrim_id}
DELETE /teams/{team_id}/scrims/{scrim_id}

GET    /teams/{team_id}/scrims/{scrim_id}/report
GET    /teams/{team_id}/scrims/{scrim_id}/leaderboard
POST   /teams/{team_id}/scrims/{scrim_id}/uploads
GET    /teams/{team_id}/uploads/{upload_id}

GET    /teams/{team_id}/players
GET    /teams/{team_id}/players/{player_id}
GET    /teams/{team_id}/players/{player_id}/scrims
```

## Data Rules

The website must preserve the data-quality rules learned from the Discord MVP:

- Do not show missing survival as death.
- Do not show missing spots as zero.
- Do not include missing spots in score calculation.
- Do not merge players with similar names unless account IDs match.
- Keep scrims grouped by exact scrim session name.
- Allow multiple uploads into the same scrim.
- Show sample size clearly.

## UI Direction

Theme:

- Dark competitive analytics dashboard
- Left navigation sidebar
- Compact metric cards
- Chart-heavy center content
- Tables for player stats and scrim history
- Clear green/red status indicators

Suggested palette:

- Background: near-black charcoal
- Panels: dark neutral gray
- Primary accent: electric violet
- Secondary accent: muted gold
- Positive: soft green
- Negative: muted red
- Text: off-white and cool gray

Avoid:

- Overly purple-only design
- Marketing landing page as the first screen
- Big hero sections
- Decorative cards that make the app feel like a preview

The first screen should be the actual dashboard, not a promotional page.

## MVP Build Phases

### Phase Web-0: API Cleanup

- Confirm current FastAPI routes.
- Add missing team and scrim list endpoints.
- Add scrim detail endpoint.
- Add upload endpoint that works outside Discord.
- Add upload status endpoint.
- Return unknown stat metadata for survival and spots.

Exit criteria:

- The frontend can fetch teams, scrims, reports, leaderboards, players, and upload status.

### Phase Web-1: Frontend Project Setup

- Add a frontend app directory.
- Install Next.js, React, TypeScript, Tailwind CSS, and chart library.
- Create base layout.
- Add sidebar navigation.
- Add API client.
- Add environment variable for backend URL.

Exit criteria:

- Website runs locally and can call the backend health endpoint.

### Phase Web-2: Dashboard Shell

- Build dashboard layout.
- Add stat cards.
- Add placeholder charts.
- Add recent scrims section.
- Add upload call-to-action.

Exit criteria:

- Dashboard looks like the intended product even before all data is wired.

### Phase Web-3: Real Dashboard Data

- Connect dashboard cards to real backend data.
- Show real recent scrims.
- Show real battle totals.
- Show real team averages.
- Handle empty states.

Exit criteria:

- Dashboard reflects the current local database.

### Phase Web-4: Scrim Pages

- Build scrims list page.
- Build scrim detail page.
- Add leaderboard table.
- Add player stat table.
- Add known/unknown stat display.

Exit criteria:

- User can open a scrim and see the same useful information as Discord, but easier to read.

### Phase Web-5: Upload Flow

- Build drag-and-drop upload.
- Support `.wotbreplay` files.
- Support zip upload.
- Show selected files before upload.
- Show processing status.
- Show parser failures.
- Link to completed report.

Exit criteria:

- User can upload a full scrim batch from the website and view the report.

### Phase Web-6: Player Pages

- Build player list.
- Build player profile.
- Add per-scrim history.
- Add tank usage.
- Add damage trend chart.

Exit criteria:

- User can evaluate one player across scrims.

### Phase Web-7: Polish

- Improve loading states.
- Improve error states.
- Add responsive layout.
- Add table sorting.
- Add date/scrim filters.
- Clean up visual consistency.

Exit criteria:

- Website feels usable enough for private team testing.

## Deployment Plan

### Local MVP

Run separately:

```text
FastAPI backend
Next.js frontend
SQLite database
Inline replay processing
```

### Private Alpha

Recommended:

```text
Frontend: Vercel or similar
Backend: Railway, Render, Fly.io, or VPS
Database: PostgreSQL
Worker: same host or separate worker process
Storage: local disk for MVP, object storage later
```

### Production Later

Add:

- PostgreSQL
- Redis
- Worker process
- Object storage for replay files
- Discord OAuth
- Team permissions
- Backups
- Logging
- Rate limits

## AI Features After MVP

AI should come after the dashboard is reliable. The AI layer should explain and summarize data the system already trusts.

### 1. AI Scrim Summary

Generate a short post-scrim recap.

Example output:

```text
JKR went 9-7 across 16 battles. Damage output was strongest from ropz___ and lecxm, while the lower-scoring losses were mostly tied to weaker damage consistency. Survival data is partially known, so conclusions about survival timing should be reviewed carefully.
```

Inputs:

- Scrim report
- Leaderboard
- Player stats
- Known/unknown data flags
- Win/loss record

### 2. AI Player Performance Notes

Generate player-specific notes.

Example output:

```text
DaMosquitoMan had strong impact across 8 battles with above-team-average damage. Because the sample is smaller than 16 battles, compare carefully against full-session players.
```

Inputs:

- Player report
- Team averages
- Score breakdown
- Battle count
- Tank usage

### 3. AI Roster Suggestions

Suggest a lineup based on score and sample size.

MVP version:

- Top 7 by score
- Warn about low battle counts
- Warn about missing data

Later version:

- Role balance
- Tank-class preferences
- Map-specific performance
- Recent form

### 4. AI Trend Detection

Detect improvements and drops.

Examples:

- Damage increased compared to last scrim.
- Win rate dropped over the last 3 scrims.
- Player has high damage but inconsistent output.
- Player performs better in heavies than mediums.

Inputs:

- Player history
- Scrim history
- Tank history

### 5. AI Coaching Notes

Generate improvement suggestions from stats.

Examples:

- Improve consistency.
- Review games where damage was far below average.
- Pair player with more aggressive lineup if they perform better in wins.
- Avoid overreacting to low samples.

Important:

The AI should not invent things that are not in the data. If spots or survival are unknown, the AI should say that clearly.

### 6. AI Scrim Report Export

Generate a shareable report for Discord or team chats.

Output formats:

- Short Discord summary
- Long report
- Coach notes
- Player notes

### 7. AI Anomaly Detection

Flag suspicious or unusual data.

Examples:

- Player battle count does not match expected scrim size.
- Player appears on both teams.
- Tank ID has no known name.
- Replay parser returned missing fields.
- Score changed heavily due to missing data.

This would help prevent misleading reports.

### 8. AI Query Assistant

Allow natural-language questions.

Examples:

```text
Who improved the most since last scrim?
Which players had the best damage consistency?
Who should start based on the last 3 scrims?
Which tanks did we use most?
```

This should be implemented only after the structured dashboard queries are solid.

## AI Safety And Accuracy Rules

The AI layer must follow these rules:

- Never treat unknown data as zero.
- Mention sample size.
- Mention missing data when relevant.
- Do not claim map-specific or role-specific insights unless those fields exist.
- Do not merge similar player names unless account IDs match.
- Prefer plain explanations over fake certainty.

## Recommended First AI Feature

Start with AI Scrim Summary.

Reason:

- It is easy to understand.
- It uses data we already calculate.
- It adds value quickly.
- It can be shown on the scrim detail page.
- It can also be posted by the Discord bot later.

MVP prompt inputs:

- Team name
- Scrim name
- Battles
- Win rate
- Average damage
- Leaderboard top 5
- Players with low sample size
- Unknown fields

Output:

- 3 to 5 sentence summary
- 3 bullet key takeaways
- 1 caution about missing/low-confidence data, if needed

## Website MVP Success Criteria

The website MVP is successful when:

- A user can create/select a team.
- A user can create/select a scrim.
- A user can upload replay files or a zip.
- The website processes the files.
- The user can see a scrim report.
- The user can see a leaderboard.
- The user can open player profiles.
- Unknown stats are displayed honestly.
- The dashboard is easier to use than Discord commands.

## Recommended Next Step

Start with Phase Web-0 and Phase Web-1:

1. Clean up frontend-ready API endpoints.
2. Scaffold the Next.js frontend.
3. Build the dashboard shell.
4. Connect the dashboard to real local data.

Once that works, upload flow becomes the next major milestone.
