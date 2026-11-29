"""Games REST API routes."""

import re
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, Response, Request
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel

from eightgen.config.loader import get_settings
from eightgen.core.agent import Agent
from eightgen.core.engine.archetypes import (
    build_space_shooter_game,
    build_brick_breaker_game,
    build_cyber_snake_game,
    build_flappy_drone_game,
    build_platformer_game,
    build_smart_archetype,
)
from eightgen.server.security import GAME_SANDBOX_CSP
from eightgen.utils.logger import get_logger

logger = get_logger("eightgen.server.games")

router = APIRouter(prefix="/api/games", tags=["games"])

_EMBED_CONTROL_SCRIPT = """<script>
(function () {
  // --- Opaque-origin storage shim ---------------------------------------
  // Games served into sandboxed frames run in an opaque origin where touching
  // localStorage/sessionStorage throws a SecurityError. Mirror both with an
  // in-memory store so high-score persistence keeps working.
  function makeStorage() {
    var data = Object.create(null);
    return {
      getItem: function (k) { k = String(k); return k in data ? data[k] : null; },
      setItem: function (k, v) { data[String(k)] = String(v); },
      removeItem: function (k) { delete data[String(k)]; },
      clear: function () { data = Object.create(null); },
      key: function (i) {
        var keys = Object.keys(data);
        return i >= 0 && i < keys.length ? keys[i] : null;
      },
      get length() { return Object.keys(data).length; }
    };
  }
  function ensureStorage(name) {
    try {
      var existing = window[name];
      if (existing && typeof existing.getItem === "function") {
        existing.getItem("__eg_probe");
        return;
      }
    } catch (e) {}
    try {
      Object.defineProperty(window, name, { configurable: true, value: makeStorage() });
    } catch (e) {}
  }
  ensureStorage("localStorage");
  ensureStorage("sessionStorage");
  try {
    var cookieValue = "";
    Object.defineProperty(document, "cookie", {
      configurable: true,
      get: function () { return cookieValue; },
      set: function (value) {
        var pair = String(value).split(";")[0];
        cookieValue = cookieValue ? cookieValue + "; " + pair : pair;
      }
    });
  } catch (e) {}

  if (window.__egCtrl) return;
  var paused = false, offset = 0, pAt = null;
  var oRaf = window.requestAnimationFrame.bind(window);
  var oCRaf = window.cancelAnimationFrame.bind(window);
  var oSI = window.setInterval.bind(window);
  var oCI = window.clearInterval.bind(window);
  var oPNow = (window.performance && window.performance.now)
    ? window.performance.now.bind(window.performance)
    : function () { return Date.now(); };
  var vid = 1, rafState = new Map(), queuedIds = [], intervals = new Map(), iid = 900000, audioCtxs = [];
  if (window.performance) {
    try {
      Object.defineProperty(window.performance, "now", {
        configurable: true,
        value: function () { return (pAt !== null ? pAt : oPNow()) - offset; }
      });
    } catch (e) {}
  }
  var AC = window.AudioContext || window.webkitAudioContext;
  if (AC) {
    var WAC = function () { var c = new AC(); audioCtxs.push(c); return c; };
    WAC.prototype = AC.prototype;
    try {
      if (window.AudioContext) window.AudioContext = WAC;
      if (window.webkitAudioContext) window.webkitAudioContext = WAC;
    } catch (e) {}
  }
  function scheduleVirtualRaf(id, cb) {
    if (paused) {
      queuedIds.push(id);
      return;
    }
    var realId = oRaf(function (ts) {
      var entry = rafState.get(id);
      if (!entry || entry.cancelled) { rafState.delete(id); return; }
      if (paused) {
        entry.realId = null;
        queuedIds.push(id);
        return;
      }
      rafState.delete(id);
      cb(ts - offset);
    });
    var entry = rafState.get(id);
    if (entry) entry.realId = realId;
  }
  window.requestAnimationFrame = function (cb) {
    var id = vid++;
    rafState.set(id, { cb: cb, realId: null, cancelled: false });
    scheduleVirtualRaf(id, cb);
    return id;
  };
  window.cancelAnimationFrame = function (id) {
    var entry = rafState.get(id);
    if (entry) {
      entry.cancelled = true;
      if (entry.realId !== null) oCRaf(entry.realId);
      rafState.delete(id);
    } else {
      oCRaf(id);
    }
  };
  window.setInterval = function (fn, ms) {
    var args = Array.prototype.slice.call(arguments, 2);
    var id = iid++;
    var realId = oSI(function () { if (!paused && typeof fn === "function") fn.apply(window, args); }, ms);
    intervals.set(id, realId);
    return id;
  };
  window.clearInterval = function (id) {
    if (intervals.has(id)) { oCI(intervals.get(id)); intervals.delete(id); } else { oCI(id); }
  };
  window.__egCtrl = {
    pause: function () {
      if (paused) return;
      paused = true; pAt = oPNow();
      audioCtxs.forEach(function (c) { try { if (c.state === "running") c.suspend(); } catch (e) {} });
    },
    resume: function () {
      if (!paused) return;
      paused = false;
      if (pAt !== null) { offset += oPNow() - pAt; pAt = null; }
      audioCtxs.forEach(function (c) { try { if (c.state === "suspended") c.resume(); } catch (e) {} });
      var ids = queuedIds.slice(); queuedIds = [];
      ids.forEach(function (id) {
        var entry = rafState.get(id);
        if (entry && !entry.cancelled) scheduleVirtualRaf(id, entry.cb);
      });
    },
    isPaused: function () { return paused; }
  };

  // --- postMessage bridge -------------------------------------------------
  // The embedding page is cross-origin inside a sandboxed frame, so pause,
  // resume, and keyboard forwarding travel via postMessage instead of direct
  // contentWindow access.
  function _replyState() {
    try {
      window.parent.postMessage(
        { __eg: 1, type: "state", paused: window.__egCtrl.isPaused() },
        "*"
      );
    } catch (e) {}
  }
  function _forwardKey(data) {
    if (!data || typeof data.keyEvent !== "string") return;
    var init = {
      key: data.key || "",
      code: data.code || "",
      bubbles: true,
      cancelable: true,
      repeat: !!data.repeat,
    };
    if (typeof data.keyCode === "number") {
      init.keyCode = data.keyCode;
      init.charCode = data.keyCode;
    }
    var event;
    try {
      event = new KeyboardEvent(
        data.keyEvent === "keyup" ? "keyup" : "keydown",
        init
      );
    } catch (e) {
      event = document.createEvent("Event");
      event.initEvent(init.key, true, true);
    }
    var keyTarget = (document.activeElement && document.activeElement !== document.body)
      ? document.activeElement
      : (document.body || document);
    keyTarget.dispatchEvent(event);
  }
  window.addEventListener("message", function (e) {
    if (e.source !== window.parent) return;
    var d = e.data;
    if (!d || typeof d !== "object" || d.__eg !== 1) return;
    if (d.action === "pause") { window.__egCtrl.pause(); _replyState(); }
    else if (d.action === "resume") { window.__egCtrl.resume(); _replyState(); }
    else if (d.action === "state") { _replyState(); }
    else if (d.action === "key") { _forwardKey(d); }
  });
})();
</script>"""


def _with_embed_controls(html: str, ctrl: bool = True) -> str:
    """Inject the storage shim, pause controls, and postMessage bridge.

    Injection is always applied: sandboxed frames need the storage shim, and
    the bridge stays inert unless the embedding page posts messages. ``ctrl``
    is kept only so existing URLs (``?ctrl=1``) remain valid.
    """
    head_match = re.search(r"<head\b[^>]*>", html, re.IGNORECASE)
    if head_match:
        idx = head_match.end()
        return html[:idx] + "\n" + _EMBED_CONTROL_SCRIPT + html[idx:]
    html_match = re.search(r"<html\b[^>]*>", html, re.IGNORECASE)
    if html_match:
        idx = html_match.end()
        return html[:idx] + "\n<head>" + _EMBED_CONTROL_SCRIPT + "</head>\n" + html[idx:]
    return _EMBED_CONTROL_SCRIPT + "\n" + html


def get_agent(request: Request) -> Agent:
    try:
        settings = getattr(request.app.state, "settings", None) or get_settings()
        return Agent(settings)
    except ValueError as exc:
        # Misconfigured provider selection (e.g. gemini without an API key)
        # should surface as an actionable API error, not a bare 500.
        logger.exception("Could not initialize the game agent")
        raise HTTPException(
            status_code=500,
            detail="The game engine is not configured correctly. Check the server logs.",
        ) from exc


def _game_response(html: str) -> HTMLResponse:
    """Serve game HTML with a sandbox CSP so it runs in an opaque origin."""
    return HTMLResponse(
        content=_with_embed_controls(html),
        headers={"Content-Security-Policy": GAME_SANDBOX_CSP},
    )


@router.get("/archetype/{name}", response_class=HTMLResponse)
def get_archetype_html(name: str, ctrl: bool = False):
    """Serve a guaranteed playable arcade archetype instantly."""
    n = name.lower()
    if "shooter" in n or "space" in n:
        html = build_space_shooter_game("Neon Space Defender")
    elif "snake" in n:
        html = build_cyber_snake_game("Cyber Snake 2099")
    elif "brick" in n or "breaker" in n:
        html = build_brick_breaker_game("Quantum Breakout")
    elif "platform" in n or "jump" in n:
        html = build_platformer_game("Neon Leap")
    elif "drone" in n or "flappy" in n:
        html = build_flappy_drone_game("Aero Drone Odyssey")
    else:
        html = build_smart_archetype(n.replace("-", " "))
    return _game_response(html)


class RefineRequest(BaseModel):
    instruction: str


@router.get("", response_model=List[dict])
def list_games(
    request: Request,
    tag: Optional[str] = None,
    limit: int = 50,
    agent: Agent = Depends(get_agent),
):
    """List game summaries (metadata only; no version HTML)."""
    return agent.list_game_summaries(limit=limit, tag=tag)


@router.get("/{game_id}")
def get_game(game_id: str, agent: Agent = Depends(get_agent)):
    """Get single game metadata."""
    game = agent.get_game(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    return game.model_dump(mode="json")


@router.get("/{game_id}/play", response_class=HTMLResponse)
def play_game(
    game_id: str,
    version: Optional[int] = None,
    ctrl: bool = False,
    agent: Agent = Depends(get_agent),
):
    """Serve the raw game HTML for in-browser or iframe playing."""
    game = agent.get_game(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")

    if version is not None:
        for v in game.versions:
            if v.version == version:
                return _game_response(v.html_content)

    return _game_response(game.latest_html)


@router.get("/{game_id}/download")
def download_game(game_id: str, agent: Agent = Depends(get_agent)):
    """Download game as HTML file."""
    game = agent.get_game(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    if game.file_path.is_file():
        return FileResponse(
            path=game.file_path,
            filename=game.file_path.name,
            media_type="text/html",
        )
    return Response(
        content=game.latest_html,
        media_type="text/html",
        headers={"Content-Disposition": f'attachment; filename="{game.file_path.name}"'},
    )


@router.post("/{game_id}/refine")
async def refine_game(game_id: str, payload: RefineRequest, agent: Agent = Depends(get_agent)):
    """Refine an existing game."""
    try:
        updated = await agent.refine_game(
            game_id=game_id,
            instruction=payload.instruction,
            auto_open=False,
        )
        return updated.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Refinement failed for game %s", game_id)
        raise HTTPException(
            status_code=500,
            detail="Refinement failed. Check the server logs for details.",
        ) from exc


@router.delete("/{game_id}")
def delete_game(game_id: str, agent: Agent = Depends(get_agent)):
    """Delete a game."""
    success = agent.delete_game(game_id)
    if not success:
        raise HTTPException(status_code=404, detail="Game not found or could not be deleted")
    return {"status": "deleted", "id": game_id}
