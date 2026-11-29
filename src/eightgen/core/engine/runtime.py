"""EightGen Runtime Engine v2 (EG) — embedded zero-dependency HTML5 game engine.

Provides a cohesive, single-file-safe JavaScript micro-engine bundled directly
into synthesized and LLM-generated games.  All subsystems are strictly
zero-dependency, opaque-origin safe (for sandboxed iframes), and compatible
with both standalone ``file://`` export and the 8Gen Web Studio bridge.
"""

from __future__ import annotations

RUNTIME_START_MARKER = "/* 8GEN:RUNTIME:START */"
RUNTIME_END_MARKER = "/* 8GEN:RUNTIME:END */"
RUNTIME_PLACEHOLDER = "<!-- 8GEN_RUNTIME -->"

# Scoped exclusively to the EG touch overlay so it never overrides custom game CSS.
EIGHTGEN_TOUCH_CSS = """
#eg-touch-layer {
  position: absolute; inset: auto 0 14px 0; display: none;
  justify-content: space-between; align-items: flex-end;
  padding: 0 18px; pointer-events: none; z-index: 20;
}
body.eg-touch #eg-touch-layer.eg-active { display: flex; }
@media (pointer: coarse) { #eg-touch-layer.eg-active { display: flex; } }
.eg-tgroup { display: flex; gap: 10px; align-items: center; pointer-events: auto; }
.eg-tpad { display: grid; grid-template-columns: repeat(3, 48px); grid-template-rows: repeat(2, 48px); gap: 6px; pointer-events: auto; }
.eg-tbtn {
  width: 58px; height: 58px; border-radius: 50%;
  border: 2px solid rgba(148, 163, 184, 0.45);
  background: rgba(15, 23, 42, 0.72); color: #f8fafc;
  font-size: 16px; font-weight: 800; letter-spacing: 0.4px;
  display: flex; align-items: center; justify-content: center;
  backdrop-filter: blur(6px); touch-action: none; cursor: pointer;
}
.eg-tpad .eg-tbtn { width: 48px; height: 48px; border-radius: 12px; font-size: 16px; }
.eg-tbtn.eg-primary {
  width: 76px; height: 76px;
  background: rgba(56, 189, 248, 0.25); border-color: rgba(56, 189, 248, 0.85);
}
.eg-tbtn:active, .eg-tbtn.is-down {
  background: rgba(56, 189, 248, 0.45); border-color: #38bdf8; transform: scale(0.95);
}
""".strip()

# Full responsive canvas shell CSS used only when the document has no <style> tag.
EIGHTGEN_SHELL_CSS = (
    """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 100%; height: 100%; overflow: hidden;
  background: var(--eg-bg, #070b14); color: var(--eg-text, #f8fafc);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  user-select: none; -webkit-user-select: none; touch-action: none;
}
body { display: flex; align-items: center; justify-content: center; }
#eg-shell, #shell {
  position: relative; width: 100%; height: 100%;
  display: flex; align-items: center; justify-content: center; overflow: hidden;
}
canvas {
  display: block; max-width: 100%; max-height: 100%;
  object-fit: contain; outline: none; cursor: crosshair;
}
"""
    + "\n"
    + EIGHTGEN_TOUCH_CSS
).strip()

EIGHTGEN_RUNTIME_JS = r"""
/* 8GEN:RUNTIME:START */
(function (global) {
  'use strict';
  if (global.__EG_RUNTIME__ && global.EG) return;

  const storage = {
    get(key, fallback = null) {
      try {
        const v = global.localStorage ? global.localStorage.getItem(key) : null;
        return v === null ? fallback : v;
      } catch (e) { return fallback; }
    },
    set(key, val) {
      try { if (global.localStorage) global.localStorage.setItem(key, String(val)); } catch (e) {}
    },
    getNum(key, fallback = 0) {
      const n = Number(storage.get(key, fallback));
      return Number.isFinite(n) ? n : fallback;
    }
  };

  function createRng(seed) {
    let s = (seed >>> 0) || (Date.now() >>> 0) || 1337;
    const rng = {
      next() {
        s = (s + 0x6D2B79F5) | 0;
        let t = Math.imul(s ^ (s >>> 15), 1 | s);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
      },
      range(min, max) { return min + rng.next() * (max - min); },
      int(min, max) { return Math.floor(rng.range(min, max + 1)); },
      pick(arr) { return arr && arr.length ? arr[Math.floor(rng.next() * arr.length)] : undefined; },
      shuffle(arr) {
        const out = arr.slice();
        for (let i = out.length - 1; i > 0; i--) {
          const j = Math.floor(rng.next() * (i + 1));
          const tmp = out[i]; out[i] = out[j]; out[j] = tmp;
        }
        return out;
      },
      bag(items) {
        let pool = [];
        return function nextFromBag() {
          if (!pool.length) pool = rng.shuffle(items);
          return pool.pop();
        };
      }
    };
    return rng;
  }
  const rng = createRng();

  const phys = {
    clamp(v, min, max) { return v < min ? min : (v > max ? max : v); },
    lerp(a, b, t) { return a + (b - a) * t; },
    approach(cur, target, step) {
      if (cur < target) return Math.min(target, cur + step);
      if (cur > target) return Math.max(target, cur - step);
      return target;
    },
    dist(x1, y1, x2, y2) { return Math.hypot(x2 - x1, y2 - y1); },
    angle(x1, y1, x2, y2) { return Math.atan2(y2 - y1, x2 - x1); },
    angleDiff(a, b) {
      let d = ((b - a + Math.PI) % (Math.PI * 2)) - Math.PI;
      return d < -Math.PI ? d + Math.PI * 2 : d;
    },
    vec(ang, len = 1) { return { x: Math.cos(ang) * len, y: Math.sin(ang) * len }; },
    aabb(a, b) {
      const aw = a.w !== undefined ? a.w : (a.width || 0);
      const ah = a.h !== undefined ? a.h : (a.height || 0);
      const bw = b.w !== undefined ? b.w : (b.width || 0);
      const bh = b.h !== undefined ? b.h : (b.height || 0);
      return a.x < b.x + bw && a.x + aw > b.x && a.y < b.y + bh && a.y + ah > b.y;
    },
    circle(a, b) {
      const ar = a.r !== undefined ? a.r : (a.radius || 0);
      const br = b.r !== undefined ? b.r : (b.radius || 0);
      const dx = a.x - b.x, dy = a.y - b.y;
      return dx * dx + dy * dy <= (ar + br) * (ar + br);
    },
    circleRect(cx, cy, r, rect) {
      const rw = rect.w !== undefined ? rect.w : (rect.width || 0);
      const rh = rect.h !== undefined ? rect.h : (rect.height || 0);
      const nx = phys.clamp(cx, rect.x, rect.x + rw);
      const ny = phys.clamp(cy, rect.y, rect.y + rh);
      const dx = cx - nx, dy = cy - ny;
      return dx * dx + dy * dy <= r * r;
    },
    segmentCircle(x1, y1, x2, y2, cx, cy, r) {
      const dx = x2 - x1, dy = y2 - y1;
      const lenSq = dx * dx + dy * dy;
      if (lenSq <= 1e-8) return Math.hypot(cx - x1, cy - y1) <= r;
      const t = phys.clamp(((cx - x1) * dx + (cy - y1) * dy) / lenSq, 0, 1);
      const px = x1 + t * dx, py = y1 + t * dy;
      return (cx - px) * (cx - px) + (cy - py) * (cy - py) <= r * r;
    },
    moveAndSlide(ent, solids, dt, bounds) {
      const res = { hitX: false, hitY: false, onGround: false, onCeiling: false, onWall: false };
      const w = ent.w !== undefined ? ent.w : (ent.width || 0);
      const h = ent.h !== undefined ? ent.h : (ent.height || 0);
      ent.x += (ent.vx || 0) * dt;
      for (let i = 0; i < solids.length; i++) {
        const s = solids[i];
        if (s.oneWay) continue;
        if (!phys.aabb({ x: ent.x, y: ent.y, w, h }, s)) continue;
        const sw = s.w !== undefined ? s.w : (s.width || 0);
        if (ent.vx > 0) ent.x = s.x - w;
        else if (ent.vx < 0) ent.x = s.x + sw;
        ent.vx = 0; res.hitX = true; res.onWall = true;
      }
      const prevBottom = ent.y + h;
      ent.y += (ent.vy || 0) * dt;
      for (let i = 0; i < solids.length; i++) {
        const s = solids[i];
        const sh = s.h !== undefined ? s.h : (s.height || 0);
        if (s.oneWay && ((ent.vy || 0) < 0 || prevBottom > s.y + 4)) continue;
        if (!phys.aabb({ x: ent.x, y: ent.y, w, h }, s)) continue;
        if ((ent.vy || 0) >= 0) {
          ent.y = s.y - h; ent.vy = 0; res.hitY = true; res.onGround = true;
        } else {
          ent.y = s.y + sh; ent.vy = 0; res.hitY = true; res.onCeiling = true;
        }
      }
      if (bounds) {
        if (bounds.w !== undefined) {
          if (ent.x < 0) { ent.x = 0; ent.vx = 0; res.onWall = true; }
          if (ent.x + w > bounds.w) { ent.x = bounds.w - w; ent.vx = 0; res.onWall = true; }
        }
        if (bounds.clampTop && ent.y < 0) { ent.y = 0; ent.vy = 0; res.onCeiling = true; }
      }
      ent.onGround = res.onGround;
      return res;
    },
    separate(list, minDist, strength = 140, dt = 1 / 60) {
      for (let i = 0; i < list.length; i++) {
        const a = list[i];
        if (a.alive === false) continue;
        for (let j = i + 1; j < list.length; j++) {
          const b = list[j];
          if (b.alive === false) continue;
          const dx = b.x - a.x, dy = b.y - a.y;
          const d = Math.hypot(dx, dy);
          if (d > 0.001 && d < minDist) {
            const push = ((minDist - d) / minDist) * strength * dt;
            const nx = dx / d, ny = dy / d;
            a.x -= nx * push; a.y -= ny * push;
            b.x += nx * push; b.y += ny * push;
          }
        }
      }
    },
    wrap(ent, w, h, pad = 0) {
      if (ent.x < -pad) ent.x = w + pad;
      else if (ent.x > w + pad) ent.x = -pad;
      if (ent.y < -pad) ent.y = h + pad;
      else if (ent.y > h + pad) ent.y = -pad;
    }
  };

  // Procedural Web Audio Synthesizer with limiter and noise buffer
  const sfx = (() => {
    let ctx = null, master = null, noiseBuf = null, muted = false;
    function init() {
      try {
        if (!ctx) {
          const AC = global.AudioContext || global.webkitAudioContext;
          if (!AC) return null;
          ctx = new AC();
          if (ctx.createDynamicsCompressor && ctx.createGain) {
            const comp = ctx.createDynamicsCompressor();
            master = ctx.createGain();
            master.gain.value = 0.75;
            master.connect(comp);
            comp.connect(ctx.destination);
          } else {
            master = ctx.destination;
          }
        }
        if (ctx.state === 'suspended' && ctx.resume) ctx.resume();
      } catch (e) {}
      return ctx;
    }
    function ensureNoise() {
      if (!ctx || noiseBuf || !ctx.createBuffer) return noiseBuf;
      const len = Math.floor((ctx.sampleRate || 44100) * 0.5);
      noiseBuf = ctx.createBuffer(1, len, ctx.sampleRate || 44100);
      const ch = noiseBuf.getChannelData(0);
      for (let i = 0; i < len; i++) ch[i] = Math.random() * 2 - 1;
      return noiseBuf;
    }
    function tone(freq, type = 'sine', duration = 0.1, endFreq = null, gainVal = 0.18, delay = 0) {
      if (muted) return;
      try {
        const c = init();
        if (!c || !c.createOscillator || !c.createGain) return;
        const osc = c.createOscillator();
        const g = c.createGain();
        const t0 = (c.currentTime || 0) + delay;
        osc.type = type;
        osc.frequency.setValueAtTime(Math.max(20, freq), t0);
        if (endFreq) osc.frequency.exponentialRampToValueAtTime(Math.max(15, endFreq), t0 + duration);
        g.gain.setValueAtTime(Math.max(0.001, gainVal), t0);
        g.gain.exponentialRampToValueAtTime(0.001, t0 + duration);
        osc.connect(g);
        g.connect(master || c.destination);
        osc.start(t0);
        osc.stop(t0 + duration + 0.01);
      } catch (e) {}
    }
    function noise(duration = 0.22, filterFreq = 900, filterType = 'lowpass', gainVal = 0.22) {
      if (muted) return;
      try {
        const c = init();
        if (!c || !c.createBufferSource || !c.createGain) {
          tone(130, 'square', duration, 30, gainVal);
          return;
        }
        const buf = ensureNoise();
        if (!buf) return;
        const src = c.createBufferSource();
        src.buffer = buf;
        const g = c.createGain();
        const t0 = c.currentTime || 0;
        g.gain.setValueAtTime(Math.max(0.001, gainVal), t0);
        g.gain.exponentialRampToValueAtTime(0.001, t0 + duration);
        if (c.createBiquadFilter) {
          const flt = c.createBiquadFilter();
          flt.type = filterType;
          flt.frequency.setValueAtTime(filterFreq, t0);
          flt.frequency.exponentialRampToValueAtTime(Math.max(60, filterFreq * 0.2), t0 + duration);
          src.connect(flt);
          flt.connect(g);
        } else {
          src.connect(g);
        }
        g.connect(master || c.destination);
        src.start(t0);
        src.stop(t0 + duration + 0.01);
      } catch (e) {}
    }
    const SCALE = [523.25, 587.33, 659.25, 783.99, 880, 1046.5, 1174.66, 1318.5];
    const api = {
      init, tone, playTone: tone, noise,
      setMuted(v) { muted = Boolean(v); return muted; },
      toggleMute() { muted = !muted; return muted; },
      isMuted() { return muted; },
      play(kind) { if (kind && typeof api[kind] === 'function') api[kind](); else api.click(); },
      laser: () => tone(900, 'sawtooth', 0.10, 160, 0.13),
      fire: () => tone(780, 'square', 0.09, 140, 0.12),
      shoot: () => tone(880, 'sawtooth', 0.10, 150, 0.13),
      explosion: () => { noise(0.28, 720, 'lowpass', 0.26); tone(120, 'sine', 0.24, 28, 0.24); },
      hit: () => { tone(260, 'triangle', 0.07, 65, 0.18); noise(0.05, 1600, 'bandpass', 0.10); },
      hurt: () => { tone(220, 'sawtooth', 0.18, 55, 0.22); noise(0.14, 520, 'lowpass', 0.16); },
      pickup: () => { tone(523, 'sine', 0.08, 784, 0.15); tone(784, 'sine', 0.11, 1046, 0.15, 0.05); },
      coin: () => { tone(987, 'square', 0.06, 987, 0.09); tone(1318, 'square', 0.14, 1318, 0.11, 0.05); },
      jump: () => tone(190, 'sine', 0.15, 520, 0.17),
      dash: () => noise(0.11, 2200, 'bandpass', 0.16),
      bounce: () => tone(420, 'triangle', 0.07, 560, 0.14),
      powerup: () => { tone(392, 'triangle', 0.09, 523, 0.15); tone(523, 'triangle', 0.09, 659, 0.15, 0.07); tone(659, 'triangle', 0.16, 1046, 0.17, 0.14); },
      combo: (step = 0) => { const f = SCALE[Math.max(0, Math.min(SCALE.length - 1, step))]; tone(f, 'triangle', 0.12, f * 1.25, 0.15); },
      win: () => { tone(523, 'triangle', 0.1, 523, 0.16); tone(659, 'triangle', 0.1, 659, 0.16, 0.09); tone(784, 'triangle', 0.1, 784, 0.16, 0.18); tone(1046, 'triangle', 0.26, 1046, 0.18, 0.27); },
      gameover: () => { tone(330, 'sawtooth', 0.18, 196, 0.18); tone(196, 'sawtooth', 0.36, 72, 0.22, 0.18); },
      click: () => tone(640, 'sine', 0.035, 880, 0.09)
    };
    return api;
  })();

  // Particle System, Shockwave Rings, Trails, Screen Flash & Hitstop
  class ParticleFX {
    constructor() {
      this.particles = [];
      this.rings = [];
      this.floatingTexts = [];
      this.shakeIntensity = 0;
      this.flashColor = '#ffffff';
      this.flashAlpha = 0;
      this.flashDecay = 4;
      this.hitstopTimer = 0;
      this.slowMoTimer = 0;
      this.slowMoFactor = 1;
    }
    spawnBurst(x, y, color = '#38bdf8', count = 14, speed = 180, opts = {}) {
      const normalized = speed <= 15 ? speed * 55 : speed;
      const shape = opts.shape || 'circle';
      const gravity = opts.gravity || 0;
      for (let i = 0; i < count; i++) {
        const ang = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.7;
        const vel = (0.35 + Math.random() * 0.75) * normalized;
        const life = opts.life || (0.35 + Math.random() * 0.35);
        this.particles.push({
          x, y, vx: Math.cos(ang) * vel, vy: Math.sin(ang) * vel,
          radius: opts.radius || (Math.random() * 3 + 1.5),
          color, shape, gravity, life, maxLife: life, alpha: 1
        });
      }
    }
    burst(x, y, color, count, speed, opts) { this.spawnBurst(x, y, color, count, speed, opts); }
    emit(x, y, color, count, speed, opts) { this.spawnBurst(x, y, color, count, speed, opts); }
    ring(x, y, color = '#38bdf8', maxRadius = 48, duration = 0.32) {
      this.rings.push({ x, y, color, r: 4, maxR: maxRadius, life: duration, maxLife: duration });
    }
    trail(x, y, color = '#38bdf8', radius = 3, life = 0.24) {
      this.particles.push({
        x, y, vx: 0, vy: 0, radius, color, shape: 'circle', gravity: 0, life, maxLife: life, alpha: 0.8
      });
    }
    spawnFloatingText(text, x, y, color = '#ffffff', opts = {}) {
      this.floatingTexts.push({
        text: String(text), x, y, color, vy: opts.vy || -48,
        life: opts.life || 0.85, maxLife: opts.life || 0.85, alpha: 1,
        size: opts.size || 15
      });
    }
    text(str, x, y, color, opts) { this.spawnFloatingText(str, x, y, color, opts); }
    flash(color = '#ffffff', alpha = 0.35, duration = 0.16) {
      this.flashColor = color;
      this.flashAlpha = Math.max(this.flashAlpha, alpha);
      this.flashDecay = alpha / Math.max(0.05, duration);
    }
    shake(amount = 6) { this.shakeIntensity = Math.max(this.shakeIntensity, amount); }
    triggerScreenShake(amount = 10) { this.shake(amount); }
    hitstop(sec = 0.045) { this.hitstopTimer = Math.max(this.hitstopTimer, sec); }
    slowMo(scale = 0.3, sec = 0.16) { this.slowMoFactor = scale; this.slowMoTimer = Math.max(this.slowMoTimer, sec); }
    clear() {
      this.particles.length = 0; this.rings.length = 0; this.floatingTexts.length = 0;
      this.shakeIntensity = 0; this.flashAlpha = 0; this.hitstopTimer = 0; this.slowMoTimer = 0; this.slowMoFactor = 1;
    }
    update(dt = 1 / 60) {
      const step = Math.min(0.05, Math.max(0.001, dt));
      for (let i = this.particles.length - 1; i >= 0; i--) {
        const p = this.particles[i];
        p.vy += p.gravity * step;
        p.x += p.vx * step; p.y += p.vy * step;
        const damp = Math.pow(0.08, step);
        p.vx *= damp; p.vy *= damp;
        p.life -= step;
        p.alpha = Math.max(0, p.life / p.maxLife);
        if (p.life <= 0) this.particles.splice(i, 1);
      }
      for (let i = this.rings.length - 1; i >= 0; i--) {
        const rg = this.rings[i];
        rg.life -= step;
        const t = 1 - Math.max(0, rg.life / rg.maxLife);
        rg.r = 4 + (rg.maxR - 4) * (1 - (1 - t) * (1 - t));
        if (rg.life <= 0) this.rings.splice(i, 1);
      }
      for (let i = this.floatingTexts.length - 1; i >= 0; i--) {
        const ft = this.floatingTexts[i];
        ft.y += ft.vy * step;
        ft.life -= step;
        ft.alpha = Math.max(0, ft.life / ft.maxLife);
        if (ft.life <= 0) this.floatingTexts.splice(i, 1);
      }
      if (this.shakeIntensity > 0) {
        this.shakeIntensity *= Math.pow(0.002, step);
        if (this.shakeIntensity < 0.2) this.shakeIntensity = 0;
      }
      if (this.flashAlpha > 0) this.flashAlpha = Math.max(0, this.flashAlpha - this.flashDecay * step);
    }
    applyScreenShake(ctx) {
      if (this.shakeIntensity > 0) {
        ctx.translate(
          (Math.random() - 0.5) * this.shakeIntensity * 2,
          (Math.random() - 0.5) * this.shakeIntensity * 2
        );
      }
    }
    applyShake(ctx) { this.applyScreenShake(ctx); }
    draw(ctx) {
      ctx.save();
      for (let i = 0; i < this.rings.length; i++) {
        const rg = this.rings[i];
        ctx.globalAlpha = Math.max(0, rg.life / rg.maxLife);
        ctx.strokeStyle = rg.color;
        ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.arc(rg.x, rg.y, rg.r, 0, Math.PI * 2); ctx.stroke();
      }
      for (let i = 0; i < this.particles.length; i++) {
        const p = this.particles[i];
        ctx.globalAlpha = p.alpha;
        ctx.fillStyle = p.color;
        if (p.shape === 'spark') {
          ctx.strokeStyle = p.color; ctx.lineWidth = Math.max(1.5, p.radius * 0.65);
          ctx.beginPath(); ctx.moveTo(p.x, p.y);
          ctx.lineTo(p.x - p.vx * 0.035, p.y - p.vy * 0.035);
          ctx.stroke();
        } else if (p.shape === 'square') {
          ctx.fillRect(p.x - p.radius, p.y - p.radius, p.radius * 2, p.radius * 2);
        } else {
          ctx.beginPath(); ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2); ctx.fill();
        }
      }
      for (let i = 0; i < this.floatingTexts.length; i++) {
        const ft = this.floatingTexts[i];
        ctx.globalAlpha = ft.alpha;
        ctx.font = 'bold ' + ft.size + 'px -apple-system, sans-serif';
        ctx.textAlign = 'center';
        ctx.lineWidth = 3;
        ctx.strokeStyle = 'rgba(2,6,23,0.85)';
        ctx.strokeText(ft.text, ft.x, ft.y);
        ctx.fillStyle = ft.color;
        ctx.fillText(ft.text, ft.x, ft.y);
      }
      ctx.restore();
    }
    drawOverlay(ctx, w, h) {
      if (this.flashAlpha > 0) {
        ctx.save();
        ctx.globalAlpha = this.flashAlpha;
        ctx.fillStyle = this.flashColor;
        ctx.fillRect(0, 0, w, h);
        ctx.restore();
      }
    }
  }
  const fx = new ParticleFX();

  // Procedural 2D Camera
  const camera = {
    x: 0, y: 0, zoom: 1, targetZoom: 1, viewW: 800, viewH: 600, worldW: 800, worldH: 600,
    reset(vw = 800, vh = 600, ww = vw, wh = vh) {
      camera.x = 0; camera.y = 0; camera.zoom = 1; camera.targetZoom = 1;
      camera.viewW = vw; camera.viewH = vh; camera.worldW = ww; camera.worldH = wh;
    },
    follow(tx, ty, dt = 1 / 60, opts = {}) {
      const rate = Math.min(1, dt * (opts.lerp || 8));
      const desiredX = tx - camera.viewW / 2 + (opts.lookAheadX || 0);
      const desiredY = ty - camera.viewH / 2 + (opts.lookAheadY || 0);
      camera.x += (desiredX - camera.x) * rate;
      camera.y += (desiredY - camera.y) * rate;
      camera.x = phys.clamp(camera.x, 0, Math.max(0, camera.worldW - camera.viewW));
      camera.y = phys.clamp(camera.y, 0, Math.max(0, camera.worldH - camera.viewH));
    },
    shake(amt = 6) { fx.shake(amt); },
    zoomPunch(amt = 0.04) { camera.zoom = 1 + amt; },
    update(dt = 1 / 60) { camera.zoom = phys.lerp(camera.zoom, camera.targetZoom, Math.min(1, dt * 10)); },
    begin(ctx) {
      ctx.save();
      if (camera.zoom !== 1) {
        ctx.translate(camera.viewW / 2, camera.viewH / 2);
        ctx.scale(camera.zoom, camera.zoom);
        ctx.translate(-camera.viewW / 2, -camera.viewH / 2);
      }
      fx.applyScreenShake(ctx);
      ctx.translate(-camera.x, -camera.y);
    },
    end(ctx) { ctx.restore(); },
    screenToWorld(sx, sy) { return { x: sx + camera.x, y: sy + camera.y }; }
  };

  // Procedural Sprite Compiler & Vector Helpers
  const gfx = {
    sprite(rows, palette, scale = 3) {
      if (!rows || !rows.length) return null;
      const h = rows.length;
      const w = rows.reduce((m, r) => Math.max(m, r.length), 0);
      const c = document.createElement('canvas');
      c.width = Math.max(1, w * scale);
      c.height = Math.max(1, h * scale);
      const g = c.getContext('2d');
      if (g) {
        for (let y = 0; y < h; y++) {
          const row = rows[y];
          for (let x = 0; x < row.length; x++) {
            const ch = row[x];
            if (ch === '.' || ch === ' ') continue;
            const col = palette[ch];
            if (!col) continue;
            g.fillStyle = col;
            g.fillRect(x * scale, y * scale, scale, scale);
          }
        }
      }
      return { canvas: c, w: c.width, h: c.height, scale };
    },
    drawSprite(ctx, spr, x, y, opts = {}) {
      if (!spr || !spr.canvas) return;
      const ax = opts.anchorX !== undefined ? opts.anchorX : 0.5;
      const ay = opts.anchorY !== undefined ? opts.anchorY : 0.5;
      const sc = opts.scale !== undefined ? opts.scale : 1;
      ctx.save();
      if (opts.alpha !== undefined) ctx.globalAlpha = opts.alpha;
      ctx.translate(x, y);
      if (opts.angle) ctx.rotate(opts.angle);
      ctx.scale((opts.flipX ? -1 : 1) * sc, (opts.flipY ? -1 : 1) * sc);
      ctx.imageSmoothingEnabled = false;
      ctx.drawImage(spr.canvas, -spr.w * ax, -spr.h * ay);
      ctx.restore();
    },
    starfield(count, w, h, layers = 3) {
      const stars = [];
      for (let i = 0; i < count; i++) {
        const layer = (i % layers) + 1;
        stars.push({
          x: rng.range(0, w), y: rng.range(0, h),
          size: layer === 3 ? 2.2 : (layer === 2 ? 1.4 : 0.9),
          speed: 22 * layer, alpha: 0.25 + layer * 0.22
        });
      }
      return stars;
    },
    drawStarfield(ctx, stars, dt, w, h, speedScale = 1, color = '#e2e8f0') {
      ctx.save();
      ctx.fillStyle = color;
      for (let i = 0; i < stars.length; i++) {
        const s = stars[i];
        s.y += s.speed * speedScale * dt;
        if (s.y > h) { s.y = -2; s.x = rng.range(0, w); }
        ctx.globalAlpha = s.alpha;
        ctx.fillRect(s.x, s.y, s.size, s.size);
      }
      ctx.restore();
    },
    bgGrid(ctx, w, h, size = 40, color = 'rgba(56,189,248,0.08)', ox = 0, oy = 0) {
      ctx.save();
      ctx.strokeStyle = color;
      ctx.lineWidth = 1;
      const sx = ((ox % size) + size) % size;
      const sy = ((oy % size) + size) % size;
      ctx.beginPath();
      for (let x = -sx; x <= w; x += size) { ctx.moveTo(x, 0); ctx.lineTo(x, h); }
      for (let y = -sy; y <= h; y += size) { ctx.moveTo(0, y); ctx.lineTo(w, y); }
      ctx.stroke();
      ctx.restore();
    },
    roundRect(ctx, x, y, w, h, r = 8) {
      const rad = Math.min(r, w / 2, h / 2);
      ctx.beginPath();
      ctx.moveTo(x + rad, y);
      ctx.lineTo(x + w - rad, y);
      ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
      ctx.lineTo(x + w, y + h - rad);
      ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
      ctx.lineTo(x + rad, y + h);
      ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
      ctx.lineTo(x, y + rad);
      ctx.quadraticCurveTo(x, y, x + rad, y);
      ctx.closePath();
    },
    bar(ctx, x, y, w, h, ratio, fg = '#10b981', bg = 'rgba(15,23,42,0.8)', border = 'rgba(255,255,255,0.2)') {
      const pct = phys.clamp(ratio, 0, 1);
      ctx.save();
      ctx.fillStyle = bg; ctx.fillRect(x, y, w, h);
      ctx.fillStyle = fg; ctx.fillRect(x, y, w * pct, h);
      if (border) { ctx.strokeStyle = border; ctx.lineWidth = 1; ctx.strokeRect(x, y, w, h); }
      ctx.restore();
    }
  };

  // Unified Cross-Platform Input + Adaptive Touch Overlay
  const input = (() => {
    const keys = Object.create(null);
    const pressed = Object.create(null);
    const released = Object.create(null);
    const touchVirtual = Object.create(null);
    let ptrX = 0, ptrY = 0, ptrDown = false, ptrJustDown = false, ptrJustUp = false;
    let swipeStart = null, swipeDir = null, interacted = false, suppressAction = false;

    function isEditable(el) {
      return el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT');
    }
    global.addEventListener('keydown', (e) => {
      if (isEditable(e.target)) return;
      sfx.init();
      interacted = true;
      if (!keys[e.code]) { pressed[e.code] = true; pressed[e.key] = true; }
      keys[e.code] = true; keys[e.key] = true;
      if (['Space', ' ', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code) ||
          ['Space', ' ', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key)) {
        if (e.preventDefault) e.preventDefault();
      }
    });
    global.addEventListener('keyup', (e) => {
      keys[e.code] = false; keys[e.key] = false;
      released[e.code] = true; released[e.key] = true;
      if (e.code === 'Space' || e.key === ' ') suppressAction = false;
    });
    global.addEventListener('blur', () => {
      Object.keys(keys).forEach((k) => { keys[k] = false; });
      Object.keys(touchVirtual).forEach((k) => { touchVirtual[k] = false; });
      ptrDown = false; suppressAction = false;
    });

    function mapClient(canvas, clientX, clientY) {
      const rect = canvas.getBoundingClientRect ? canvas.getBoundingClientRect() : { left: 0, top: 0, width: canvas.width, height: canvas.height };
      const rw = rect.width || canvas.width || 1;
      const rh = rect.height || canvas.height || 1;
      ptrX = ((clientX - rect.left) / rw) * canvas.width;
      ptrY = ((clientY - rect.top) / rh) * canvas.height;
    }

    function bindCanvas(canvas) {
      if (!canvas || canvas.__egBound) return;
      canvas.__egBound = true;
      if (canvas.setAttribute) canvas.setAttribute('tabindex', '0');
      if (canvas.style) canvas.style.outline = 'none';

      canvas.addEventListener('mousemove', (e) => { mapClient(canvas, e.clientX || 0, e.clientY || 0); });
      canvas.addEventListener('pointermove', (e) => { mapClient(canvas, e.clientX || 0, e.clientY || 0); });
      const onDown = (e) => {
        if (canvas.focus) try { canvas.focus(); } catch (err) {}
        sfx.init();
        interacted = true;
        if (!ptrDown) ptrJustDown = true;
        ptrDown = true;
        const pt = (e.touches && e.touches[0]) ? e.touches[0] : e;
        mapClient(canvas, pt.clientX || 0, pt.clientY || 0);
        swipeStart = { x: pt.clientX || 0, y: pt.clientY || 0 };
        if (e.type === 'touchstart' && e.preventDefault) {
          if (document.body && document.body.classList) document.body.classList.add('eg-touch');
          e.preventDefault();
        }
      };
      canvas.addEventListener('mousedown', onDown);
      canvas.addEventListener('pointerdown', onDown);
      canvas.addEventListener('touchstart', onDown, { passive: false });
      canvas.addEventListener('touchmove', (e) => {
        if (e.touches && e.touches[0]) {
          const t = e.touches[0];
          mapClient(canvas, t.clientX || 0, t.clientY || 0);
          if (swipeStart) {
            const dx = (t.clientX || 0) - swipeStart.x;
            const dy = (t.clientY || 0) - swipeStart.y;
            if (Math.hypot(dx, dy) >= 22) {
              swipeDir = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up');
              swipeStart = { x: t.clientX || 0, y: t.clientY || 0 };
            }
          }
        }
        if (e.preventDefault) e.preventDefault();
      }, { passive: false });

      const onUp = () => {
        if (ptrDown) ptrJustUp = true;
        ptrDown = false; swipeStart = null; suppressAction = false;
      };
      global.addEventListener('mouseup', onUp);
      global.addEventListener('pointerup', onUp);
      global.addEventListener('touchend', onUp);
    }

    function mountTouch(mode = 'none') {
      if (!document.body || !document.createElement) return;
      let layer = document.getElementById('eg-touch-layer');
      if (!layer) {
        layer = document.createElement('div');
        layer.id = 'eg-touch-layer';
        const shell = document.getElementById('eg-shell') || document.getElementById('shell') || document.body;
        shell.appendChild(layer);
      }
      layer.innerHTML = '';
      if (!mode || mode === 'none' || mode === 'tap' || mode === 'paddle') {
        layer.className = '';
        return;
      }
      layer.className = 'eg-active';

      function makeBtn(label, keyName, cls = '') {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'eg-tbtn ' + cls;
        b.textContent = label;
        const down = (e) => {
          if (e.preventDefault) e.preventDefault();
          sfx.init(); interacted = true;
          if (!touchVirtual[keyName]) pressed[keyName] = true;
          touchVirtual[keyName] = true;
          if (b.classList) b.classList.add('is-down');
        };
        const up = (e) => {
          if (e && e.preventDefault) e.preventDefault();
          touchVirtual[keyName] = false;
          released[keyName] = true;
          if (b.classList) b.classList.remove('is-down');
        };
        b.addEventListener('pointerdown', down);
        b.addEventListener('pointerup', up);
        b.addEventListener('pointercancel', up);
        b.addEventListener('pointerleave', up);
        b.addEventListener('touchstart', down, { passive: false });
        b.addEventListener('touchend', up, { passive: false });
        return b;
      }

      if (mode === 'platformer') {
        const leftGrp = document.createElement('div'); leftGrp.className = 'eg-tgroup';
        leftGrp.appendChild(makeBtn('◀', 'left'));
        leftGrp.appendChild(makeBtn('▶', 'right'));
        const rightGrp = document.createElement('div'); rightGrp.className = 'eg-tgroup';
        rightGrp.appendChild(makeBtn('DASH', 'dash'));
        rightGrp.appendChild(makeBtn('JUMP', 'action', 'eg-primary'));
        layer.appendChild(leftGrp); layer.appendChild(rightGrp);
      } else if (mode === 'dpad' || mode === 'twinstick') {
        const pad = document.createElement('div'); pad.className = 'eg-tpad';
        const blank = () => document.createElement('div');
        pad.appendChild(blank()); pad.appendChild(makeBtn('▲', 'up')); pad.appendChild(blank());
        pad.appendChild(makeBtn('◀', 'left')); pad.appendChild(makeBtn('▼', 'down')); pad.appendChild(makeBtn('▶', 'right'));
        const rightGrp = document.createElement('div'); rightGrp.className = 'eg-tgroup';
        if (mode === 'twinstick') rightGrp.appendChild(makeBtn('DASH', 'dash'));
        rightGrp.appendChild(makeBtn(mode === 'twinstick' ? 'FIRE' : 'ACT', 'action', 'eg-primary'));
        layer.appendChild(pad); layer.appendChild(rightGrp);
      }
    }

    return {
      bindCanvas, mountTouch,
      consumeTransition() {
        suppressAction = true;
        ptrJustDown = false;
        Object.keys(pressed).forEach((k) => { delete pressed[k]; });
      },
      isDown: (code) => Boolean(keys[code] || touchVirtual[code]),
      wasPressed: (code) => Boolean(pressed[code]),
      justPressed: (code) => Boolean(pressed[code]),
      wasReleased: (code) => Boolean(released[code]),
      isLeft: () => Boolean(keys.ArrowLeft || keys.KeyA || keys.a || keys.A || touchVirtual.left),
      isRight: () => Boolean(keys.ArrowRight || keys.KeyD || keys.d || keys.D || touchVirtual.right),
      isUp: () => Boolean(keys.ArrowUp || keys.KeyW || keys.w || keys.W || touchVirtual.up),
      isDownDir: () => Boolean(keys.ArrowDown || keys.KeyS || keys.s || keys.S || touchVirtual.down),
      isAction: () => !suppressAction && Boolean(keys.Space || keys[' '] || keys.KeyZ || keys.z || keys.Enter || ptrDown || touchVirtual.action),
      justAction: () => !suppressAction && Boolean(pressed.Space || pressed[' '] || pressed.KeyZ || pressed.Enter || ptrJustDown || pressed.action),
      isDash: () => Boolean(keys.ShiftLeft || keys.ShiftRight || keys.KeyX || keys.x || touchVirtual.dash),
      justDash: () => Boolean(pressed.ShiftLeft || pressed.ShiftRight || pressed.KeyX || pressed.dash),
      axis() {
        let x = (this.isRight() ? 1 : 0) - (this.isLeft() ? 1 : 0);
        let y = (this.isDownDir() ? 1 : 0) - (this.isUp() ? 1 : 0);
        const len = Math.hypot(x, y);
        if (len > 1) { x /= len; y /= len; }
        return { x, y };
      },
      pointer() {
        const w = camera.screenToWorld(ptrX, ptrY);
        return {
          x: ptrX, y: ptrY, worldX: w.x, worldY: w.y,
          isDown: !suppressAction && ptrDown,
          justDown: !suppressAction && ptrJustDown,
          justUp: ptrJustUp
        };
      },
      swipe() { const s = swipeDir; swipeDir = null; return s; },
      hasInteracted: () => interacted,
      endTick() {
        Object.keys(pressed).forEach((k) => { delete pressed[k]; });
        Object.keys(released).forEach((k) => { delete released[k]; });
        ptrJustDown = false; ptrJustUp = false;
      }
    };
  })();

  // Built-in Canvas UI & Overlays
  const ui = {
    hud(ctx, w, items, palette = {}) {
      ctx.save();
      ctx.fillStyle = 'rgba(2, 6, 23, 0.72)';
      ctx.fillRect(12, 10, w - 24, 34);
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.22)';
      ctx.lineWidth = 1;
      ctx.strokeRect(12, 10, w - 24, 34);
      ctx.font = 'bold 14px -apple-system, sans-serif';
      ctx.textBaseline = 'middle';
      const step = (w - 48) / Math.max(1, items.length);
      for (let i = 0; i < items.length; i++) {
        const item = items[i];
        const x = 24 + i * step;
        ctx.textAlign = 'left';
        ctx.fillStyle = item.color || palette.text || '#f8fafc';
        ctx.fillText(String(item.label) + ' ' + String(item.value), x, 27);
      }
      ctx.restore();
    },
    titleScreen(ctx, w, h, opts = {}) {
      const p = opts.palette || {};
      ctx.save();
      ctx.fillStyle = 'rgba(2, 6, 23, 0.74)';
      ctx.fillRect(0, 0, w, h);
      ctx.textAlign = 'center';
      ctx.fillStyle = p.primary || '#38bdf8';
      ctx.font = '900 38px -apple-system, sans-serif';
      ctx.fillText(opts.title || '8GEN ARCADE', w / 2, h * 0.36);
      if (opts.subtitle) {
        ctx.fillStyle = p.muted || '#cbd5e1';
        ctx.font = '15px -apple-system, sans-serif';
        ctx.fillText(opts.subtitle, w / 2, h * 0.45);
      }
      if (opts.controls) {
        ctx.fillStyle = '#94a3b8';
        ctx.font = '13px -apple-system, sans-serif';
        ctx.fillText(opts.controls, w / 2, h * 0.56);
      }
      const pulse = 0.65 + 0.35 * Math.sin(Date.now() * 0.005);
      ctx.globalAlpha = pulse;
      ctx.fillStyle = p.accent || '#f59e0b';
      ctx.font = 'bold 18px -apple-system, sans-serif';
      ctx.fillText(opts.cta || 'PRESS SPACE OR CLICK TO START', w / 2, h * 0.70);
      ctx.restore();
    },
    pauseScreen(ctx, w, h, opts = {}) {
      ctx.save();
      ctx.fillStyle = 'rgba(2, 6, 23, 0.78)';
      ctx.fillRect(0, 0, w, h);
      ctx.textAlign = 'center';
      ctx.fillStyle = '#f8fafc';
      ctx.font = '900 40px -apple-system, sans-serif';
      ctx.fillText('PAUSED', w / 2, h / 2 - 14);
      ctx.fillStyle = '#94a3b8';
      ctx.font = '15px -apple-system, sans-serif';
      ctx.fillText(opts.hint || 'Press P, Escape, or Click to resume  ·  R to restart', w / 2, h / 2 + 24);
      ctx.restore();
    },
    endScreen(ctx, w, h, opts = {}) {
      const p = opts.palette || {};
      ctx.save();
      ctx.fillStyle = 'rgba(2, 6, 23, 0.82)';
      ctx.fillRect(0, 0, w, h);
      ctx.textAlign = 'center';
      ctx.fillStyle = opts.won ? (p.success || '#10b981') : (p.danger || '#f43f5e');
      ctx.font = '900 44px -apple-system, sans-serif';
      ctx.fillText(opts.title || (opts.won ? 'VICTORY!' : 'GAME OVER'), w / 2, h * 0.36);
      ctx.fillStyle = '#f8fafc';
      ctx.font = 'bold 21px -apple-system, sans-serif';
      ctx.fillText('SCORE: ' + (opts.score || 0) + '   ·   BEST: ' + (opts.best || 0), w / 2, h * 0.48);
      if (opts.isNewBest) {
        ctx.fillStyle = '#facc15';
        ctx.font = 'bold 16px -apple-system, sans-serif';
        ctx.fillText('NEW HIGH SCORE!', w / 2, h * 0.56);
      }
      ctx.fillStyle = p.accent || '#f59e0b';
      ctx.font = 'bold 17px -apple-system, sans-serif';
      ctx.fillText('PRESS SPACE, R, OR TAP TO PLAY AGAIN', w / 2, h * 0.68);
      ctx.restore();
    }
  };

  function hasInteractiveDomMenu() {
    if (!document.querySelectorAll) return false;
    const btns = document.querySelectorAll('button');
    for (let i = 0; i < btns.length; i++) {
      const b = btns[i];
      if (!b || (b.className && String(b.className).indexOf('eg-tbtn') !== -1)) continue;
      const sig = ((b.id || '') + ' ' + (b.className || '') + ' ' + (b.textContent || '')).toLowerCase();
      if (/(play|start|begin|launch|level|menu|settings|how)/.test(sig)) return true;
    }
    return false;
  }

  // Managed Game Lifecycle Shell
  function create(config = {}) {
    const W = config.width || 800;
    const H = config.height || 600;
    const palette = config.palette || {};
    const hsKey = config.highScoreKey || ('8gen_hs_' + String(config.title || 'game').toLowerCase().replace(/[^a-z0-9]+/g, '_').slice(0, 32));
    const FIXED = 1 / 60;
    let lastTs = 0, accumulator = 0, rafId = 0, isNewBest = false, endLock = 0, booted = false;

    const customScreens = config.customScreens === undefined ? hasInteractiveDomMenu() : Boolean(config.customScreens);

    const game = {
      width: W, height: H, w: W, h: H, canvas: null, ctx: null, palette,
      input, sfx, fx, camera, gfx, phys, ui, rng, storage,
      state: (config.startInPlaying || customScreens) ? 'PLAYING' : 'MENU',
      score: 0, best: storage.getNum(hsKey, 0), wave: 1, level: 1, lives: config.lives || 3, time: 0,
      setState(next) { game.state = next; },
      start() { game.state = 'PLAYING'; input.consumeTransition(); },
      addScore(pts) {
        game.score += pts;
        if (game.score > game.best) {
          game.best = game.score;
          isNewBest = true;
          storage.set(hsKey, game.best);
        }
      },
      reset() {
        game.score = 0; game.time = 0; game.wave = 1; game.level = 1; game.lives = config.lives || 3;
        isNewBest = false; endLock = 0.2;
        fx.clear();
        camera.reset(W, H, config.worldW || W, config.worldH || H);
        game.state = 'PLAYING';
        input.consumeTransition();
        if (config.init) config.init(game);
      },
      win() {
        if (game.state === 'WON') return;
        game.state = 'WON'; endLock = 0.35; sfx.win();
      },
      gameOver() {
        if (game.state === 'GAMEOVER') return;
        game.state = 'GAMEOVER'; endLock = 0.35; sfx.gameover();
      },
      pause() { if (game.state === 'PLAYING') game.state = 'PAUSED'; },
      resume() { if (game.state === 'PAUSED') game.state = 'PLAYING'; },
      stop() { if (rafId) global.cancelAnimationFrame(rafId); }
    };

    function boot() {
      if (booted) return;
      booted = true;
      let canvas = document.getElementById(config.canvasId || 'gameCanvas') || document.querySelector('canvas');
      if (!canvas && document.body && document.createElement) {
        let shell = document.getElementById('eg-shell') || document.getElementById('shell');
        if (!shell) {
          shell = document.createElement('div');
          shell.id = 'eg-shell';
          document.body.appendChild(shell);
        }
        canvas = document.createElement('canvas');
        canvas.id = config.canvasId || 'gameCanvas';
        shell.appendChild(canvas);
      }
      if (canvas) {
        canvas.width = W;
        canvas.height = H;
        input.bindCanvas(canvas);
      }
      input.mountTouch(config.touchMode || 'none');
      game.canvas = canvas;
      game.ctx = canvas ? canvas.getContext('2d') : null;
      camera.reset(W, H, config.worldW || W, config.worldH || H);

      if (config.init) config.init(game);

      global.addEventListener('keydown', (e) => {
        if (e.key === 'p' || e.key === 'P' || e.key === 'Escape') {
          if (game.state === 'PLAYING') game.pause();
          else if (game.state === 'PAUSED') game.resume();
        } else if (!customScreens && (e.key === 'r' || e.key === 'R')) {
          game.reset();
        } else if (e.key === 'm' || e.key === 'M') {
          sfx.toggleMute();
        }
      });
      if (document.addEventListener) {
        document.addEventListener('visibilitychange', () => {
          if (document.hidden && game.state === 'PLAYING') game.pause();
        });
      }
      global.addEventListener('blur', () => { if (game.state === 'PLAYING') game.pause(); });
      if (canvas && !customScreens) {
        canvas.addEventListener('pointerdown', () => {
          if (game.state === 'PAUSED') { game.resume(); input.consumeTransition(); }
          else if (game.state === 'MENU' || ((game.state === 'GAMEOVER' || game.state === 'WON') && endLock <= 0)) {
            game.reset();
          }
        });
      }

      rafId = global.requestAnimationFrame(loop);
    }

    function step(dt) {
      if (endLock > 0) endLock -= dt;
      if (!customScreens) {
        if (game.state === 'MENU') {
          if (input.justAction()) game.reset();
          input.endTick();
          return;
        }
        if (game.state === 'PAUSED') {
          if (input.justAction()) { game.resume(); input.consumeTransition(); }
          input.endTick();
          return;
        }
        if (game.state === 'GAMEOVER' || game.state === 'WON') {
          fx.update(dt);
          if (endLock <= 0 && input.justAction()) game.reset();
          input.endTick();
          return;
        }
      } else if (game.state === 'PAUSED') {
        if (config.update) config.update(0, game);
        fx.update(dt);
        input.endTick();
        return;
      }

      if (fx.hitstopTimer > 0) {
        fx.hitstopTimer -= dt;
        fx.update(dt);
        input.endTick();
        return;
      }
      let simDt = dt;
      if (fx.slowMoTimer > 0) {
        fx.slowMoTimer -= dt;
        simDt = dt * fx.slowMoFactor;
        if (fx.slowMoTimer <= 0) fx.slowMoFactor = 1;
      }
      game.time += simDt;
      if (config.update) config.update(simDt, game);
      camera.update(dt);
      fx.update(dt);
      input.endTick();
    }

    function render() {
      const ctx = game.ctx;
      if (!ctx) return;
      ctx.clearRect(0, 0, W, H);
      if (config.draw) config.draw(ctx, game);
      fx.drawOverlay(ctx, W, H);
      if (!customScreens) {
        if (game.state === 'MENU') {
          ui.titleScreen(ctx, W, H, {
            title: config.title || 'Arcade Game',
            subtitle: config.subtitle || '',
            controls: config.controlsHint || 'WASD / Arrows move · Space / Click action · P pause · R restart',
            palette
          });
        } else if (game.state === 'PAUSED') {
          ui.pauseScreen(ctx, W, H, { palette });
        } else if (game.state === 'GAMEOVER' || game.state === 'WON') {
          ui.endScreen(ctx, W, H, {
            won: game.state === 'WON',
            score: game.score, best: game.best, isNewBest, palette
          });
        }
      }
    }

    function loop(ts) {
      if (!lastTs) lastTs = ts;
      let frame = (ts - lastTs) / 1000;
      lastTs = ts;
      if (frame < 0) frame = 0;
      if (frame > 0.05) frame = 0.05;
      accumulator += frame;
      let steps = 0;
      while (accumulator >= FIXED && steps < 5) {
        step(FIXED);
        accumulator -= FIXED;
        steps++;
      }
      render();
      rafId = global.requestAnimationFrame(loop);
    }

    if (!document.body && document.readyState === 'loading' && document.addEventListener) {
      document.addEventListener('DOMContentLoaded', boot);
    } else {
      boot();
    }
    return game;
  }

  const EG = {
    VERSION: '2.0.0',
    storage, rng, createRng, phys, sfx, fx, ParticleFX, camera, gfx, input, ui, create, start: create
  };
  global.EG = EG;
  global.Sound = global.Sound || sfx;
  global.ParticleSystem = global.ParticleSystem || ParticleFX;
  global.Input = global.Input || input;
  global.__EG_RUNTIME__ = true;
})(window);
/* 8GEN:RUNTIME:END */
""".strip()
