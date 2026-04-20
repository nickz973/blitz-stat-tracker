import os
import shlex

from app.core.config import get_settings
from app.parser.external_parser import ExternalReplayParser
from app.parser.replay_parser import FakeReplayParser, ReplayParser, ReplayParserError


def get_replay_parser() -> ReplayParser:
    settings = get_settings()
    mode = settings.replay_parser_mode.strip().lower()

    if mode == "fake":
        return FakeReplayParser()

    if mode == "external":
        return ExternalReplayParser(
            shlex.split(settings.replay_parser_command, posix=os.name != "nt"),
            parser_version=settings.replay_parser_version or None,
        )

    raise ReplayParserError(f"Unsupported replay parser mode: {settings.replay_parser_mode}")
