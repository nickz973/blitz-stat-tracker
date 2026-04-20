KNOWN_TANK_NAMES_BY_ID = {
    "4481": "Kranvagn",
    "5505": "TVP T 50/51",
    "6145": "IS-4",
    "6929": "Maus",
    "12849": "WZ-122 TM",
    "20097": "Felice",
    "24321": "T-100 LT",
    "24609": "Concept 1B",
    "28689": "Rheinmetall Panzerwagen",
}


def resolve_tank_name(tank_id: str | None, explicit_name: str | None = None) -> str | None:
    if explicit_name:
        return explicit_name
    if tank_id is None:
        return None
    return KNOWN_TANK_NAMES_BY_ID.get(tank_id, f"Tank {tank_id}")
