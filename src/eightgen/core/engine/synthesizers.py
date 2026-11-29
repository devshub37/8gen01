"""Unified genre synthesizer registry for EightGen Engine v2."""

from __future__ import annotations

from typing import Callable, Dict, Optional

from eightgen.core.engine.blueprint import GameBlueprint, build_game_blueprint
from eightgen.core.engine.synthesizers_action import (
    synth_adventure,
    synth_asteroids,
    synth_flappy,
    synth_platformer,
    synth_racing,
    synth_runner,
    synth_space_shooter,
    synth_twin_stick,
)
from eightgen.core.engine.synthesizers_arcade import (
    synth_breakout,
    synth_fighting,
    synth_physics_slingshot,
    synth_pong,
    synth_puzzle,
    synth_rhythm,
    synth_snake,
    synth_tetris,
    synth_tower_defense,
)

SynthesizerFn = Callable[[GameBlueprint, Optional[str]], str]

SYNTHESIZER_MAP: Dict[str, SynthesizerFn] = {
    "space-shooter": synth_space_shooter,
    "twin-stick": synth_twin_stick,
    "asteroids": synth_asteroids,
    "platformer": synth_platformer,
    "runner": synth_runner,
    "flappy": synth_flappy,
    "racing": synth_racing,
    "adventure": synth_adventure,
    "snake": synth_snake,
    "breakout": synth_breakout,
    "pong": synth_pong,
    "tetris": synth_tetris,
    "puzzle": synth_puzzle,
    "tower-defense": synth_tower_defense,
    "rhythm": synth_rhythm,
    "physics-slingshot": synth_physics_slingshot,
    "fighting": synth_fighting,
    # General arcade falls back to high-energy twin-stick / space action
    "arcade": synth_twin_stick,
}


def synthesize_game_for_blueprint(
    blueprint: GameBlueprint,
    title_override: Optional[str] = None,
) -> str:
    """Compile a full, playable, theme-matched game for the given GameBlueprint."""
    fn = SYNTHESIZER_MAP.get(blueprint.spec.id, synth_space_shooter)
    return fn(blueprint, title_override)


def synthesize_game(
    prompt: str,
    category: str = "",
    game_reference: Optional[str] = None,
    title_override: Optional[str] = None,
) -> str:
    """Plan a GameBlueprint from prompt/category and compile a playable game."""
    bp = build_game_blueprint(prompt, category or None, game_reference=game_reference)
    return synthesize_game_for_blueprint(bp, title_override=title_override)
