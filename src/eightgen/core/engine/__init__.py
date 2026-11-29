"""EightGen Engine v2 — runtime, blueprint planner, compiler, verifier, and synthesizers."""

from eightgen.core.engine.archetypes import (
    build_brick_breaker_game,
    build_cyber_snake_game,
    build_flappy_drone_game,
    build_game_for_blueprint,
    build_platformer_game,
    build_smart_archetype,
    build_space_shooter_game,
)
from eightgen.core.engine.blueprint import (
    GameBlueprint,
    ThemePalette,
    build_game_blueprint,
    detect_theme_palette,
    infer_game_title,
)
from eightgen.core.engine.compiler import EngineCompiler
from eightgen.core.engine.runtime import EIGHTGEN_RUNTIME_JS
from eightgen.core.engine.synthesizers import (
    SYNTHESIZER_MAP,
    synthesize_game,
    synthesize_game_for_blueprint,
)
from eightgen.core.engine.verifier import RuntimeVerifier

__all__ = [
    "EIGHTGEN_RUNTIME_JS",
    "EngineCompiler",
    "GameBlueprint",
    "RuntimeVerifier",
    "SYNTHESIZER_MAP",
    "ThemePalette",
    "build_brick_breaker_game",
    "build_cyber_snake_game",
    "build_flappy_drone_game",
    "build_game_blueprint",
    "build_game_for_blueprint",
    "build_platformer_game",
    "build_smart_archetype",
    "build_space_shooter_game",
    "detect_theme_palette",
    "infer_game_title",
    "synthesize_game",
    "synthesize_game_for_blueprint",
]
