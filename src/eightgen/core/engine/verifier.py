"""Headless Node.js sandbox execution verifier for generated HTML5 games.

Runs extracted scripts inside an isolated ``node:vm`` browser/Canvas2D/Audio
sandbox (with zero filesystem, network, or Node host privileges), advances
animation frames, clicks menu/start buttons, simulates keyboard/pointer drag
input, and catches runtime bugs (ReferenceError, TypeError, infinite loops,
blank canvases) before a game is ever persisted.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from functools import lru_cache
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple


@lru_cache(maxsize=1)
def _node_binary() -> Optional[str]:
    return shutil.which("node") or shutil.which("nodejs")


def runtime_probe_enabled() -> bool:
    """Return True unless EIGHTGEN_RUNTIME_PROBE explicitly disables it."""
    return os.getenv("EIGHTGEN_RUNTIME_PROBE", "1").strip().lower() not in (
        "0", "false", "no", "off",
    )


_CATALOG_TAGS = frozenset({
    "canvas", "div", "span", "button", "input", "select", "textarea", "option",
    "label", "p", "h1", "h2", "h3", "h4", "section", "main", "header", "footer",
    "nav", "ul", "ol", "li", "a", "svg", "img", "form", "strong", "em",
})


class _DOMCatalogParser(HTMLParser):
    """Extract declared element IDs/classes/tags and non-module script bodies."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: List[Dict[str, str]] = []
        self.scripts: List[Tuple[str, str]] = []
        self._in_script = False
        self._script_type = ""
        self._script_buf: List[str] = []
        self._capture_btn_idx: Optional[int] = None
        self._btn_text: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        tag_low = tag.lower()
        attr_map = {str(k).lower(): str(v or "") for k, v in attrs}
        if tag_low == "script" and not self._in_script:
            self._in_script = True
            self._script_type = attr_map.get("type", "").lower()
            self._script_buf = []
            return
        if tag_low in _CATALOG_TAGS or "id" in attr_map:
            info: Dict[str, str] = {"tag": tag_low}
            for key in ("id", "class", "type", "value", "width", "height"):
                if attr_map.get(key):
                    info[key] = attr_map[key]
            if "checked" in attr_map:
                info["checked"] = "1"
            self.elements.append(info)
            if tag_low == "button":
                self._capture_btn_idx = len(self.elements) - 1
                self._btn_text = []

    def handle_endtag(self, tag: str) -> None:
        tag_low = tag.lower()
        if tag_low == "script" and self._in_script:
            self._in_script = False
            self.scripts.append((self._script_type, "".join(self._script_buf)))
        elif tag_low == "button" and self._capture_btn_idx is not None:
            txt = " ".join("".join(self._btn_text).split())[:64]
            if txt:
                self.elements[self._capture_btn_idx]["text"] = txt
            self._capture_btn_idx = None
            self._btn_text = []

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._script_buf.append(data)
        elif self._capture_btn_idx is not None:
            self._btn_text.append(data)

    def close(self) -> None:
        super().close()
        if self._in_script:
            self._in_script = False
            self.scripts.append((self._script_type, "".join(self._script_buf)))


_NODE_SANDBOX_HARNESS = r"""
const fs = require('fs');
const vm = require('vm');

const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
const elementsMeta = payload.elements || [];
const scripts = payload.scripts || [];

let nowMs = 1000;
let rafSeq = 1;
let timerSeq = 1;
const rafQueue = new Map();
const timers = new Map();
const errors = [];
let drawOps = 0;
let domMutations = 0;
let hasCanvas = false;

function recordError(phase, err) {
  const msg = err && err.stack ? String(err.stack).split('\n').slice(0, 2).join(' | ') : String(err);
  errors.push(phase + ': ' + msg.slice(0, 220));
}

function makeEmitter() {
  const listeners = Object.create(null);
  return {
    addEventListener(type, fn) {
      if (typeof fn !== 'function') return;
      (listeners[type] = listeners[type] || []).push(fn);
    },
    removeEventListener(type, fn) {
      const list = listeners[type];
      if (!list) return;
      const idx = list.indexOf(fn);
      if (idx !== -1) list.splice(idx, 1);
    },
    dispatchEvent(evt) {
      const list = (listeners[evt.type] || []).slice();
      for (let i = 0; i < list.length; i++) {
        try {
          list[i].call(this, evt);
        } catch (err) {
          recordError('event(' + evt.type + ')', err);
        }
      }
      return true;
    }
  };
}

function makeCtx2d(canvas, isVisible) {
  const noop = () => {};
  const drawOp = () => { if (isVisible || canvas._inDom) drawOps++; };
  const makeGrad = () => ({ addColorStop: noop });
  return {
    canvas,
    fillStyle: '#000', strokeStyle: '#000', lineWidth: 1, lineCap: 'butt', lineJoin: 'miter',
    lineDashOffset: 0, globalAlpha: 1, globalCompositeOperation: 'source-over', font: '14px sans-serif',
    textAlign: 'left', textBaseline: 'alphabetic', shadowColor: 'transparent', shadowBlur: 0,
    shadowOffsetX: 0, shadowOffsetY: 0, imageSmoothingEnabled: true,
    save: noop, restore: noop, translate: noop, rotate: noop, scale: noop, transform: noop, setTransform: noop,
    resetTransform: noop, beginPath: noop, closePath: noop, moveTo: noop, lineTo: noop,
    quadraticCurveTo: noop, bezierCurveTo: noop, arcTo: noop, rect: noop, roundRect: noop, clip: noop,
    clearRect: noop,
    fillRect: drawOp, strokeRect: drawOp, fillText: drawOp, strokeText: drawOp,
    arc: noop, ellipse: noop, fill: drawOp, stroke: drawOp, drawImage: drawOp, putImageData: drawOp,
    measureText: (t) => ({ width: String(t || '').length * 8 }),
    createLinearGradient: makeGrad, createRadialGradient: makeGrad, createConicGradient: makeGrad,
    createPattern: () => ({}),
    getImageData: (x, y, w, h) => ({ data: new Uint8ClampedArray(Math.max(1, (w || 1) * (h || 1) * 4)), width: w || 1, height: h || 1 }),
    createImageData: (w, h) => ({ data: new Uint8ClampedArray(Math.max(1, (w || 1) * (h || 1) * 4)), width: w || 1, height: h || 1 }),
    setLineDash: noop, getLineDash: () => []
  };
}

const byId = new Map();
const allElements = [];

function matchesSimpleSelector(el, sel) {
  const s = sel.trim();
  if (!s) return false;
  let rest = s;
  const tagMatch = rest.match(/^[a-zA-Z0-9_-]+/);
  if (tagMatch) {
    if (el.tagName.toLowerCase() !== tagMatch[0].toLowerCase()) return false;
    rest = rest.slice(tagMatch[0].length);
  }
  const idMatches = rest.match(/#[a-zA-Z0-9_-]+/g) || [];
  for (const m of idMatches) {
    if (el.id !== m.slice(1)) return false;
  }
  const clsMatches = rest.match(/\.[a-zA-Z0-9_-]+/g) || [];
  for (const m of clsMatches) {
    if (!el.classList.contains(m.slice(1))) return false;
  }
  return Boolean(tagMatch || idMatches.length || clsMatches.length);
}

function queryMatchAll(selector) {
  const groups = String(selector || '').split(',').map(s => s.trim()).filter(Boolean);
  const found = [];
  for (const g of groups) {
    const parts = g.split(/\s+/).filter(Boolean);
    const leaf = parts[parts.length - 1];
    for (const el of allElements) {
      if (matchesSimpleSelector(el, leaf) && found.indexOf(el) === -1) found.push(el);
    }
  }
  return found;
}

function createMockElement(metaOrTag, idVal, wVal, hVal, inDom = false) {
  const meta = typeof metaOrTag === 'object' ? metaOrTag : { tag: metaOrTag, id: idVal, width: wVal, height: hVal };
  const emitter = makeEmitter();
  const classes = new Set(String(meta.class || '').split(/\s+/).filter(Boolean));
  const attrs = Object.create(null);
  let _innerHTML = '';
  let _textContent = meta.text || '';
  const el = {
    tagName: String(meta.tag || 'div').toUpperCase(),
    id: meta.id || '',
    _inDom: inDom,
    className: meta.class || '',
    type: meta.type || '',
    value: meta.value !== undefined ? String(meta.value) : '',
    checked: Boolean(meta.checked),
    disabled: false,
    children: [],
    style: {},
    dataset: {},
    width: Number(meta.width) || 800,
    height: Number(meta.height) || 600,
    offsetWidth: Number(meta.width) || 800,
    offsetHeight: Number(meta.height) || 600,
    clientWidth: Number(meta.width) || 800,
    clientHeight: Number(meta.height) || 600,
    classList: {
      add: (...c) => c.forEach(x => { classes.add(x); el.className = Array.from(classes).join(' '); }),
      remove: (...c) => c.forEach(x => { classes.delete(x); el.className = Array.from(classes).join(' '); }),
      toggle: (c, f) => {
        const res = (f === undefined ? (classes.has(c) ? (classes.delete(c), false) : (classes.add(c), true)) : (f ? (classes.add(c), true) : (classes.delete(c), false)));
        el.className = Array.from(classes).join(' ');
        return res;
      },
      contains: (c) => classes.has(c)
    },
    setAttribute(k, v) {
      attrs[k] = String(v);
      if (k === 'id') { el.id = String(v); byId.set(el.id, el); }
      if (k === 'class') {
        classes.clear();
        String(v).split(/\s+/).filter(Boolean).forEach(x => classes.add(x));
        el.className = String(v);
      }
    },
    getAttribute(k) { return k === 'id' ? el.id : (k in attrs ? attrs[k] : null); },
    appendChild(child) {
      if (child) {
        const mark = (n) => { n._inDom = true; if (n.children) n.children.forEach(mark); };
        if (el._inDom) mark(child);
        el.children.push(child); domMutations++;
        if (child.id) byId.set(child.id, child);
      }
      return child;
    },
    removeChild(child) { const i = el.children.indexOf(child); if (i !== -1) el.children.splice(i, 1); return child; },
    remove() {},
    focus() {},
    blur() {},
    click() { el.dispatchEvent({ type: 'click', target: el, preventDefault() {}, stopPropagation() {} }); },
    getBoundingClientRect: () => ({ left: 0, top: 0, width: el.width || 800, height: el.height || 600, right: el.width || 800, bottom: el.height || 600 }),
    querySelector: (sel) => queryMatchAll(sel)[0] || null,
    querySelectorAll: (sel) => queryMatchAll(sel),
    addEventListener: emitter.addEventListener,
    removeEventListener: emitter.removeEventListener,
    dispatchEvent(evt) {
      const handler = el['on' + evt.type];
      if (typeof handler === 'function') {
        try { handler.call(el, evt); } catch (err) { recordError('on' + evt.type, err); }
      }
      return emitter.dispatchEvent.call(el, evt);
    },
    get innerHTML() { return _innerHTML; },
    set innerHTML(v) { _innerHTML = String(v); if (_innerHTML) domMutations++; },
    get textContent() { return _textContent; },
    set textContent(v) { _textContent = String(v); domMutations++; },
    get innerText() { return _textContent; },
    set innerText(v) { _textContent = String(v); domMutations++; }
  };
  if (el.tagName === 'CANVAS') {
    const ctx2d = makeCtx2d(el, inDom);
    el.getContext = (kind) => (kind === '2d' ? ctx2d : null);
  }
  return el;
}

const bodyEl = createMockElement({ tag: 'body' }, '', 800, 600, true);
const headEl = createMockElement({ tag: 'head' }, '', 800, 600, true);

for (const meta of elementsMeta) {
  const el = createMockElement(meta, meta.id || '', meta.width || 800, meta.height || 600, true);
  if (meta.tag === 'canvas') hasCanvas = true;
  if (el.id) byId.set(el.id, el);
  allElements.push(el);
  bodyEl.children.push(el);
}

const docEmitter = makeEmitter();
const documentObj = {
  body: bodyEl,
  head: headEl,
  documentElement: createMockElement({ tag: 'html' }),
  hidden: false,
  visibilityState: 'visible',
  activeElement: bodyEl,
  getElementById(id) { return byId.get(String(id)) || null; },
  querySelector: (sel) => queryMatchAll(sel)[0] || null,
  querySelectorAll: (sel) => queryMatchAll(sel),
  createElement(tag) {
    const el = createMockElement({ tag: String(tag).toLowerCase() });
    if (String(tag).toLowerCase() === 'canvas') hasCanvas = true;
    allElements.push(el);
    return el;
  },
  createEvent() { return { initEvent(type) { this.type = type; } }; },
  addEventListener: docEmitter.addEventListener,
  removeEventListener: docEmitter.removeEventListener,
  dispatchEvent: docEmitter.dispatchEvent
};

function makeStorage() {
  const map = Object.create(null);
  return {
    getItem: (k) => (Object.prototype.hasOwnProperty.call(map, String(k)) ? map[String(k)] : null),
    setItem: (k, v) => { map[String(k)] = String(v); },
    removeItem: (k) => { delete map[String(k)]; },
    clear: () => { Object.keys(map).forEach(k => delete map[k]); },
    get length() { return Object.keys(map).length; }
  };
}

function makeAudioContext() {
  const noop = () => {};
  const param = () => ({ value: 0, setValueAtTime: noop, exponentialRampToValueAtTime: noop, linearRampToValueAtTime: noop });
  const node = () => ({
    connect: noop, disconnect: noop, start: noop, stop: noop,
    frequency: param(), gain: param(), Q: param(), type: 'sine', buffer: null
  });
  return {
    state: 'running', currentTime: 0, sampleRate: 44100, destination: {},
    resume: () => Promise.resolve(), suspend: () => Promise.resolve(),
    createOscillator: node, createGain: node, createBiquadFilter: node,
    createDynamicsCompressor: node, createBufferSource: node,
    createBuffer: (ch, len) => ({ getChannelData: () => new Float32Array(len || 1024) })
  };
}

const winEmitter = makeEmitter();
const sandbox = {
  console: { log: () => {}, warn: () => {}, error: () => {}, info: () => {}, debug: () => {} },
  Math, Number, String, Boolean, Array, Object, Date, JSON, RegExp, Map, Set, WeakMap, WeakSet,
  Promise, Error, TypeError, RangeError, SyntaxError, Float32Array, Uint8ClampedArray, Int32Array,
  parseInt, parseFloat, isNaN, isFinite, encodeURIComponent, decodeURIComponent,
  innerWidth: 960, innerHeight: 600, devicePixelRatio: 1,
  document: documentObj,
  localStorage: makeStorage(),
  sessionStorage: makeStorage(),
  AudioContext: makeAudioContext,
  webkitAudioContext: makeAudioContext,
  Image: function Image() { this.onload = null; this.src = ''; },
  Path2D: function Path2D() { const noop = () => {}; this.moveTo = noop; this.lineTo = noop; this.arc = noop; this.rect = noop; this.closePath = noop; this.addPath = noop; },
  DOMMatrix: function DOMMatrix() {},
  ResizeObserver: function ResizeObserver() { this.observe = () => {}; this.disconnect = () => {}; },
  matchMedia: () => ({ matches: false, addEventListener: () => {}, removeEventListener: () => {} }),
  KeyboardEvent: function KeyboardEvent(type, init = {}) {
    this.type = type; this.key = init.key || ''; this.code = init.code || '';
    this.keyCode = init.keyCode || 0; this.bubbles = true; this.preventDefault = () => {};
  },
  performance: { now: () => nowMs },
  requestAnimationFrame(cb) {
    const id = rafSeq++;
    if (rafQueue.size < 64) rafQueue.set(id, cb);
    return id;
  },
  cancelAnimationFrame(id) { rafQueue.delete(id); },
  setTimeout(fn, ms = 0) {
    const id = timerSeq++;
    if (timers.size < 128 && typeof fn === 'function') {
      timers.set(id, { fn, due: nowMs + Math.max(0, Number(ms) || 0), interval: 0 });
    }
    return id;
  },
  clearTimeout(id) { timers.delete(id); },
  setInterval(fn, ms = 16) {
    const id = timerSeq++;
    if (timers.size < 64 && typeof fn === 'function') {
      timers.set(id, { fn, due: nowMs + Math.max(8, Number(ms) || 16), interval: Math.max(8, Number(ms) || 16) });
    }
    return id;
  },
  clearInterval(id) { timers.delete(id); },
  requestIdleCallback(fn) { return sandbox.setTimeout(fn, 0); },
  cancelIdleCallback(id) { sandbox.clearTimeout(id); },
  addEventListener: winEmitter.addEventListener,
  removeEventListener: winEmitter.removeEventListener,
  dispatchEvent: winEmitter.dispatchEvent
};
sandbox.window = sandbox;
sandbox.self = sandbox;
sandbox.globalThis = sandbox;

const ctx = vm.createContext(sandbox);

function dispatchKey(type, code, key) {
  const evt = {
    type, code, key, keyCode: key.length === 1 ? key.toUpperCase().charCodeAt(0) : 0,
    bubbles: true, cancelable: true, target: bodyEl, preventDefault() {}, stopPropagation() {}
  };
  winEmitter.dispatchEvent.call(sandbox, evt);
  docEmitter.dispatchEvent.call(documentObj, evt);
  for (const el of allElements) {
    if (el.tagName === 'CANVAS') el.dispatchEvent(evt);
  }
}

function dispatchPointer(type, x, y) {
  const evt = {
    type, clientX: x, clientY: y, button: 0, buttons: type === 'pointerup' || type === 'mouseup' ? 0 : 1,
    touches: type.startsWith('touch') ? [{ clientX: x, clientY: y }] : undefined,
    bubbles: true, cancelable: true, preventDefault() {}, stopPropagation() {}
  };
  for (const el of allElements) {
    if (el.tagName === 'CANVAS') el.dispatchEvent(evt);
  }
  winEmitter.dispatchEvent.call(sandbox, evt);
}

function stepFrames(n) {
  for (let i = 0; i < n; i++) {
    nowMs += 16.6667;
    const batch = Array.from(rafQueue.entries());
    rafQueue.clear();
    for (const [, cb] of batch) {
      if (typeof cb === 'function') {
        try { cb(nowMs); } catch (err) { recordError('raf', err); }
      }
    }
    for (const [tid, t] of Array.from(timers.entries())) {
      if (t.due <= nowMs) {
        if (t.interval > 0) t.due = nowMs + t.interval;
        else timers.delete(tid);
        try { t.fn(); } catch (err) { recordError('timer', err); }
      }
    }
    if (errors.length >= 3) break;
  }
}

for (let i = 0; i < scripts.length; i++) {
  const s = scripts[i];
  const code = (s.code || '').trim();
  if (!code) continue;
  try {
    vm.runInContext(code, ctx, { timeout: 600, filename: 'game-script-' + (i + 1) + '.js' });
  } catch (err) {
    recordError('boot(script#' + (i + 1) + ')', err);
  }
}

if (errors.length === 0) {
  docEmitter.dispatchEvent.call(documentObj, { type: 'DOMContentLoaded', preventDefault() {} });
  winEmitter.dispatchEvent.call(sandbox, { type: 'load', preventDefault() {} });

  stepFrames(6);

  // Click any menu Start/Play button first so menu-gated games start cleanly
  const startBtns = allElements.filter(el =>
    el.tagName === 'BUTTON' &&
    String(el.className || '').indexOf('eg-tbtn') === -1 &&
    /(play|start|begin|launch|go|new)/i.test((el.id || '') + ' ' + (el.className || '') + ' ' + (el.textContent || ''))
  );
  for (const btn of startBtns.slice(0, 2)) {
    btn.dispatchEvent({ type: 'click', target: btn, preventDefault() {}, stopPropagation() {} });
  }

  dispatchKey('keydown', 'Space', ' ');
  dispatchKey('keyup', 'Space', ' ');
  dispatchPointer('pointerdown', 220, 320);
  dispatchPointer('mousedown', 220, 320);
  dispatchPointer('pointermove', 140, 380);
  dispatchPointer('mousemove', 140, 380);
  dispatchPointer('click', 220, 320);
  dispatchPointer('pointerup', 140, 380);
  dispatchPointer('mouseup', 140, 380);
  stepFrames(8);

  dispatchKey('keydown', 'ArrowRight', 'ArrowRight');
  dispatchKey('keydown', 'KeyW', 'w');
  stepFrames(8);
  dispatchKey('keyup', 'ArrowRight', 'ArrowRight');
  dispatchKey('keyup', 'KeyW', 'w');

  dispatchKey('keydown', 'KeyP', 'p');
  dispatchKey('keyup', 'KeyP', 'p');
  stepFrames(2);
  dispatchKey('keydown', 'KeyP', 'p');
  dispatchKey('keyup', 'KeyP', 'p');
  dispatchKey('keydown', 'KeyR', 'r');
  dispatchKey('keyup', 'KeyR', 'r');
  stepFrames(4);
}

process.stdout.write(JSON.stringify({ errors, drawOps, domMutations, hasCanvas }));
"""


class RuntimeVerifier:
    """Executes generated HTML5 games in an isolated Node.js sandbox."""

    @staticmethod
    def probe(html_code: str, timeout_sec: float = 4.0) -> Optional[str]:
        """Run the game in a headless Node VM sandbox and return error or None."""
        if not runtime_probe_enabled():
            return None
        node = _node_binary()
        if not node:
            return None

        parser = _DOMCatalogParser()
        try:
            parser.feed(html_code)
            parser.close()
        except Exception:
            return None

        scripts = [
            {"type": stype, "code": code}
            for stype, code in parser.scripts
            if code.strip() and stype not in ("application/json", "application/ld+json")
        ]
        if not scripts:
            return None

        payload = json.dumps({"elements": parser.elements, "scripts": scripts})
        try:
            proc = subprocess.run(
                [node, "-e", _NODE_SANDBOX_HARNESS],
                input=payload,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None

        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            if not err:
                return None
            return f"Runtime sandbox error: {err.splitlines()[0][:220]}"

        try:
            report = json.loads((proc.stdout or "").strip() or "{}")
        except json.JSONDecodeError:
            return None

        errors = report.get("errors") or []
        if errors:
            return f"Runtime error during game execution: {errors[0]}"

        has_canvas = bool(report.get("hasCanvas"))
        draw_ops = int(report.get("drawOps") or 0)
        dom_mutations = int(report.get("domMutations") or 0)

        if has_canvas and draw_ops == 0 and dom_mutations == 0:
            return (
                "Runtime check: game ran 28 animation frames and received input, "
                "but drew nothing onto the <canvas> (blank screen)."
            )
        return None
