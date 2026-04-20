MAX_INDEX_VALUE = 2.0


def clamp(value: float, minimum: float = 0.0, maximum: float = MAX_INDEX_VALUE) -> float:
    return max(minimum, min(maximum, value))


def safe_index(player_value: float, baseline_value: float) -> float:
    if baseline_value <= 0:
        return MAX_INDEX_VALUE if player_value > 0 else 0.0
    return clamp(player_value / baseline_value)
