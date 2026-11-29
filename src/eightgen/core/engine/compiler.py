"""Engine compiler that bundles EightGenRuntime (EG) into generated HTML5 games."""

from __future__ import annotations

import re
from typing import Optional

from eightgen.core.engine.blueprint import GameBlueprint
from eightgen.core.engine.runtime import (
    EIGHTGEN_RUNTIME_JS,
    EIGHTGEN_SHELL_CSS,
    EIGHTGEN_TOUCH_CSS,
    RUNTIME_END_MARKER,
    RUNTIME_PLACEHOLDER,
    RUNTIME_START_MARKER,
)

_TOUCH_CSS_START = "/* 8GEN:TOUCH_CSS:START */"
_TOUCH_CSS_END = "/* 8GEN:TOUCH_CSS:END */"

_RUNTIME_SCRIPT_RE = re.compile(
    r"<script\b[^>]*>\s*"
    + re.escape(RUNTIME_START_MARKER)
    + r".*?"
    + re.escape(RUNTIME_END_MARKER)
    + r"\s*</script>\s*",
    re.DOTALL | re.IGNORECASE,
)

_TOUCH_STYLE_RE = re.compile(
    r"<style\b[^>]*>\s*"
    + re.escape(_TOUCH_CSS_START)
    + r".*?"
    + re.escape(_TOUCH_CSS_END)
    + r"\s*</style>\s*",
    re.DOTALL | re.IGNORECASE,
)

_EG_USAGE_RE = re.compile(r"\bEG\s*(?:\.|\[)|window\.EG\b")
_COMPAT_USAGE_RE = re.compile(
    r"\b(?:Sound\.(?:laser|fire|explosion|hit|hurt|pickup|coin|jump|dash|bounce|powerup|combo|win|gameover|click|init|playTone)|new\s+ParticleSystem\s*\(|Input\.(?:bindCanvas|isLeft|isRight|isUp|isDownDir|isAction|pointer))\b"
)


class EngineCompiler:
    """Bundles EightGenRuntime and shell styles idempotently into HTML5 games."""

    @staticmethod
    def has_compiled_runtime(html_code: str) -> bool:
        """Return True when the EightGenRuntime block is already embedded."""
        return RUNTIME_START_MARKER in html_code or "__EG_RUNTIME__" in html_code

    @staticmethod
    def needs_runtime(html_code: str) -> bool:
        """Return True when the document expects the EightGenRuntime (EG) API."""
        if not html_code or EngineCompiler.has_compiled_runtime(html_code):
            return False
        if RUNTIME_PLACEHOLDER in html_code:
            return True
        if _EG_USAGE_RE.search(html_code):
            return True
        if _COMPAT_USAGE_RE.search(html_code):
            # Only inject if the HTML does not already define those globals itself.
            defines_sound = re.search(r"\b(?:const|let|var|function)\s+Sound\b", html_code)
            defines_input = re.search(r"\b(?:const|let|var|function)\s+Input\b", html_code)
            defines_ps = re.search(r"\bclass\s+ParticleSystem\b", html_code)
            if not (defines_sound or defines_input or defines_ps):
                return True
        return False

    @staticmethod
    def runtime_script_tag() -> str:
        """Return the executable <script> tag containing EightGenRuntime."""
        return f"<script>\n{EIGHTGEN_RUNTIME_JS}\n</script>"

    @staticmethod
    def strip_runtime(html_code: str) -> str:
        """Strip bundled EightGenRuntime and shell CSS into a compact placeholder.

        Used by GameRefiner so LLM edits focus exclusively on game logic
        without wasting context tokens or risking engine corruption.
        """
        if not html_code:
            return html_code
        had_runtime = EngineCompiler.has_compiled_runtime(html_code)
        stripped = _RUNTIME_SCRIPT_RE.sub(
            f"{RUNTIME_PLACEHOLDER}\n" if had_runtime else "",
            html_code,
            count=1,
        )
        stripped = _RUNTIME_SCRIPT_RE.sub("", stripped)
        stripped = _TOUCH_STYLE_RE.sub("", stripped)
        return stripped

    @staticmethod
    def extract_user_scripts(scripts: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Filter or strip the bundled runtime block out of parsed script bodies."""
        user_scripts: list[tuple[str, str]] = []
        for script_type, code in scripts:
            if RUNTIME_START_MARKER in code and RUNTIME_END_MARKER in code:
                cleaned = re.sub(
                    re.escape(RUNTIME_START_MARKER) + r".*?" + re.escape(RUNTIME_END_MARKER),
                    "",
                    code,
                    flags=re.DOTALL,
                ).strip()
                if cleaned:
                    user_scripts.append((script_type, cleaned))
            else:
                user_scripts.append((script_type, code))
        return user_scripts

    @staticmethod
    def compile(html_code: str, blueprint: Optional[GameBlueprint] = None) -> str:
        """Compile raw HTML (or EG-targeted HTML) into a standalone playable file."""
        if not html_code or not html_code.strip():
            return html_code

        code = html_code
        needs_rt = EngineCompiler.needs_runtime(code)

        if not needs_rt:
            # Remove stale placeholder if runtime is already present.
            if RUNTIME_PLACEHOLDER in code and EngineCompiler.has_compiled_runtime(code):
                code = code.replace(RUNTIME_PLACEHOLDER, "")
            return code

        # Ensure touch overlay CSS exists; only add full shell CSS if the document
        # has no custom <style> block so bespoke game UIs are never overridden.
        if "#eg-touch-layer" not in code and _TOUCH_CSS_START not in code:
            has_custom_style = bool(re.search(r"<style\b", code, re.IGNORECASE))
            bg = blueprint.theme.bg if blueprint else "#070b14"
            text = blueprint.theme.text if blueprint else "#f8fafc"
            if has_custom_style:
                css_body = EIGHTGEN_TOUCH_CSS
            else:
                css_body = f":root {{ --eg-bg: {bg}; --eg-text: {text}; }}\n{EIGHTGEN_SHELL_CSS}"
            css_block = (
                f"<style>\n{_TOUCH_CSS_START}\n"
                f"{css_body}\n"
                f"{_TOUCH_CSS_END}\n</style>"
            )
            head_close = re.search(r"</head>", code, re.IGNORECASE)
            if head_close:
                code = code[:head_close.start()] + css_block + "\n" + code[head_close.start():]
            else:
                body_open = re.search(r"<body\b[^>]*>", code, re.IGNORECASE)
                if body_open:
                    code = code[:body_open.start()] + f"<head>{css_block}</head>\n" + code[body_open.start():]

        runtime_tag = EngineCompiler.runtime_script_tag()

        # Check placeholder position relative to first <script> so EG always loads first.
        placeholder_idx = code.find(RUNTIME_PLACEHOLDER)
        first_script = re.search(r"<script\b", code, re.IGNORECASE)

        if placeholder_idx != -1 and (not first_script or placeholder_idx < first_script.start()):
            code = code.replace(RUNTIME_PLACEHOLDER, runtime_tag, 1)
            code = code.replace(RUNTIME_PLACEHOLDER, "")
            return code

        code = code.replace(RUNTIME_PLACEHOLDER, "")
        if first_script:
            idx = first_script.start()
            return code[:idx] + runtime_tag + "\n" + code[idx:]

        body_close = re.search(r"</body>", code, re.IGNORECASE)
        if body_close:
            idx = body_close.start()
            return code[:idx] + runtime_tag + "\n" + code[idx:]
        return code + "\n" + runtime_tag
