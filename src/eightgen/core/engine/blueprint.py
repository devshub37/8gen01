"""Blueprint & Theme Palette planner for EightGen Engine v2.

Turns a raw user prompt, optional category, and optional reference game into a
structured ``GameBlueprint`` with cohesive color theming, optimal logical
canvas aspect ratio, cross-platform touch control layout, and genre physics
contracts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional, Tuple

from eightgen.core.engine.design_knowledge import DesignSpec, detect_design_spec


@dataclass(frozen=True)
class ThemePalette:
    """Cohesive color theme for synthesized and LLM-generated games."""

    id: str
    name: str
    bg: str
    bg2: str
    surface: str
    primary: str
    secondary: str
    accent: str
    danger: str
    success: str
    text: str
    muted: str
    keywords: Tuple[str, ...]


THEME_PALETTES: Tuple[ThemePalette, ...] = (
    ThemePalette(
        id="inferno",
        name="Inferno Forge",
        bg="#110608",
        bg2="#240a0e",
        surface="#2d1317",
        primary="#fb923c",
        secondary="#f43f5e",
        accent="#facc15",
        danger="#ef4444",
        success="#34d399",
        text="#fff7ed",
        muted="#fdba74",
        keywords=("lava", "fire", "flame", "hell", "demon", "volcano", "inferno", "magma", "dragon", "ember"),
    ),
    ThemePalette(
        id="forest",
        name="Verdant Wilds",
        bg="#06130d",
        bg2="#0e261b",
        surface="#173828",
        primary="#34d399",
        secondary="#a3e635",
        accent="#facc15",
        danger="#fb7185",
        success="#4ade80",
        text="#ecfdf5",
        muted="#86efac",
        keywords=("forest", "jungle", "nature", "green", "leaf", "wood", "zelda", "fantasy", "elf", "garden", "meadow"),
    ),
    ThemePalette(
        id="ocean",
        name="Abyssal Tide",
        bg="#04111d",
        bg2="#0a243b",
        surface="#133452",
        primary="#22d3ee",
        secondary="#2dd4bf",
        accent="#fde047",
        danger="#fb7185",
        success="#34d399",
        text="#ecfeff",
        muted="#67e8f9",
        keywords=("ocean", "sea", "water", "underwater", "aqua", "submarine", "fish", "pirate", "coral", "shark"),
    ),
    ThemePalette(
        id="arctic",
        name="Glacier Frost",
        bg="#07131f",
        bg2="#10283d",
        surface="#1c3b57",
        primary="#7dd3fc",
        secondary="#bae6fd",
        accent="#fde047",
        danger="#f43f5e",
        success="#34d399",
        text="#f0f9ff",
        muted="#93c5fd",
        keywords=("ice", "snow", "arctic", "frost", "winter", "glacier", "cold", "frozen", "penguin"),
    ),
    ThemePalette(
        id="sunset",
        name="Synthwave Sunset",
        bg="#140824",
        bg2="#2a1045",
        surface="#391859",
        primary="#f472b6",
        secondary="#22d3ee",
        accent="#fb923c",
        danger="#fb7185",
        success="#34d399",
        text="#fdf4ff",
        muted="#f0abfc",
        keywords=("synthwave", "sunset", "vaporwave", "outrun", "retrowave", "80s", "miami", "disco"),
    ),
    ThemePalette(
        id="retro-crt",
        name="Phosphor CRT",
        bg="#030d05",
        bg2="#081c0c",
        surface="#103016",
        primary="#4ade80",
        secondary="#86efac",
        accent="#facc15",
        danger="#f87171",
        success="#22c55e",
        text="#dcfce7",
        muted="#86efac",
        keywords=("gameboy", "crt", "phosphor", "terminal", "matrix", "hacker", "monochrome", "ascii"),
    ),
    ThemePalette(
        id="desert",
        name="Solar Dune",
        bg="#171007",
        bg2="#2b1e0c",
        surface="#402d13",
        primary="#fbbf24",
        secondary="#2dd4bf",
        accent="#fef08a",
        danger="#ef4444",
        success="#34d399",
        text="#fefce8",
        muted="#fcd34d",
        keywords=("desert", "sand", "dune", "dino", "egypt", "pyramid", "canyon", "western", "safari"),
    ),
    ThemePalette(
        id="toxic",
        name="Biohazard Lab",
        bg="#081108",
        bg2="#122411",
        surface="#1d361b",
        primary="#a3e635",
        secondary="#2dd4bf",
        accent="#facc15",
        danger="#f43f5e",
        success="#4ade80",
        text="#f7fee7",
        muted="#bef264",
        keywords=("zombie", "toxic", "slime", "mutant", "bio", "poison", "virus", "radioactive", "acid", "alien"),
    ),
    ThemePalette(
        id="cosmic",
        name="Cosmic Nebula",
        bg="#060717",
        bg2="#121036",
        surface="#1e1b4b",
        primary="#a78bfa",
        secondary="#38bdf8",
        accent="#fde047",
        danger="#f43f5e",
        success="#34d399",
        text="#eef2ff",
        muted="#c4b5fd",
        keywords=("cosmic", "nebula", "void", "galaxy", "astral", "magic", "wizard", "arcane", "star", "space"),
    ),
    ThemePalette(
        id="royal",
        name="Royal Vault",
        bg="#0d0a1a",
        bg2="#1d1538",
        surface="#2c2152",
        primary="#fbbf24",
        secondary="#818cf8",
        accent="#fef08a",
        danger="#f43f5e",
        success="#34d399",
        text="#fefce8",
        muted="#fde68a",
        keywords=("knight", "castle", "royal", "king", "medieval", "sword", "gold", "treasure", "dungeon", "crown"),
    ),
    ThemePalette(
        id="cyberpunk",
        name="Cyber Neon",
        bg="#070b14",
        bg2="#111c33",
        surface="#1e293b",
        primary="#38bdf8",
        secondary="#ec4899",
        accent="#f59e0b",
        danger="#f43f5e",
        success="#10b981",
        text="#f8fafc",
        muted="#94a3b8",
        keywords=("cyber", "cyberpunk", "neon", "laser", "robot", "mech", "drone", "futuristic", "tech", "arcade"),
    ),
)

DEFAULT_THEME = THEME_PALETTES[-1]  # cyberpunk

_GENRE_CANVAS_SIZE = {
    "platformer": (960, 540),
    "runner": (880, 460),
    "racing": (900, 600),
    "flappy": (480, 640),
    "tetris": (520, 640),
    "snake": (600, 600),
    "puzzle": (600, 620),
    "pong": (800, 500),
    "asteroids": (900, 640),
    "rhythm": (560, 640),
    "physics-slingshot": (900, 560),
    "tower-defense": (880, 580),
    "adventure": (840, 580),
    "twin-stick": (860, 620),
    "fighting": (880, 520),
    "breakout": (800, 600),
    "space-shooter": (800, 600),
    "arcade": (800, 600),
}

_GENRE_TOUCH_MODE = {
    "platformer": "platformer",
    "runner": "tap",
    "flappy": "tap",
    "snake": "dpad",
    "tetris": "dpad",
    "twin-stick": "twinstick",
    "asteroids": "platformer",
    "space-shooter": "paddle",
    "breakout": "paddle",
    "pong": "paddle",
    "racing": "dpad",
    "adventure": "dpad",
    "fighting": "platformer",
    "rhythm": "none",
    "puzzle": "none",
    "physics-slingshot": "none",
    "tower-defense": "none",
    "arcade": "dpad",
}

_STOP_TITLE_WORDS = frozenset({
    "make", "create", "build", "generate", "design", "write", "give",
    "me", "a", "an", "the", "with", "and", "or", "for", "of", "in", "on",
    "game", "html5", "html", "play", "playable", "instant", "simple", "like",
    "style", "styled", "please", "that", "has", "have", "using", "via",
})


def infer_game_title(prompt: str, fallback: str = "Arcade Odyssey") -> str:
    """Derive a crisp, clean game title from a natural-language prompt."""
    text = prompt or ""
    quoted = re.search(r'["“]([^"”\n]{3,60})["”]', text)
    if quoted:
        candidate = quoted.group(1).strip()
        if candidate:
            return candidate
    words = [
        re.sub(r"[^A-Za-z0-9'-]", "", w)
        for w in text.split()
    ]
    kept = [
        w.capitalize() if not w.isupper() else w
        for w in words
        if len(w) > 1 and w.lower() not in _STOP_TITLE_WORDS
    ]
    if not kept:
        return fallback
    return " ".join(kept[:4])


def detect_theme_palette(prompt: str, spec: Optional[DesignSpec] = None) -> ThemePalette:
    """Pick a cohesive ThemePalette matched to prompt keywords or genre mood."""
    text = f"{prompt or ''}".lower()
    best_theme: Optional[ThemePalette] = None
    best_score = 0

    for theme in THEME_PALETTES:
        score = 0
        for kw in theme.keywords:
            if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", text):
                score += 1
        if score > best_score:
            best_score = score
            best_theme = theme

    if best_theme is not None:
        return best_theme

    # Genre-sensitive default when no mood word is present
    if spec:
        if spec.id in ("space-shooter", "asteroids", "twin-stick"):
            return next(t for t in THEME_PALETTES if t.id == "cosmic")
        if spec.id in ("adventure", "tower-defense"):
            return next(t for t in THEME_PALETTES if t.id == "royal")
        if spec.id in ("runner",):
            return next(t for t in THEME_PALETTES if t.id == "desert")
        if spec.id in ("racing", "rhythm"):
            return next(t for t in THEME_PALETTES if t.id == "sunset")
    return DEFAULT_THEME


@dataclass(frozen=True)
class GameBlueprint:
    """Complete architectural blueprint driving both LLM synthesis and instant engines."""

    title: str
    prompt: str
    spec: DesignSpec
    theme: ThemePalette
    canvas_width: int
    canvas_height: int
    touch_mode: str
    learned_context: str = ""

    def to_runtime_palette_js(self) -> str:
        """Return JS object literal for EG.create({ palette: ... })."""
        t = self.theme
        return (
            f"{{ bg: '{t.bg}', bg2: '{t.bg2}', surface: '{t.surface}', "
            f"primary: '{t.primary}', secondary: '{t.secondary}', accent: '{t.accent}', "
            f"danger: '{t.danger}', success: '{t.success}', text: '{t.text}', muted: '{t.muted}' }}"
        )

    def render_prompt_section(self) -> str:
        """Render concise engine blueprint parameters for the LLM prompt."""
        t = self.theme
        return (
            f"ENGINE BLUEPRINT:\n"
            f"- Title: {self.title}\n"
            f"- Genre: {self.spec.label} ({self.spec.id})\n"
            f"- Canvas: {self.canvas_width}x{self.canvas_height} | Touch Layout: '{self.touch_mode}'\n"
            f"- Theme '{t.name}': bg={t.bg}, bg2={t.bg2}, surface={t.surface}, "
            f"primary={t.primary}, secondary={t.secondary}, accent={t.accent}, "
            f"danger={t.danger}, success={t.success}"
        )


def build_game_blueprint(
    prompt: str,
    category: Optional[str] = None,
    game_reference: Optional[str] = None,
    learned_context: str = "",
) -> GameBlueprint:
    """Create a complete GameBlueprint for the given request."""
    spec = detect_design_spec(prompt, category, game_reference)
    theme = detect_theme_palette(prompt, spec)
    title = infer_game_title(prompt, fallback=spec.label)
    w, h = _GENRE_CANVAS_SIZE.get(spec.id, (800, 600))
    touch_mode = _GENRE_TOUCH_MODE.get(spec.id, "dpad")
    return GameBlueprint(
        title=title,
        prompt=prompt,
        spec=spec,
        theme=theme,
        canvas_width=w,
        canvas_height=h,
        touch_mode=touch_mode,
        learned_context=learned_context,
    )
