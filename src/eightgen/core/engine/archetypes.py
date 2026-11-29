"""Production-grade game archetypes compiled on EightGenRuntime (EG)."""

from __future__ import annotations

from typing import Optional

from eightgen.core.engine.blueprint import GameBlueprint, build_game_blueprint
from eightgen.core.engine.synthesizers import synthesize_game_for_blueprint
from eightgen.core.engine.synthesizers_action import (
    synth_flappy,
    synth_platformer,
    synth_space_shooter,
)
from eightgen.core.engine.synthesizers_arcade import (
    synth_breakout,
    synth_snake,
)


def build_platformer_game(title: str = "Neon Leap") -> str:
    """Precision platformer with coyote time, jump buffering, and touch controls."""
    bp = build_game_blueprint(title, category="platformer")
    return synth_platformer(bp, title=title)


def build_space_shooter_game(title: str = "Neon Space Defender") -> str:
    """Polished Space Shooter with procedural pixel sprites, waves, and boss fights."""
    bp = build_game_blueprint(title, category="shooter")
    return synth_space_shooter(bp, title=title)


def build_brick_breaker_game(title: str = "Quantum Breakout") -> str:
    """Breakout brick breaker with multiball, paddle english, and combo audio."""
    bp = build_game_blueprint(f"breakout {title}", category="arcade")
    return synth_breakout(bp, title=title)


def build_cyber_snake_game(title: str = "Cyber Snake 2099") -> str:
    """Grid snake with turn queue, smooth interpolation, and slow-mo golden fruit."""
    bp = build_game_blueprint(f"snake {title}", category="arcade")
    return synth_snake(bp, title=title)


def build_flappy_drone_game(title: str = "Aero Drone Odyssey") -> str:
    """One-button flyer with smooth physics, bonus orbs, and grid parallax."""
    bp = build_game_blueprint(f"flappy drone {title}", category="arcade")
    return synth_flappy(bp, title=title)


def build_game_for_blueprint(blueprint: GameBlueprint) -> str:
    """Compile a full, playable, theme-matched game from a GameBlueprint."""
    return synthesize_game_for_blueprint(blueprint)


def build_smart_archetype(
    prompt: str,
    category: str = "",
    game_reference: Optional[str] = None,
) -> str:
    """Match prompt and category to the best genre synthesizer and theme palette."""
    bp = build_game_blueprint(prompt, category or None, game_reference=game_reference)
    title = bp.title

    if bp.spec.id == "platformer" and "neon leap" not in title.lower():
        title = f"Neon Leap: {title}"
    elif bp.spec.id == "space-shooter" and not any(
        w in title.lower() for w in ("space", "defender")
    ):
        title = f"Space Defender: {title}"
    elif bp.spec.id == "snake" and "snake" not in title.lower():
        title = f"Cyber Snake: {title}"
    elif bp.spec.id == "breakout" and not any(
        w in title.lower() for w in ("breakout", "brick")
    ):
        title = f"Breakout: {title}"
    elif bp.spec.id == "flappy" and not any(
        w in title.lower() for w in ("drone", "odyssey", "flappy")
    ):
        title = f"Aero Drone: {title}"

    return synthesize_game_for_blueprint(bp, title_override=title)
