from app.services.reports import PlayerComparison, PlayerReport, TeamReport


def format_percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def format_survival_rate(value: float, known_count: int, total_count: int) -> str:
    if known_count == 0:
        return f"unknown (0/{total_count} known)"
    return f"{format_percent(value)} ({known_count}/{total_count} known)"


def format_player_survival(stats) -> str:
    return format_survival_rate(
        stats.survival_rate,
        stats.survival_entries,
        stats.battles_played,
    )


def format_team_survival(stats) -> str:
    return format_survival_rate(
        stats.survival_rate,
        stats.survival_entries,
        stats.participant_entries,
    )


def format_average_spots(value: float, known_count: int, total_count: int) -> str:
    if known_count == 0:
        return f"unknown (0/{total_count} known)"
    return f"{value:.2f} ({known_count}/{total_count} known)"


def format_player_spots(stats) -> str:
    return format_average_spots(
        stats.average_spots,
        stats.spot_entries,
        stats.battles_played,
    )


def format_team_spots(stats) -> str:
    return format_average_spots(
        stats.average_spots,
        stats.spot_entries,
        stats.participant_entries,
    )


def format_score(report: PlayerReport) -> str:
    if report.performance_score is None:
        return "No score"
    sample = "" if report.performance_score.meets_minimum_battles else " (low sample)"
    return f"{report.performance_score.score:.2f}{sample}"


def format_sample_note(report: PlayerReport) -> str:
    if report.performance_score is None or report.performance_score.meets_minimum_battles:
        return ""
    return "\nSample warning: use this rating carefully until more scrim battles are uploaded."


def format_player_report(report: PlayerReport) -> str:
    stats = report.stats
    tanks = ", ".join(f"{name} x{count}" for name, count in stats.most_used_tanks[:3])
    tanks = tanks or "No tanks yet"
    score = format_score(report)
    return (
        f"**{stats.nickname}**\n"
        f"Score: {score}\n"
        f"Battles: {stats.battles_played}\n"
        f"Avg damage: {stats.average_damage:.0f}\n"
        f"Avg kills: {stats.average_kills:.2f}\n"
        f"Survival: {format_player_survival(stats)}\n"
        f"Avg spots: {format_player_spots(stats)}\n"
        f"Win rate: {format_percent(stats.win_rate)}\n"
        f"Most used tanks: {tanks}"
        f"{format_sample_note(report)}"
    )


def format_leaderboard(reports: list[PlayerReport], *, limit: int | None = None) -> str:
    if not reports:
        return "No scrim stats yet."

    lines = ["**Scrim Leaderboard**"]
    visible_reports = reports[:limit] if limit is not None else reports
    for index, report in enumerate(visible_reports, start=1):
        lines.append(
            f"{index}. {report.stats.nickname} - {format_score(report)} "
            f"({report.stats.battles_played} battles, "
            f"{report.stats.average_damage:.0f} avg dmg)"
        )
    return "\n".join(lines)


def format_comparison(comparison: PlayerComparison) -> str:
    a = comparison.player_a
    b = comparison.player_b
    sample_note = (
        "\nSample warning: use low-sample ratings carefully until more scrim battles are uploaded."
        if (
            (a.performance_score and not a.performance_score.meets_minimum_battles)
            or (b.performance_score and not b.performance_score.meets_minimum_battles)
        )
        else ""
    )
    return (
        f"**{a.stats.nickname} vs {b.stats.nickname}**\n"
        f"Score: {format_score(a)} vs {format_score(b)}\n"
        f"Avg damage: {a.stats.average_damage:.0f} vs {b.stats.average_damage:.0f}\n"
        f"Survival: {format_player_survival(a.stats)} vs "
        f"{format_player_survival(b.stats)}\n"
        f"Avg spots: {format_player_spots(a.stats)} vs {format_player_spots(b.stats)}\n"
        f"Win rate: {format_percent(a.stats.win_rate)} vs {format_percent(b.stats.win_rate)}"
        f"{sample_note}"
    )


def format_team_report(report: TeamReport) -> str:
    stats = report.team_stats
    return (
        f"**{stats.team_name} Scrim Report**\n"
        f"Battles: {stats.battles_played}\n"
        f"Avg damage: {stats.average_damage:.0f}\n"
        f"Survival: {format_team_survival(stats)}\n"
        f"Win rate: {format_percent(stats.win_rate)}\n"
        f"Avg spots: {format_team_spots(stats)}\n\n"
        f"{format_leaderboard(report.leaderboard)}"
    )
