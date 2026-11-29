"""Comprehensive unit tests for EightGen Engine v2."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, List

import pytest
from starlette.testclient import TestClient

from eightgen.config.settings import Settings
from eightgen.core.engine.blueprint import build_game_blueprint, detect_theme_palette
from eightgen.core.engine.compiler import EngineCompiler
from eightgen.core.engine.design_knowledge import DESIGN_SPECS
from eightgen.core.engine.runtime import RUNTIME_PLACEHOLDER, RUNTIME_START_MARKER
from eightgen.core.engine.synthesizers import synthesize_game, synthesize_game_for_blueprint
from eightgen.core.engine.verifier import RuntimeVerifier
from eightgen.core.generator import GameGenerator
from eightgen.core.refiner import GameRefiner
from eightgen.core.validator import GameValidator
from eightgen.llm.base import LLMMessage, LLMProvider, LLMResponse
from eightgen.llm.prompt_builder import PromptBuilder
from eightgen.server.app import create_app


_COMPACT_EG_GAME = """```html
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>Pulse Dodge</title></head>
<body>
  <div id="eg-shell"><canvas id="gameCanvas"></canvas></div>
  <!-- 8GEN_RUNTIME -->
  <script>
    let px = 400;
    EG.create({
      title: 'Pulse Dodge',
      width: 800,
      height: 600,
      touchMode: 'dpad',
      init(g) { px = 400; },
      update(dt, g) {
        const ax = EG.input.axis();
        px = EG.phys.clamp(px + ax.x * 300 * dt, 20, 780);
        if (EG.input.justAction()) { g.addScore(10); EG.sfx.laser(); }
      },
      draw(ctx, g) {
        ctx.fillStyle = '#070b14';
        ctx.fillRect(0, 0, 800, 600);
        ctx.fillStyle = '#38bdf8';
        ctx.fillRect(px - 15, 500, 30, 30);
      }
    });
  </script>
</body>
</html>
```"""


def test_engine_compiler_bundles_and_strips_idempotently():
    raw = _COMPACT_EG_GAME.replace("```html\n", "").replace("\n```", "")
    compiled = EngineCompiler.compile(raw)
    assert RUNTIME_START_MARKER in compiled
    assert RUNTIME_PLACEHOLDER not in compiled
    assert "#eg-touch-layer" in compiled
    assert GameValidator.validate(compiled).is_valid

    # Compiling again must not duplicate the runtime block
    compiled_twice = EngineCompiler.compile(compiled)
    assert compiled_twice.count(RUNTIME_START_MARKER) == 1

    # Stripping removes the heavy runtime block and restores placeholder
    stripped = EngineCompiler.strip_runtime(compiled)
    assert RUNTIME_START_MARKER not in stripped
    assert RUNTIME_PLACEHOLDER in stripped
    assert len(stripped) < len(compiled) / 2

    # Re-compiling restores full validity
    recompiled = EngineCompiler.compile(stripped)
    assert GameValidator.validate(recompiled).is_valid


def test_theme_palette_detection_and_blueprint():
    assert detect_theme_palette("lava volcano dragon platformer").id == "inferno"
    assert detect_theme_palette("deep underwater submarine shooter").id == "ocean"
    assert detect_theme_palette("zombie toxic mutant arena").id == "toxic"
    assert detect_theme_palette("synthwave outrun sunset racer").id == "sunset"

    bp = build_game_blueprint("Make a frost glacier celeste platformer")
    assert bp.spec.id == "platformer"
    assert bp.theme.id == "arctic"
    assert bp.touch_mode == "platformer"
    assert bp.canvas_width == 960 and bp.canvas_height == 540


def test_all_18_synthesized_genres_pass_validation_and_runtime_probe():
    for spec in DESIGN_SPECS:
        bp = build_game_blueprint(spec.label, category=spec.category)
        bp = replace(bp, spec=spec)
        html = synthesize_game_for_blueprint(bp)
        res = GameValidator.validate(html)
        assert res.is_valid, f"{spec.id} failed validation: {res.errors}"
        assert not res.warnings, f"{spec.id} emitted warnings: {res.warnings}"
        assert "Sound.shoot(" not in html


def test_runtime_verifier_catches_runtime_crashes_and_blank_canvas():
    # 1. Runtime ReferenceError inside rAF loop
    crash_html = """<!DOCTYPE html><html><body>
    <canvas id="c" width="400" height="300"></canvas>
    <script>
      const ctx = document.getElementById('c').getContext('2d');
      function loop() { nonExistentUpdateCall(); ctx.fillRect(0, 0, 10, 10); requestAnimationFrame(loop); }
      window.addEventListener('keydown', () => {});
      requestAnimationFrame(loop);
    </script></body></html>"""
    val = GameValidator.validate(crash_html)
    assert not val.is_valid
    assert any("runtime error" in e.lower() for e in val.errors)

    # 2. Blank canvas (syntax valid, rAF runs, draws 0 operations)
    blank_html = """<!DOCTYPE html><html><body>
    <canvas id="c" width="400" height="300"></canvas>
    <script>
      const c = document.getElementById('c');
      function loop() { requestAnimationFrame(loop); }
      window.addEventListener('keydown', (e) => { e.preventDefault(); });
      requestAnimationFrame(loop);
    </script></body></html>"""
    val_blank = GameValidator.validate(blank_html)
    assert not val_blank.is_valid
    assert any("blank screen" in e.lower() for e in val_blank.errors)

    # 3. Runtime crash triggered only on keydown / Space input
    input_crash_html = """<!DOCTYPE html><html><body>
    <canvas id="c" width="400" height="300"></canvas>
    <script>
      const ctx = document.getElementById('c').getContext('2d');
      function loop() { ctx.fillRect(0, 0, 20, 20); requestAnimationFrame(loop); }
      window.addEventListener('keydown', (e) => { if (e.code === 'Space') brokenFireHandler(); });
      requestAnimationFrame(loop);
    </script></body></html>"""
    err = RuntimeVerifier.probe(input_crash_html)
    assert err is not None and "brokenFireHandler" in err


@pytest.mark.asyncio
async def test_generator_self_heals_runtime_error_using_stripped_fix_prompt(tmp_path):
    class TwoStepRepairProvider(LLMProvider):
        def __init__(self):
            self.model = "mock-repair"
            self.prompts_seen: List[str] = []
            self.calls = 0

        async def generate(self, messages: List[LLMMessage], **kwargs: Any) -> LLMResponse:
            self.calls += 1
            self.prompts_seen.append(messages[-1].content)
            if self.calls == 1:
                bad = _COMPACT_EG_GAME.replace(
                    "px = EG.phys.clamp(px + ax.x * 300 * dt, 20, 780);",
                    "px = brokenHelperDoesNotExist(px);",
                )
                return LLMResponse(content=bad, model=self.model)
            return LLMResponse(content=_COMPACT_EG_GAME, model=self.model)

        async def stream(self, messages: List[LLMMessage], **kwargs: Any):
            yield (await self.generate(messages, **kwargs)).content

        async def list_models(self) -> List[str]:
            return [self.model]

        async def is_healthy(self) -> bool:
            return True

    settings = Settings(
        output_dir=tmp_path / "games",
        db_path=tmp_path / "8gen.db",
        auto_open=False,
        max_retries=2,
        learn_from_web=False,
    )
    settings.ensure_directories()
    provider = TwoStepRepairProvider()
    gen = GameGenerator(provider, PromptBuilder(), settings)
    html = await gen.generate("Make a neon pulse dodge game")

    assert provider.calls == 2
    assert "brokenHelperDoesNotExist" in provider.prompts_seen[1]
    assert RUNTIME_START_MARKER not in provider.prompts_seen[1]
    assert RUNTIME_START_MARKER in html
    assert GameValidator.validate(html).is_valid


@pytest.mark.asyncio
async def test_refiner_strips_and_rebundles_eg_runtime(tmp_path):
    seen_refine_prompts: List[str] = []

    class RefineProvider(LLMProvider):
        model = "mock-refine"

        async def generate(self, messages: List[LLMMessage], **kwargs: Any) -> LLMResponse:
            seen_refine_prompts.append(messages[-1].content)
            return LLMResponse(
                content=_COMPACT_EG_GAME.replace("Pulse Dodge", "Pulse Dodge Turbo"),
                model=self.model,
            )

        async def stream(self, messages: List[LLMMessage], **kwargs: Any):
            yield (await self.generate(messages, **kwargs)).content

        async def list_models(self) -> List[str]:
            return ["mock-refine"]

        async def is_healthy(self) -> bool:
            return True

    settings = Settings(
        output_dir=tmp_path / "games",
        db_path=tmp_path / "8gen.db",
        auto_open=False,
        max_retries=2,
        learn_from_web=False,
    )
    settings.ensure_directories()
    compiled_base = EngineCompiler.compile(
        _COMPACT_EG_GAME.replace("```html\n", "").replace("\n```", "")
    )
    refiner = GameRefiner(RefineProvider(), PromptBuilder(), settings)
    refined = await refiner.refine("game1", compiled_base, "rename to turbo")

    assert seen_refine_prompts
    assert RUNTIME_START_MARKER not in seen_refine_prompts[0]
    assert RUNTIME_PLACEHOLDER in seen_refine_prompts[0]
    assert RUNTIME_START_MARKER in refined
    assert "Pulse Dodge Turbo" in refined
    assert GameValidator.validate(refined).is_valid


def test_new_archetype_routes_and_smart_synthesis(monkeypatch, tmp_path):
    monkeypatch.setenv("EIGHTGEN_OUTPUT_DIR", str(tmp_path / "games"))
    monkeypatch.setenv("EIGHTGEN_DB_PATH", str(tmp_path / "8gen.db"))

    app = create_app()
    client = TestClient(app)
    for slug in ("twin-stick", "tetris", "racing", "tower-defense", "asteroids"):
        res = client.get(f"/api/games/archetype/{slug}")
        assert res.status_code == 200
        assert "<!DOCTYPE html>" in res.text
        assert RUNTIME_START_MARKER in res.text

    td_html = synthesize_game("Build a cyber tower defense with frost turrets")
    assert GameValidator.validate(td_html).is_valid
    assert "TOWER" in td_html
