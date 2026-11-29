"""Arcade, puzzle, strategy, rhythm, physics, and fighting synthesizers on EightGenRuntime."""

from __future__ import annotations

import json

from eightgen.core.engine.blueprint import GameBlueprint
from eightgen.core.engine.synthesizers_action import wrap_eg_document


def _js_str(val: str) -> str:
    return json.dumps(str(val)).replace("</", "<\\/")


def synth_snake(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  const COLS = 20, ROWS = 20, CELL = 26;
  const OX = Math.floor((W - COLS * CELL) / 2), OY = Math.floor((H - ROWS * CELL + 34) / 2);
  let snake, prevSnake, dir, queue, food, gold, stepT, stepDur, eaten;

  function queueDir(nx, ny) {{
    const last = queue.length ? queue[queue.length - 1] : dir;
    if ((last.x === -nx && last.y === -ny) || (last.x === nx && last.y === ny)) return;
    if (queue.length < 2) queue.push({{ x: nx, y: ny }});
  }}

  function freeCell() {{
    const free = [];
    for (let x = 0; x < COLS; x++) for (let y = 0; y < ROWS; y++) {{
      if (!snake.some(s => s.x === x && s.y === y)) free.push({{ x, y }});
    }}
    return EG.rng.pick(free);
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'Eat fruit to grow · Golden orbs slow time & award +50',
    controlsHint: 'Arrows / WASD / Swipe steer · P pause · R restart',
    width: W, height: H, palette: P, touchMode: 'dpad',
    init(g) {{
      snake = [{{ x: 10, y: 10 }}, {{ x: 9, y: 10 }}, {{ x: 8, y: 10 }}];
      prevSnake = snake.map(s => ({{ ...s }}));
      dir = {{ x: 1, y: 0 }}; queue = []; eaten = 0; stepT = 0; stepDur = 0.12;
      food = freeCell(); gold = null;
    }},
    update(dt, g) {{
      if (EG.input.wasPressed('ArrowUp') || EG.input.wasPressed('KeyW') || EG.input.wasPressed('up')) queueDir(0, -1);
      if (EG.input.wasPressed('ArrowDown') || EG.input.wasPressed('KeyS') || EG.input.wasPressed('down')) queueDir(0, 1);
      if (EG.input.wasPressed('ArrowLeft') || EG.input.wasPressed('KeyA') || EG.input.wasPressed('left')) queueDir(-1, 0);
      if (EG.input.wasPressed('ArrowRight') || EG.input.wasPressed('KeyD') || EG.input.wasPressed('right')) queueDir(1, 0);
      const sw = EG.input.swipe();
      if (sw === 'up') queueDir(0, -1);
      if (sw === 'down') queueDir(0, 1);
      if (sw === 'left') queueDir(-1, 0);
      if (sw === 'right') queueDir(1, 0);

      stepT += dt;
      while (stepT >= stepDur) {{
        stepT -= stepDur;
        prevSnake = snake.map(s => ({{ ...s }}));
        if (queue.length) dir = queue.shift();
        const head = {{ x: snake[0].x + dir.x, y: snake[0].y + dir.y }};
        const eatNormal = food && head.x === food.x && head.y === food.y;
        const eatGold = gold && head.x === gold.x && head.y === gold.y;
        const body = (eatNormal || eatGold) ? snake : snake.slice(0, -1);
        if (head.x < 0 || head.x >= COLS || head.y < 0 || head.y >= ROWS || body.some(s => s.x === head.x && s.y === head.y)) {{
          EG.sfx.hurt(); EG.camera.shake(8);
          EG.fx.burst(OX + snake[0].x * CELL + CELL / 2, OY + snake[0].y * CELL + CELL / 2, P.danger, 18, 180);
          g.gameOver(); return;
        }}
        snake.unshift(head);
        if (eatNormal) {{
          eaten++; g.addScore(10); stepDur = Math.max(0.065, 0.12 - eaten * 0.0025);
          EG.sfx.combo(eaten % 8);
          EG.fx.burst(OX + head.x * CELL + CELL / 2, OY + head.y * CELL + CELL / 2, P.danger, 12, 140);
          EG.fx.text('+10', OX + head.x * CELL + CELL / 2, OY + head.y * CELL, P.accent);
          food = freeCell();
          if (!food) {{ g.win(); return; }}
          if (eaten % 5 === 0) gold = freeCell();
        }} else if (eatGold) {{
          g.addScore(50); gold = null; stepDur = Math.min(0.12, stepDur + 0.015);
          EG.sfx.powerup();
          EG.fx.burst(OX + head.x * CELL + CELL / 2, OY + head.y * CELL + CELL / 2, P.accent, 18, 180);
          EG.fx.text('+50 SLOW!', OX + head.x * CELL + CELL / 2, OY + head.y * CELL, P.accent);
        }} else {{
          snake.pop();
        }}
      }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      ctx.fillStyle = P.bg2; ctx.fillRect(OX, OY, COLS * CELL, ROWS * CELL);
      ctx.strokeStyle = 'rgba(148,163,184,0.1)'; ctx.lineWidth = 1;
      for (let i = 0; i <= COLS; i++) {{
        ctx.beginPath(); ctx.moveTo(OX + i * CELL, OY); ctx.lineTo(OX + i * CELL, OY + ROWS * CELL); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(OX, OY + i * CELL); ctx.lineTo(OX + COLS * CELL, OY + i * CELL); ctx.stroke();
      }}
      ctx.strokeStyle = P.primary; ctx.lineWidth = 2; ctx.strokeRect(OX, OY, COLS * CELL, ROWS * CELL);

      if (food) {{
        const fx = OX + food.x * CELL + CELL / 2, fy = OY + food.y * CELL + CELL / 2;
        ctx.fillStyle = P.danger; ctx.beginPath(); ctx.arc(fx, fy, CELL * 0.34, 0, Math.PI * 2); ctx.fill();
      }}
      if (gold) {{
        const gx = OX + gold.x * CELL + CELL / 2, gy = OY + gold.y * CELL + CELL / 2;
        ctx.fillStyle = P.accent; ctx.beginPath(); ctx.arc(gx, gy, CELL * 0.38, 0, Math.PI * 2); ctx.fill();
      }}

      const alpha = EG.phys.clamp(stepT / stepDur, 0, 1);
      for (let i = snake.length - 1; i >= 0; i--) {{
        const cur = snake[i], prv = prevSnake[i] || cur;
        const ix = EG.phys.lerp(prv.x, cur.x, alpha), iy = EG.phys.lerp(prv.y, cur.y, alpha);
        ctx.fillStyle = i === 0 ? P.primary : P.success;
        ctx.fillRect(OX + ix * CELL + 2, OY + iy * CELL + 2, CELL - 4, CELL - 4);
      }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'LEN', value: snake.length, color: P.success }},
        {{ label: 'BEST', value: g.best, color: P.accent }}
      ], P);
    }}
  }});
    """)


def synth_breakout(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  let paddle, balls, bricks, powerups, combo, launchLock;

  function buildBricks(wave) {{
    const rows = Math.min(7, 4 + wave), cols = 10, bw = 68, bh = 22, gap = 6;
    const startX = (W - (cols * bw + (cols - 1) * gap)) / 2;
    const colsPalette = [P.danger, P.secondary, P.accent, P.primary, P.success, P.secondary, P.primary];
    bricks = [];
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {{
      const hp = r === 0 && wave >= 2 ? 2 : 1;
      bricks.push({{ x: startX + c * (bw + gap), y: 74 + r * (bh + gap), w: bw, h: bh, hp, maxHp: hp, color: colsPalette[r % colsPalette.length], alive: true }});
    }}
  }}

  function spawnBall(stuck) {{
    balls.push({{ x: paddle.x + paddle.w / 2, y: paddle.y - 10, vx: 210 * (Math.random() < 0.5 ? 1 : -1), vy: -340, r: 8, stuck }});
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'Break all bricks · Catch Multiball & Wide Paddle powerups',
    controlsHint: 'A/D or Mouse/Drag move · Space/Click launch · P pause',
    width: W, height: H, palette: P, touchMode: 'paddle',
    init(g) {{
      paddle = {{ x: W / 2 - 55, y: H - 44, w: 110, h: 14, vx: 0, wideT: 0 }};
      balls = []; powerups = []; combo = 0; launchLock = 0.15;
      buildBricks(g.wave);
      spawnBall(true);
    }},
    update(dt, g) {{
      if (launchLock > 0) launchLock -= dt;
      if (paddle.wideT > 0) {{ paddle.wideT -= dt; if (paddle.wideT <= 0) paddle.w = 110; }}
      const dir = (EG.input.isRight() ? 1 : 0) - (EG.input.isLeft() ? 1 : 0);
      const oldX = paddle.x;
      paddle.x += dir * 640 * dt;
      const ptr = EG.input.pointer();
      if (ptr.isDown) paddle.x = ptr.x - paddle.w / 2;
      paddle.x = EG.phys.clamp(paddle.x, 12, W - paddle.w - 12);
      paddle.vx = (paddle.x - oldX) / dt;

      if (launchLock <= 0 && EG.input.isAction()) {{
        for (const b of balls) {{
          if (b.stuck) {{ b.stuck = false; EG.sfx.bounce(); }}
        }}
      }}

      for (let i = balls.length - 1; i >= 0; i--) {{
        const b = balls[i];
        if (b.stuck) {{ b.x = paddle.x + paddle.w / 2; b.y = paddle.y - b.r - 2; continue; }}
        const sub = 3, sdt = dt / sub;
        for (let s = 0; s < sub; s++) {{
          b.x += b.vx * sdt; b.y += b.vy * sdt;
          if (b.x - b.r < 0) {{ b.x = b.r; b.vx = Math.abs(b.vx); EG.sfx.click(); }}
          if (b.x + b.r > W) {{ b.x = W - b.r; b.vx = -Math.abs(b.vx); EG.sfx.click(); }}
          if (b.y - b.r < 50) {{ b.y = 50 + b.r; b.vy = Math.abs(b.vy); EG.sfx.click(); }}

          if (b.vy > 0 && EG.phys.circleRect(b.x, b.y, b.r, paddle)) {{
            b.y = paddle.y - b.r;
            const hit = EG.phys.clamp(((b.x - (paddle.x + paddle.w / 2)) / (paddle.w / 2)), -1, 1);
            const spd = Math.min(620, Math.hypot(b.vx, b.vy) * 1.03);
            const ang = hit * (Math.PI / 3);
            b.vx = Math.sin(ang) * spd + paddle.vx * 0.14;
            b.vy = -Math.abs(Math.cos(ang) * spd);
            if (Math.abs(b.vy) < 150) b.vy = -180;
            combo = 0; EG.sfx.bounce(); EG.fx.burst(b.x, paddle.y, P.primary, 6, 90);
          }}

          for (const br of bricks) {{
            if (!br.alive) continue;
            if (EG.phys.circleRect(b.x, b.y, b.r, br)) {{
              const overlapX = Math.min(b.x + b.r - br.x, br.x + br.w - (b.x - b.r));
              const overlapY = Math.min(b.y + b.r - br.y, br.y + br.h - (b.y - b.r));
              if (overlapX < overlapY) b.vx *= -1; else b.vy *= -1;
              br.hp--;
              if (br.hp <= 0) {{
                br.alive = false; combo++;
                const pts = 20 + combo * 5; g.addScore(pts);
                EG.sfx.combo(combo % 8); EG.fx.burst(br.x + br.w / 2, br.y + br.h / 2, br.color, 12, 160);
                EG.fx.text('+' + pts, br.x + br.w / 2, br.y, br.color);
                if (Math.random() < 0.16) powerups.push({{ x: br.x + br.w / 2, y: br.y + br.h / 2, kind: Math.random() < 0.5 ? 'multi' : 'wide' }});
              }} else {{
                EG.sfx.hit();
              }}
              break;
            }}
          }}
        }}
        if (b.y > H + 24) balls.splice(i, 1);
      }}

      for (let i = powerups.length - 1; i >= 0; i--) {{
        const p = powerups[i];
        p.y += 150 * dt;
        if (EG.phys.circleRect(p.x, p.y, 12, paddle)) {{
          EG.sfx.powerup();
          if (p.kind === 'wide') {{ paddle.w = 160; paddle.wideT = 10; EG.fx.text('WIDE!', p.x, p.y, P.success); }}
          else if (balls.length < 4 && balls[0]) {{
            balls.push({{ x: balls[0].x, y: balls[0].y, vx: -balls[0].vx, vy: balls[0].vy, r: 8, stuck: false }});
            EG.fx.text('MULTIBALL!', p.x, p.y, P.accent);
          }}
          powerups.splice(i, 1);
        }} else if (p.y > H + 20) powerups.splice(i, 1);
      }}

      if (balls.length === 0) {{
        g.lives--; EG.sfx.hurt(); EG.camera.shake(8);
        if (g.lives <= 0) {{ g.gameOver(); return; }}
        launchLock = 0.2; spawnBall(true);
      }}
      if (bricks.every(br => !br.alive)) {{
        g.wave++; EG.sfx.powerup(); buildBricks(g.wave); balls = []; spawnBall(true);
      }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      for (const br of bricks) {{
        if (!br.alive) continue;
        ctx.fillStyle = br.color; ctx.fillRect(br.x, br.y, br.w, br.h);
        if (br.hp > 1) {{ ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 2; ctx.strokeRect(br.x + 1, br.y + 1, br.w - 2, br.h - 2); }}
      }}
      for (const p of powerups) {{
        ctx.fillStyle = p.kind === 'wide' ? P.success : P.accent;
        ctx.beginPath(); ctx.arc(p.x, p.y, 11, 0, Math.PI * 2); ctx.fill();
      }}
      ctx.fillStyle = P.primary; ctx.fillRect(paddle.x, paddle.y, paddle.w, paddle.h);
      ctx.fillStyle = P.text;
      for (const b of balls) {{ ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2); ctx.fill(); }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'WAVE', value: g.wave, color: P.primary }},
        {{ label: 'LIVES', value: '●'.repeat(Math.max(0, g.lives)), color: P.danger }},
        {{ label: 'BEST', value: g.best, color: P.accent }}
      ], P);
    }}
  }});
    """)


def synth_pong(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  let p1, p2, ball, serveT, rally;

  function serve(dir) {{
    ball = {{ x: W / 2, y: H / 2, vx: dir * 360, vy: EG.rng.range(-180, 180), r: 9 }};
    serveT = 0.4; rally = 0;
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'First to 7 points wins · Hit with paddle velocity for spin',
    controlsHint: 'W/S or Up/Down or Drag move · P pause · R restart',
    width: W, height: H, palette: P, touchMode: 'paddle',
    init(g) {{
      p1 = {{ x: 24, y: H / 2 - 46, w: 14, h: 92, vy: 0, score: 0 }};
      p2 = {{ x: W - 38, y: H / 2 - 46, w: 14, h: 92, score: 0 }};
      serve(1);
    }},
    update(dt, g) {{
      const move = (EG.input.isDownDir() ? 1 : 0) - (EG.input.isUp() ? 1 : 0);
      const oldY = p1.y;
      p1.y += move * 490 * dt;
      const ptr = EG.input.pointer();
      if (ptr.isDown) p1.y = ptr.y - p1.h / 2;
      p1.y = EG.phys.clamp(p1.y, 52, H - p1.h - 12);
      p1.vy = (p1.y - oldY) / dt;

      const aiTarget = ball.y - p2.h / 2;
      p2.y = EG.phys.approach(p2.y, aiTarget, 330 * dt);
      p2.y = EG.phys.clamp(p2.y, 52, H - p2.h - 12);

      if (serveT > 0) {{ serveT -= dt; return; }}
      ball.x += ball.vx * dt; ball.y += ball.vy * dt;
      EG.fx.trail(ball.x, ball.y, P.accent, 3, 0.16);

      if (ball.y - ball.r < 50) {{ ball.y = 50 + ball.r; ball.vy = Math.abs(ball.vy); EG.sfx.click(); }}
      if (ball.y + ball.r > H - 8) {{ ball.y = H - 8 - ball.r; ball.vy = -Math.abs(ball.vy); EG.sfx.click(); }}

      if (ball.vx < 0 && EG.phys.circleRect(ball.x, ball.y, ball.r, p1)) {{
        ball.x = p1.x + p1.w + ball.r;
        const off = EG.phys.clamp((ball.y - (p1.y + p1.h / 2)) / (p1.h / 2), -1, 1);
        const spd = Math.min(760, Math.hypot(ball.vx, ball.vy) + 26);
        const ang = off * 0.95;
        ball.vx = Math.max(200, Math.cos(ang) * spd);
        ball.vy = Math.sin(ang) * spd + p1.vy * 0.15;
        rally++; g.addScore(10); EG.sfx.combo(rally % 8); EG.fx.burst(ball.x, ball.y, P.primary, 8, 120);
      }}
      if (ball.vx > 0 && EG.phys.circleRect(ball.x, ball.y, ball.r, p2)) {{
        ball.x = p2.x - ball.r;
        const off = EG.phys.clamp((ball.y - (p2.y + p2.h / 2)) / (p2.h / 2), -1, 1);
        const spd = Math.min(760, Math.hypot(ball.vx, ball.vy) + 22);
        const ang = off * 0.95;
        ball.vx = -Math.max(200, Math.cos(ang) * spd);
        ball.vy = Math.sin(ang) * spd;
        rally++; EG.sfx.bounce(); EG.fx.burst(ball.x, ball.y, P.danger, 8, 120);
      }}

      if (ball.x < -16) {{
        p2.score++; EG.sfx.hurt(); EG.camera.shake(6);
        if (p2.score >= 7) g.gameOver(); else serve(1);
      }} else if (ball.x > W + 16) {{
        p1.score++; g.addScore(100); EG.sfx.pickup(); EG.camera.shake(6);
        if (p1.score >= 7) g.win(); else serve(-1);
      }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      ctx.strokeStyle = 'rgba(148,163,184,0.25)'; ctx.lineWidth = 3; ctx.setLineDash([12, 12]);
      ctx.beginPath(); ctx.moveTo(W / 2, 50); ctx.lineTo(W / 2, H); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = P.primary; ctx.fillRect(p1.x, p1.y, p1.w, p1.h);
      ctx.fillStyle = P.danger; ctx.fillRect(p2.x, p2.y, p2.w, p2.h);
      ctx.fillStyle = P.text; ctx.beginPath(); ctx.arc(ball.x, ball.y, ball.r, 0, Math.PI * 2); ctx.fill();
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'YOU', value: p1.score, color: P.primary }},
        {{ label: 'RALLY', value: rally, color: P.accent }},
        {{ label: 'CPU', value: p2.score, color: P.danger }},
        {{ label: 'SCORE', value: g.score, color: P.text }}
      ], P);
    }}
  }});
    """)


def synth_tetris(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  const COLS = 10, ROWS = 20, SZ = 26, BX = 80, BY = 72;
  const SHAPES = {{
    I: [[1,1,1,1]], O: [[1,1],[1,1]], T: [[0,1,0],[1,1,1]],
    S: [[0,1,1],[1,1,0]], Z: [[1,1,0],[0,1,1]], J: [[1,0,0],[1,1,1]], L: [[0,0,1],[1,1,1]]
  }};
  const COLORS = {{ I: P.primary, O: P.accent, T: P.secondary, S: P.success, Z: P.danger, J: '#60a5fa', L: '#fb923c' }};
  let board, bagNext, queue, cur, hold, canHold, dropT, lockT, lines, dasT, dasDir;

  function makePiece(kind) {{
    const m = SHAPES[kind].map(r => r.slice());
    return {{ kind, m, x: Math.floor((COLS - m[0].length) / 2), y: 0, color: COLORS[kind] }};
  }}
  function collide(p, dx, dy, mat) {{
    const m = mat || p.m;
    for (let r = 0; r < m.length; r++) for (let c = 0; c < m[r].length; c++) {{
      if (!m[r][c]) continue;
      const nx = p.x + c + dx, ny = p.y + r + dy;
      if (nx < 0 || nx >= COLS || ny >= ROWS) return true;
      if (ny >= 0 && board[ny][nx]) return true;
    }}
    return false;
  }}
  function rotateMat(m) {{
    const h = m.length, w = m[0].length;
    const out = Array.from({{ length: w }}, () => Array(h).fill(0));
    for (let r = 0; r < h; r++) for (let c = 0; c < w; c++) out[c][h - 1 - r] = m[r][c];
    return out;
  }}

  EG.create({{
    title: {js_t},
    subtitle: '7-Bag · Ghost Piece · Hold · Wall Kicks',
    controlsHint: 'Left/Right move · Up rotate · Down soft drop · Space hard drop · C hold',
    width: W, height: H, palette: P, touchMode: 'dpad',
    init(g) {{
      board = Array.from({{ length: ROWS }}, () => Array(COLS).fill(null));
      bagNext = EG.rng.bag(['I','O','T','S','Z','J','L']);
      queue = [bagNext(), bagNext(), bagNext()];
      cur = makePiece(bagNext());
      hold = null; canHold = true; dropT = 0; lockT = 0; lines = 0; dasT = 0; dasDir = 0;
    }},
    update(dt, g) {{
      function spawnNext() {{
        cur = makePiece(queue.shift());
        queue.push(bagNext());
        canHold = true; lockT = 0;
        if (collide(cur, 0, 0)) {{ EG.sfx.gameover(); g.gameOver(); }}
      }}
      function lockPiece() {{
        for (let r = 0; r < cur.m.length; r++) for (let c = 0; c < cur.m[r].length; c++) {{
          if (cur.m[r][c] && cur.y + r >= 0) board[cur.y + r][cur.x + c] = cur.color;
        }}
        let cleared = 0;
        for (let r = ROWS - 1; r >= 0; r--) {{
          if (board[r].every(Boolean)) {{
            board.splice(r, 1); board.unshift(Array(COLS).fill(null)); cleared++; r++;
          }}
        }}
        if (cleared > 0) {{
          lines += cleared; g.level = 1 + Math.floor(lines / 10);
          g.addScore([0, 100, 300, 500, 800][cleared] * g.level);
          EG.sfx.combo(cleared + 1); EG.camera.shake(cleared >= 4 ? 7 : 3);
        }} else EG.sfx.click();
        spawnNext();
      }}

      const moveDir = (EG.input.isRight() ? 1 : 0) - (EG.input.isLeft() ? 1 : 0);
      if (EG.input.wasPressed('ArrowLeft') || EG.input.wasPressed('KeyA') || EG.input.wasPressed('left')) {{
        if (!collide(cur, -1, 0)) {{ cur.x--; lockT = 0; }}
        dasDir = -1; dasT = 0;
      }} else if (EG.input.wasPressed('ArrowRight') || EG.input.wasPressed('KeyD') || EG.input.wasPressed('right')) {{
        if (!collide(cur, 1, 0)) {{ cur.x++; lockT = 0; }}
        dasDir = 1; dasT = 0;
      }} else if (moveDir !== 0 && moveDir === dasDir) {{
        dasT += dt;
        if (dasT > 0.17) {{ dasT -= 0.045; if (!collide(cur, moveDir, 0)) {{ cur.x += moveDir; lockT = 0; }} }}
      }} else {{ dasDir = 0; dasT = 0; }}

      if (EG.input.wasPressed('ArrowUp') || EG.input.wasPressed('KeyW') || EG.input.wasPressed('KeyX') || EG.input.wasPressed('up')) {{
        const rot = rotateMat(cur.m);
        for (const dx of [0, -1, 1, -2, 2]) {{
          if (!collide(cur, dx, 0, rot)) {{ cur.m = rot; cur.x += dx; lockT = 0; EG.sfx.click(); break; }}
        }}
      }}
      if ((EG.input.wasPressed('KeyC') || EG.input.wasPressed('ShiftLeft')) && canHold) {{
        const k = cur.kind;
        cur = makePiece(hold || queue.shift());
        if (!hold) queue.push(bagNext());
        hold = k; canHold = false;
      }}
      if (EG.input.wasPressed('Space') || EG.input.wasPressed(' ') || EG.input.wasPressed('action')) {{
        while (!collide(cur, 0, 1)) {{ cur.y++; g.addScore(2); }}
        lockPiece(); return;
      }}

      const grav = EG.input.isDownDir() ? 0.05 : Math.max(0.1, 0.72 - (g.level - 1) * 0.06);
      dropT += dt;
      if (dropT >= grav) {{
        dropT = 0;
        if (!collide(cur, 0, 1)) {{ cur.y++; lockT = 0; }}
      }}
      if (collide(cur, 0, 1)) {{
        lockT += dt;
        if (lockT >= 0.45) lockPiece();
      }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      ctx.fillStyle = P.bg2; ctx.fillRect(BX, BY, COLS * SZ, ROWS * SZ);
      ctx.strokeStyle = P.primary; ctx.lineWidth = 2; ctx.strokeRect(BX, BY, COLS * SZ, ROWS * SZ);

      for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {{
        if (board[r][c]) {{
          ctx.fillStyle = board[r][c]; ctx.fillRect(BX + c * SZ + 1, BY + r * SZ + 1, SZ - 2, SZ - 2);
        }}
      }}
      if (cur) {{
        let gy = cur.y;
        while (!collide({{ ...cur, y: gy }}, 0, 1)) gy++;
        ctx.globalAlpha = 0.25; ctx.fillStyle = cur.color;
        for (let r = 0; r < cur.m.length; r++) for (let c = 0; c < cur.m[r].length; c++) {{
          if (cur.m[r][c]) ctx.fillRect(BX + (cur.x + c) * SZ + 1, BY + (gy + r) * SZ + 1, SZ - 2, SZ - 2);
        }}
        ctx.globalAlpha = 1;
        for (let r = 0; r < cur.m.length; r++) for (let c = 0; c < cur.m[r].length; c++) {{
          if (cur.m[r][c]) ctx.fillRect(BX + (cur.x + c) * SZ + 1, BY + (cur.y + r) * SZ + 1, SZ - 2, SZ - 2);
        }}
      }}
      ctx.fillStyle = P.muted; ctx.font = 'bold 13px sans-serif'; ctx.textAlign = 'left';
      ctx.fillText('NEXT', BX + COLS * SZ + 20, BY + 16);
      queue.forEach((k, idx) => {{
        const m = SHAPES[k]; ctx.fillStyle = COLORS[k];
        m.forEach((row, r) => row.forEach((v, c) => {{ if (v) ctx.fillRect(BX + COLS * SZ + 20 + c * 14, BY + 30 + idx * 54 + r * 14, 12, 12); }}));
      }});
      ctx.fillStyle = P.muted; ctx.fillText('HOLD: ' + (hold || '-'), BX + COLS * SZ + 20, BY + 220);
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'LINES', value: lines, color: P.primary }},
        {{ label: 'LVL', value: g.level, color: P.accent }}
      ], P);
    }}
  }});
    """)


def synth_puzzle(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  const N = 8, SZ = 58, OX = Math.floor((W - N * SZ) / 2), OY = 82;
  const GEM_COLORS = [P.primary, P.danger, P.accent, P.success, P.secondary, '#c084fc'];
  let grid, sel, moves, lockT, cascadeCombo;

  function findMatches() {{
    const matched = new Set();
    for (let r = 0; r < N; r++) for (let c = 0; c < N - 2; c++) {{
      const k = grid[r][c];
      if (k >= 0 && k === grid[r][c + 1] && k === grid[r][c + 2]) {{
        matched.add(r + ',' + c); matched.add(r + ',' + (c + 1)); matched.add(r + ',' + (c + 2));
      }}
    }}
    for (let c = 0; c < N; c++) for (let r = 0; r < N - 2; r++) {{
      const k = grid[r][c];
      if (k >= 0 && k === grid[r + 1][c] && k === grid[r + 2][c]) {{
        matched.add(r + ',' + c); matched.add((r + 1) + ',' + c); matched.add((r + 2) + ',' + c);
      }}
    }}
    return matched;
  }}

  function hasValidMove() {{
    for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) {{
      if (c + 1 < N) {{
        const t = grid[r][c]; grid[r][c] = grid[r][c + 1]; grid[r][c + 1] = t;
        const ok = findMatches().size > 0;
        grid[r][c + 1] = grid[r][c]; grid[r][c] = t;
        if (ok) return true;
      }}
      if (r + 1 < N) {{
        const t = grid[r][c]; grid[r][c] = grid[r + 1][c]; grid[r + 1][c] = t;
        const ok = findMatches().size > 0;
        grid[r + 1][c] = grid[r][c]; grid[r][c] = t;
        if (ok) return true;
      }}
    }}
    return false;
  }}

  function buildCleanBoard() {{
    grid = Array.from({{ length: N }}, () => Array(N).fill(0));
    for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) {{
      let k = EG.rng.int(0, 5);
      for (let tries = 0; tries < 6; tries++) {{
        const hMatch = c >= 2 && grid[r][c - 1] === k && grid[r][c - 2] === k;
        const vMatch = r >= 2 && grid[r - 1][c] === k && grid[r - 2][c] === k;
        if (!hMatch && !vMatch) break;
        k = (k + 1) % 6;
      }}
      grid[r][c] = k;
    }}
    if (!hasValidMove()) {{
      grid[0][0] = grid[0][1] = grid[1][2] = 0;
      grid[0][2] = 1;
    }}
  }}

  function refill(g) {{
    for (let c = 0; c < N; c++) {{
      let write = N - 1;
      for (let r = N - 1; r >= 0; r--) {{
        if (grid[r][c] >= 0) {{ grid[write][c] = grid[r][c]; write--; }}
      }}
      while (write >= 0) {{ grid[write][c] = EG.rng.int(0, 5); write--; }}
    }}
    const m = findMatches();
    if (m.size > 0) resolveMatches(g, m);
    else if (!hasValidMove()) {{ buildCleanBoard(); EG.fx.text('SHUFFLED!', W / 2, OY + 20, P.primary); }}
  }}

  function resolveMatches(g, m) {{
    cascadeCombo++;
    for (const key of m) {{
      const [r, c] = key.split(',').map(Number);
      const col = GEM_COLORS[grid[r][c]] || P.accent;
      EG.fx.burst(OX + c * SZ + SZ / 2, OY + r * SZ + SZ / 2, col, 8, 130);
      grid[r][c] = -1;
    }}
    const pts = m.size * 25 * cascadeCombo;
    g.addScore(pts); EG.sfx.combo(cascadeCombo % 8);
    EG.fx.text('+' + pts + (cascadeCombo > 1 ? ' x' + cascadeCombo : ''), W / 2, OY + 20, P.accent);
    lockT = 0.16;
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'Swap adjacent gems to match 3+ · Distinct shapes + colors',
    controlsHint: 'Click/Tap two gems to swap · P pause · R restart',
    width: W, height: H, palette: P, touchMode: 'none',
    init(g) {{
      buildCleanBoard();
      sel = null; moves = 30; lockT = 0; cascadeCombo = 0;
    }},
    update(dt, g) {{
      if (lockT > 0) {{
        lockT -= dt;
        if (lockT <= 0) {{
          refill(g);
          if (lockT <= 0 && moves <= 0) g.win();
        }}
        return;
      }}
      const ptr = EG.input.pointer();
      if (ptr.justDown) {{
        const c = Math.floor((ptr.x - OX) / SZ), r = Math.floor((ptr.y - OY) / SZ);
        if (r >= 0 && r < N && c >= 0 && c < N) {{
          EG.sfx.click();
          if (!sel) sel = {{ r, c }};
          else if (Math.abs(sel.r - r) + Math.abs(sel.c - c) === 1) {{
            const tmp = grid[sel.r][sel.c]; grid[sel.r][sel.c] = grid[r][c]; grid[r][c] = tmp;
            const m = findMatches();
            if (m.size > 0) {{
              moves--; cascadeCombo = 0; resolveMatches(g, m);
            }} else {{
              grid[r][c] = grid[sel.r][sel.c]; grid[sel.r][sel.c] = tmp;
              EG.sfx.hit();
            }}
            sel = null;
          }} else {{
            sel = {{ r, c }};
          }}
        }}
      }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      ctx.fillStyle = P.bg2; ctx.fillRect(OX - 6, OY - 6, N * SZ + 12, N * SZ + 12);
      for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) {{
        const cx = OX + c * SZ + SZ / 2, cy = OY + r * SZ + SZ / 2, k = grid[r][c];
        ctx.fillStyle = P.surface; ctx.fillRect(OX + c * SZ + 3, OY + r * SZ + 3, SZ - 6, SZ - 6);
        if (sel && sel.r === r && sel.c === c) {{
          ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 3; ctx.strokeRect(OX + c * SZ + 2, OY + r * SZ + 2, SZ - 4, SZ - 4);
        }}
        if (k < 0) continue;
        ctx.fillStyle = GEM_COLORS[k];
        if (k === 0) {{ ctx.beginPath(); ctx.arc(cx, cy, 18, 0, Math.PI * 2); ctx.fill(); }}
        else if (k === 1) {{ ctx.fillRect(cx - 16, cy - 16, 32, 32); }}
        else if (k === 2) {{ ctx.beginPath(); ctx.moveTo(cx, cy - 18); ctx.lineTo(cx + 18, cy + 16); ctx.lineTo(cx - 18, cy + 16); ctx.fill(); }}
        else if (k === 3) {{ ctx.beginPath(); ctx.moveTo(cx, cy - 19); ctx.lineTo(cx + 18, cy); ctx.lineTo(cx, cy + 19); ctx.lineTo(cx - 18, cy); ctx.fill(); }}
        else if (k === 4) {{ ctx.fillRect(cx - 17, cy - 8, 34, 16); ctx.fillRect(cx - 8, cy - 17, 16, 34); }}
        else {{ ctx.beginPath(); ctx.arc(cx, cy, 17, 0, Math.PI * 2); ctx.fill(); ctx.fillStyle = P.bg2; ctx.beginPath(); ctx.arc(cx, cy, 7, 0, Math.PI * 2); ctx.fill(); }}
      }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'MOVES', value: moves, color: P.primary }},
        {{ label: 'BEST', value: g.best, color: P.accent }}
      ], P);
    }}
  }});
    """)


def synth_tower_defense(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  const PATH = [{{x:0,y:160}},{{x:240,y:160}},{{x:240,y:420}},{{x:580,y:420}},{{x:580,y:190}},{{x:880,y:190}}];
  const PADS = [{{x:150,y:250}},{{x:330,y:250}},{{x:330,y:340}},{{x:490,y:330}},{{x:490,y:230}},{{x:670,y:280}},{{x:740,y:115}}];
  let towers, creeps, shots, gold, waveLeft, spawnT, selectedType;

  const TYPES = [
    {{ name: 'Pulse', cost: 40, range: 145, rate: 0.45, dmg: 1, color: P.primary }},
    {{ name: 'Frost', cost: 55, range: 130, rate: 0.85, dmg: 1, slow: 1.5, color: P.secondary }},
    {{ name: 'Cannon', cost: 75, range: 165, rate: 1.2, dmg: 3, color: P.accent }}
  ];

  EG.create({{
    title: {js_t},
    subtitle: 'Click glowing pads to deploy towers · Defend the exit',
    controlsHint: 'Click pad build · 1/2/3 select tower · Space next wave · P pause',
    width: W, height: H, palette: P, touchMode: 'none',
    init(g) {{
      towers = []; creeps = []; shots = []; gold = 120; waveLeft = 8; spawnT = 0.5; selectedType = 0; g.lives = 10;
    }},
    update(dt, g) {{
      if (EG.input.wasPressed('Digit1') || EG.input.wasPressed('1')) selectedType = 0;
      if (EG.input.wasPressed('Digit2') || EG.input.wasPressed('2')) selectedType = 1;
      if (EG.input.wasPressed('Digit3') || EG.input.wasPressed('3')) selectedType = 2;

      const ptr = EG.input.pointer();
      if (ptr.justDown) {{
        for (const pad of PADS) {{
          if (EG.phys.dist(ptr.x, ptr.y, pad.x, pad.y) < 26) {{
            const existing = towers.find(tw => tw.x === pad.x && tw.y === pad.y);
            const spec = TYPES[selectedType];
            if (!existing && gold >= spec.cost) {{
              gold -= spec.cost;
              towers.push({{ x: pad.x, y: pad.y, ...spec, cd: 0, level: 1 }});
              EG.sfx.pickup(); EG.fx.ring(pad.x, pad.y, spec.color, spec.range * 0.4, 0.25);
            }} else if (existing && gold >= 50) {{
              gold -= 50; existing.level++; existing.dmg += 1; existing.range += 15;
              EG.sfx.powerup(); EG.fx.text('UPG!', pad.x, pad.y - 18, P.accent);
            }}
            break;
          }}
        }}
      }}

      if (waveLeft > 0) {{
        spawnT -= dt;
        if (spawnT <= 0) {{
          waveLeft--; spawnT = Math.max(0.45, 1.15 - g.wave * 0.06);
          const hp = 2 + g.wave * 2;
          creeps.push({{ x: PATH[0].x, y: PATH[0].y, wp: 1, hp, maxHp: hp, speed: 78 + g.wave * 5, slowT: 0 }});
        }}
      }} else if (creeps.length === 0) {{
        g.wave++; waveLeft = 7 + g.wave * 3; gold += 45; EG.sfx.powerup();
      }}

      for (const tw of towers) {{
        tw.cd = Math.max(0, tw.cd - dt);
        if (tw.cd <= 0) {{
          const target = creeps.find(c => EG.phys.dist(tw.x, tw.y, c.x, c.y) <= tw.range);
          if (target) {{
            tw.cd = tw.rate;
            const ang = EG.phys.angle(tw.x, tw.y, target.x, target.y);
            shots.push({{ x: tw.x, y: tw.y, vx: Math.cos(ang) * 480, vy: Math.sin(ang) * 480, dmg: tw.dmg, slow: tw.slow || 0, color: tw.color }});
            EG.sfx.laser();
          }}
        }}
      }}

      for (let i = shots.length - 1; i >= 0; i--) {{
        const s = shots[i];
        s.x += s.vx * dt; s.y += s.vy * dt;
        const hit = creeps.find(c => EG.phys.dist(s.x, s.y, c.x, c.y) < 16);
        if (hit) {{
          hit.hp -= s.dmg; if (s.slow) hit.slowT = s.slow;
          EG.fx.burst(s.x, s.y, s.color, 6, 100); shots.splice(i, 1);
        }} else if (s.x < 0 || s.x > W || s.y < 0 || s.y > H) shots.splice(i, 1);
      }}

      for (let i = creeps.length - 1; i >= 0; i--) {{
        const c = creeps[i];
        if (c.hp <= 0) {{
          gold += 14; g.addScore(35); EG.sfx.explosion(); EG.fx.burst(c.x, c.y, P.danger, 10, 150);
          creeps.splice(i, 1); continue;
        }}
        if (c.slowT > 0) c.slowT -= dt;
        const dst = PATH[c.wp];
        const spd = c.speed * (c.slowT > 0 ? 0.5 : 1);
        const d = EG.phys.dist(c.x, c.y, dst.x, dst.y);
        if (d < spd * dt + 2) {{
          c.wp++;
          if (c.wp >= PATH.length) {{
            creeps.splice(i, 1); g.lives--; EG.sfx.hurt(); EG.camera.shake(7);
            if (g.lives <= 0) {{ g.gameOver(); return; }}
          }}
        }} else {{
          const a = EG.phys.angle(c.x, c.y, dst.x, dst.y);
          c.x += Math.cos(a) * spd * dt; c.y += Math.sin(a) * spd * dt;
        }}
      }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      ctx.strokeStyle = P.surface; ctx.lineWidth = 42; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      ctx.beginPath(); PATH.forEach((pt, idx) => idx === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)); ctx.stroke();
      for (const pad of PADS) {{
        ctx.strokeStyle = 'rgba(148,163,184,0.4)'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(pad.x, pad.y, 20, 0, Math.PI * 2); ctx.stroke();
      }}
      for (const tw of towers) {{
        ctx.fillStyle = tw.color; ctx.fillRect(tw.x - 14, tw.y - 14, 28, 28);
        ctx.strokeStyle = 'rgba(255,255,255,0.08)'; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(tw.x, tw.y, tw.range, 0, Math.PI * 2); ctx.stroke();
      }}
      for (const c of creeps) {{
        ctx.fillStyle = c.slowT > 0 ? P.secondary : P.danger;
        ctx.beginPath(); ctx.arc(c.x, c.y, 12, 0, Math.PI * 2); ctx.fill();
        EG.gfx.bar(ctx, c.x - 12, c.y - 19, 24, 4, c.hp / c.maxHp, P.success);
      }}
      for (const s of shots) {{ ctx.fillStyle = s.color; ctx.beginPath(); ctx.arc(s.x, s.y, 4, 0, Math.PI * 2); ctx.fill(); }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'GOLD', value: gold, color: P.accent }},
        {{ label: 'WAVE', value: g.wave, color: P.primary }},
        {{ label: 'LIVES', value: g.lives, color: P.danger }},
        {{ label: 'TOWER', value: '[' + (selectedType + 1) + '] ' + TYPES[selectedType].name + ' $' + TYPES[selectedType].cost, color: P.secondary }}
      ], P);
    }}
  }});
    """)


def synth_rhythm(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  const LANES = 4, LW = 86, OX = Math.floor((W - LANES * LW) / 2), HIT_Y = H - 90;
  const KEYS = ['KeyD', 'KeyF', 'KeyJ', 'KeyK'];
  const LABELS = ['D', 'F', 'J', 'K'];
  const LCOLS = [P.primary, P.secondary, P.accent, P.success];
  let notes, spawnT, combo, beatIdx;

  EG.create({{
    title: {js_t},
    subtitle: 'Hit falling notes at the glowing receptor bar',
    controlsHint: 'D / F / J / K or Click/Tap lanes · P pause · R restart',
    width: W, height: H, palette: P, touchMode: 'none',
    init(g) {{
      notes = []; spawnT = 0.4; combo = 0; beatIdx = 0; g.lives = 10;
    }},
    update(dt, g) {{
      spawnT -= dt;
      if (spawnT <= 0) {{
        notes.push({{ lane: (beatIdx * 3 + EG.rng.int(0, 3)) % LANES, y: -20, hit: false }});
        beatIdx++; spawnT = Math.max(0.24, 0.52 - g.time * 0.003);
      }}
      const speed = 330 + Math.min(180, g.time * 2.5);
      const ptr = EG.input.pointer();
      const clickedLane = ptr.justDown ? Math.floor((ptr.x - OX) / LW) : -1;

      for (let lane = 0; lane < LANES; lane++) {{
        if (EG.input.wasPressed(KEYS[lane]) || clickedLane === lane) {{
          const target = notes.find(n => !n.hit && n.lane === lane && Math.abs(n.y - HIT_Y) <= 58);
          if (target) {{
            target.hit = true; combo++;
            const err = Math.abs(target.y - HIT_Y);
            const pts = err < 20 ? 100 : 50;
            g.addScore(pts + combo * 5);
            EG.sfx.combo(combo % 8);
            EG.fx.burst(OX + lane * LW + LW / 2, HIT_Y, LCOLS[lane], 12, 160);
            EG.fx.text(err < 20 ? 'PERFECT!' : 'GREAT!', OX + lane * LW + LW / 2, HIT_Y - 24, LCOLS[lane]);
          }} else {{
            combo = 0; EG.sfx.click();
          }}
        }}
      }}

      for (let i = notes.length - 1; i >= 0; i--) {{
        const n = notes[i];
        n.y += speed * dt;
        if (n.hit) {{ notes.splice(i, 1); continue; }}
        if (n.y > HIT_Y + 62) {{
          notes.splice(i, 1); combo = 0; g.lives--; EG.sfx.hurt();
          if (g.lives <= 0) {{ g.gameOver(); return; }}
        }}
      }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      for (let l = 0; l < LANES; l++) {{
        const lx = OX + l * LW;
        ctx.fillStyle = l % 2 === 0 ? P.bg2 : P.surface; ctx.fillRect(lx, 50, LW - 4, H - 50);
        ctx.strokeStyle = LCOLS[l]; ctx.lineWidth = 3;
        ctx.strokeRect(lx + 6, HIT_Y - 16, LW - 16, 32);
        ctx.fillStyle = P.text; ctx.font = 'bold 15px sans-serif'; ctx.textAlign = 'center';
        ctx.fillText(LABELS[l], lx + LW / 2 - 2, HIT_Y + 5);
      }}
      for (const n of notes) {{
        const nx = OX + n.lane * LW + 10;
        ctx.fillStyle = LCOLS[n.lane]; ctx.fillRect(nx, n.y - 12, LW - 24, 24);
      }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'COMBO', value: 'x' + combo, color: P.accent }},
        {{ label: 'LIFE', value: g.lives, color: P.danger }}
      ], P);
    }}
  }});
    """)


def synth_physics_slingshot(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height}, GROUND = H - 48;
  const ANCHOR = {{ x: 155, y: GROUND - 102 }};
  const MAT = {{
    glass: {{ hp: 18, color: '#7dd3fc', border: '#e0f2fe', dmgMul: 1.5, score: 60 }},
    wood:  {{ hp: 38, color: '#b45309', border: '#f59e0b', dmgMul: 1.0, score: 80 }},
    stone: {{ hp: 75, color: '#64748b', border: '#cbd5e1', dmgMul: 0.6, score: 120 }}
  }};
  const BIRDS = {{
    red:    {{ r: 14, color: '#ef4444', mass: 1.0, label: 'Red' }},
    blue:   {{ r: 12, color: '#38bdf8', mass: 0.85, label: 'Blue (Split)' }},
    yellow: {{ r: 13, color: '#facc15', mass: 0.95, label: 'Yellow (Boost)' }},
    heavy:  {{ r: 19, color: '#1e293b', mass: 1.85, label: 'Heavy (Smash)' }}
  }};

  // 10 progressive handcrafted tower/fortress templates
  const LEVELS = [
    {{ birds: ['red','red','red'], pigs: [[610,0],[680,0]], blocks: [[560,0,18,68,'wood'],[650,0,18,68,'wood'],[560,68,108,16,'wood']] }},
    {{ birds: ['red','yellow','red'], pigs: [[600,0],[670,78]], blocks: [[550,0,18,64,'glass'],[650,0,18,64,'glass'],[550,64,118,14,'wood'],[570,78,18,54,'wood'],[630,78,18,54,'wood'],[570,132,78,14,'glass']] }},
    {{ birds: ['blue','yellow','red','red'], pigs: [[540,0],[630,0],[720,0]], blocks: [[500,0,18,70,'glass'],[580,0,18,70,'glass'],[670,0,18,70,'glass'],[760,0,18,70,'glass'],[500,70,98,14,'glass'],[670,70,108,14,'glass']] }},
    {{ birds: ['yellow','heavy','red'], pigs: [[590,0],[660,0],[625,84]], blocks: [[540,0,22,72,'stone'],[700,0,22,72,'stone'],[540,72,182,16,'wood'],[570,88,18,56,'wood'],[670,88,18,56,'wood'],[570,144,118,14,'wood']] }},
    {{ birds: ['blue','yellow','heavy','red'], pigs: [[530,0],[625,84],[725,0]], blocks: [[490,0,18,68,'wood'],[570,0,18,68,'wood'],[490,68,98,14,'wood'],[585,0,20,72,'stone'],[665,0,20,72,'stone'],[585,72,100,16,'stone'],[685,0,18,68,'glass'],[760,0,18,68,'glass'],[685,68,93,14,'glass']] }},
    {{ birds: ['heavy','yellow','blue','red'], pigs: [[560,82],[650,0],[740,82]], blocks: [[520,0,20,70,'stone'],[600,0,20,70,'stone'],[520,70,100,16,'wood'],[620,0,18,66,'glass'],[680,0,18,66,'glass'],[620,66,78,14,'glass'],[700,0,20,70,'stone'],[780,0,20,70,'stone'],[700,70,100,16,'wood']] }},
    {{ birds: ['yellow','blue','heavy','yellow'], pigs: [[550,0],[630,78],[630,152],[720,0]], blocks: [[510,0,18,68,'wood'],[590,0,18,68,'stone'],[670,0,18,68,'stone'],[750,0,18,68,'wood'],[510,68,258,14,'wood'],[585,82,18,58,'glass'],[675,82,18,58,'glass'],[585,140,108,14,'wood']] }},
    {{ birds: ['heavy','heavy','yellow','blue'], pigs: [[560,0],[640,0],[720,0],[640,84]], blocks: [[515,0,22,74,'stone'],[600,0,22,74,'stone'],[680,0,22,74,'stone'],[765,0,22,74,'stone'],[515,74,272,16,'stone'],[585,90,18,56,'glass'],[695,90,18,56,'glass'],[585,146,128,14,'wood']] }},
    {{ birds: ['blue','yellow','heavy','yellow','red'], pigs: [[520,0],[595,82],[675,0],[755,82]], blocks: [[485,0,18,68,'glass'],[560,0,18,68,'wood'],[485,68,93,14,'glass'],[570,0,20,72,'stone'],[635,0,20,72,'stone'],[570,72,85,14,'wood'],[655,0,18,68,'wood'],[720,0,18,68,'stone'],[790,0,18,68,'stone'],[720,68,88,14,'wood']] }},
    {{ birds: ['heavy','yellow','blue','heavy','red'], pigs: [[525,0],[615,82],[615,156],[705,0],[775,82]], blocks: [[490,0,22,72,'stone'],[575,0,22,72,'stone'],[660,0,22,72,'stone'],[745,0,22,72,'stone'],[815,0,22,72,'wood'],[490,72,347,16,'stone'],[575,88,18,58,'wood'],[665,88,18,58,'wood'],[575,146,108,14,'glass'],[745,88,18,58,'glass'],[815,88,18,58,'glass'],[745,146,88,14,'wood']] }}
  ];

  let screen = 'MENU', unlocked = EG.storage.getNum('8gen_slingshot_unlocked', 1);
  let starsByLevel = {{}};
  try {{ starsByLevel = JSON.parse(EG.storage.get('8gen_slingshot_stars', '{{}}') || '{{}}'); }} catch (e) {{}}
  let curLevel = 1, activeBirds = [], birdQueue = [], blocks = [], pigs = [];
  let dragging = false, aimAng = -0.62, aimPow = 680, settleT = 0, lastResult = null, levelScore = 0;

  function loadLevel(lv, g) {{
    curLevel = EG.phys.clamp(lv, 1, LEVELS.length);
    const spec = LEVELS[curLevel - 1];
    birdQueue = spec.birds.slice();
    blocks = spec.blocks.map(b => {{
      const m = MAT[b[4]] || MAT.wood;
      return {{ x: b[0], y: GROUND - b[1] - b[3], w: b[2], h: b[3], vy: 0, mat: b[4], hp: m.hp, maxHp: m.hp, alive: true }};
    }});
    pigs = spec.pigs.map(p => ({{ x: p[0], y: GROUND - p[1] - 18, r: 17, vy: 0, hp: 16, alive: true }}));
    activeBirds = []; dragging = false; settleT = 0; levelScore = 0; lastResult = null;
    spawnNextBird();
    if (g) {{ g.level = curLevel; g.setState('PLAYING'); }}
  }}

  function spawnNextBird() {{
    if (!birdQueue.length) return false;
    const kind = birdQueue.shift();
    const spec = BIRDS[kind] || BIRDS.red;
    activeBirds = [{{
      x: ANCHOR.x, y: ANCHOR.y, vx: 0, vy: 0, r: spec.r, kind, mass: spec.mass, color: spec.color,
      flying: false, abilityUsed: false, alive: true, life: 0
    }}];
    return true;
  }}

  function activateAbility(g) {{
    const b = activeBirds[0];
    if (!b || !b.flying || b.abilityUsed) return;
    b.abilityUsed = true;
    if (b.kind === 'blue') {{
      EG.sfx.powerup(); EG.fx.ring(b.x, b.y, '#38bdf8', 36, 0.22);
      const baseAng = Math.atan2(b.vy, b.vx), spd = Math.hypot(b.vx, b.vy);
      for (const off of [-0.24, 0.24]) {{
        activeBirds.push({{
          x: b.x, y: b.y, vx: Math.cos(baseAng + off) * spd, vy: Math.sin(baseAng + off) * spd,
          r: 10, kind: 'mini', mass: 0.75, color: '#38bdf8', flying: true, abilityUsed: true, alive: true, life: 0
        }});
      }}
    }} else if (b.kind === 'yellow') {{
      EG.sfx.dash(); b.vx *= 1.85; b.vy *= 1.45;
      EG.fx.burst(b.x, b.y, '#facc15', 14, 180, {{ shape: 'spark' }});
    }} else if (b.kind === 'heavy') {{
      EG.sfx.explosion(); b.vx *= 0.25; b.vy = Math.max(b.vy, 680);
      EG.fx.ring(b.x, b.y, '#f59e0b', 70, 0.28); EG.camera.shake(7);
    }} else {{
      EG.sfx.chirp ? EG.sfx.chirp() : EG.sfx.bounce();
      EG.fx.ring(b.x, b.y, '#ef4444', 24, 0.18);
    }}
  }}

  function damageBlock(blk, dmg, g) {{
    const m = MAT[blk.mat] || MAT.wood;
    blk.hp -= dmg * m.dmgMul;
    EG.sfx.hit();
    EG.fx.burst(blk.x + blk.w / 2, blk.y + blk.h / 2, m.border, 5, 110, {{ shape: 'square', gravity: 240 }});
    if (blk.hp <= 0) {{
      blk.alive = false; levelScore += m.score; g.addScore(m.score);
      EG.sfx.explosion(); EG.camera.shake(4);
      EG.fx.burst(blk.x + blk.w / 2, blk.y + blk.h / 2, m.color, 12, 160, {{ shape: 'square', gravity: 320 }});
      EG.fx.text('+' + m.score, blk.x + blk.w / 2, blk.y, m.border);
    }}
  }}

  function damagePig(pg, dmg, g) {{
    pg.hp -= dmg;
    if (pg.hp <= 0 && pg.alive) {{
      pg.alive = false; levelScore += 500; g.addScore(500);
      EG.sfx.pickup(); EG.camera.shake(6); EG.fx.hitstop(0.04);
      EG.fx.burst(pg.x, pg.y, '#4ade80', 16, 200);
      EG.fx.text('+500', pg.x, pg.y - 14, '#4ade80');
    }}
  }}

  function btnHit(ptr, x, y, w, h) {{
    return ptr.justDown && ptr.x >= x && ptr.x <= x + w && ptr.y >= y && ptr.y <= y + h;
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'Drag bird backward to aim · Space/Click mid-air for bird power',
    controlsHint: 'Drag/Release launch · Space/Tap bird ability · R restart · P pause',
    width: W, height: H, palette: P, touchMode: 'none', customScreens: true,
    init(g) {{ loadLevel(1, g); screen = 'MENU'; }},
    update(dt, g) {{
      const ptr = EG.input.pointer();
      if (screen === 'MENU') {{
        if (btnHit(ptr, W/2 - 120, 250, 240, 48) || EG.input.justAction()) {{ EG.sfx.click(); loadLevel(unlocked, g); screen = 'PLAY'; }}
        else if (btnHit(ptr, W/2 - 120, 312, 240, 44)) {{ EG.sfx.click(); screen = 'LEVELS'; }}
        else if (btnHit(ptr, W/2 - 120, 370, 240, 44)) {{ EG.sfx.click(); screen = 'HOWTO'; }}
        return;
      }}
      if (screen === 'LEVELS') {{
        for (let i = 0; i < LEVELS.length; i++) {{
          const col = i % 5, row = Math.floor(i / 5);
          const bx = W/2 - 235 + col * 98, by = 180 + row * 110;
          if (i + 1 <= unlocked && btnHit(ptr, bx, by, 82, 82)) {{ EG.sfx.click(); loadLevel(i + 1, g); screen = 'PLAY'; return; }}
        }}
        if (btnHit(ptr, W/2 - 90, 440, 180, 42) || EG.input.wasPressed('Escape')) {{ EG.sfx.click(); screen = 'MENU'; }}
        return;
      }}
      if (screen === 'HOWTO') {{
        if (btnHit(ptr, W/2 - 90, 450, 180, 42) || EG.input.justAction()) {{ EG.sfx.click(); screen = 'MENU'; }}
        return;
      }}
      if (screen === 'WIN') {{
        if (btnHit(ptr, W/2 - 190, 360, 175, 46) || EG.input.justAction()) {{
          EG.sfx.click();
          loadLevel(curLevel < LEVELS.length ? curLevel + 1 : 1, g); screen = 'PLAY';
        }} else if (btnHit(ptr, W/2 + 15, 360, 175, 46)) {{
          EG.sfx.click(); screen = 'LEVELS';
        }}
        return;
      }}
      if (screen === 'LOSE') {{
        if (btnHit(ptr, W/2 - 190, 360, 175, 46) || EG.input.justAction()) {{ EG.sfx.click(); loadLevel(curLevel, g); screen = 'PLAY'; }}
        else if (btnHit(ptr, W/2 + 15, 360, 175, 46)) {{ EG.sfx.click(); screen = 'LEVELS'; }}
        return;
      }}

      // Top HUD buttons: Pause / Restart / Menu
      if (btnHit(ptr, W - 260, 14, 76, 28)) {{ EG.sfx.click(); g.state === 'PAUSED' ? g.resume() : g.pause(); return; }}
      if (btnHit(ptr, W - 176, 14, 76, 28) || EG.input.wasPressed('KeyR')) {{ EG.sfx.click(); loadLevel(curLevel, g); return; }}
      if (btnHit(ptr, W - 92, 14, 74, 28)) {{ EG.sfx.click(); screen = 'MENU'; return; }}

      const lead = activeBirds[0];
      if (lead && !lead.flying) {{
        if (ptr.isDown && ptr.y > 54) {{
          dragging = true;
          const dx = EG.phys.clamp(ANCHOR.x - ptr.x, -135, 135);
          const dy = EG.phys.clamp(ANCHOR.y - ptr.y, -135, 135);
          aimAng = Math.atan2(dy, dx);
          aimPow = EG.phys.clamp(Math.hypot(dx, dy) * 6.8, 220, 880);
        }} else if (dragging) {{
          dragging = false;
          lead.vx = Math.cos(aimAng) * aimPow; lead.vy = Math.sin(aimAng) * aimPow;
          lead.flying = true; EG.sfx.jump();
        }} else {{
          if (EG.input.isUp()) aimAng = Math.max(-1.35, aimAng - 1.2 * dt);
          if (EG.input.isDownDir()) aimAng = Math.min(-0.1, aimAng + 1.2 * dt);
          if (EG.input.justAction()) {{
            lead.vx = Math.cos(aimAng) * aimPow; lead.vy = Math.sin(aimAng) * aimPow;
            lead.flying = true; EG.sfx.jump();
          }}
        }}
      }} else if (lead && lead.flying) {{
        if (EG.input.justAction() || (ptr.justDown && ptr.y > 54)) activateAbility(g);
      }}

      const sub = 4, sdt = dt / sub;
      for (let s = 0; s < sub; s++) {{
        // Bird flight & collisions
        for (const b of activeBirds) {{
          if (!b.alive || !b.flying) continue;
          b.life += sdt; b.vy += 940 * sdt;
          b.x += b.vx * sdt; b.y += b.vy * sdt;
          if (Math.random() < 0.28) EG.fx.trail(b.x, b.y, b.color, 3, 0.25);
          if (b.y + b.r > GROUND) {{
            b.y = GROUND - b.r;
            if (b.kind === 'heavy' && Math.abs(b.vy) > 220) {{
              EG.camera.shake(9); EG.fx.ring(b.x, GROUND, '#f59e0b', 95, 0.3);
              for (const blk of blocks) if (blk.alive && EG.phys.dist(b.x, b.y, blk.x + blk.w/2, blk.y + blk.h/2) < 95) damageBlock(blk, 40, g);
              for (const pg of pigs) if (pg.alive && EG.phys.dist(b.x, b.y, pg.x, pg.y) < 95) damagePig(pg, 35, g);
            }}
            b.vy = -Math.abs(b.vy) * 0.45; b.vx *= 0.82;
          }}
          if (b.x - b.r < 0 || b.x + b.r > W) {{ b.vx *= -0.6; b.x = EG.phys.clamp(b.x, b.r, W - b.r); }}
          for (const blk of blocks) {{
            if (!blk.alive) continue;
            if (EG.phys.circleRect(b.x, b.y, b.r, blk)) {{
              const impact = Math.hypot(b.vx, b.vy) * 0.08 * b.mass;
              damageBlock(blk, Math.max(12, impact), g);
              b.vx *= 0.65; b.vy *= -0.45;
              if (b.kind === 'heavy') {{ EG.camera.shake(7); }}
            }}
          }}
          for (const pg of pigs) {{
            if (pg.alive && EG.phys.dist(b.x, b.y, pg.x, pg.y) < b.r + pg.r) {{
              damagePig(pg, Math.max(18, Math.hypot(b.vx, b.vy) * 0.09 * b.mass), g);
              b.vx *= 0.7;
            }}
          }}
        }}
        // Gravity & collapse on blocks and pigs
        for (const blk of blocks) {{
          if (!blk.alive) continue;
          blk.vy += 880 * sdt; blk.y += blk.vy * sdt;
          if (blk.y + blk.h >= GROUND) {{
            if (blk.vy > 210) damageBlock(blk, blk.vy * 0.08, g);
            blk.y = GROUND - blk.h; blk.vy = 0;
          }}
          for (const other of blocks) {{
            if (other === blk || !other.alive) continue;
            if (blk.vy > 0 && blk.x < other.x + other.w && blk.x + blk.w > other.x && blk.y + blk.h > other.y && blk.y < other.y) {{
              blk.y = other.y - blk.h; blk.vy = 0;
            }}
          }}
        }}
        for (const pg of pigs) {{
          if (!pg.alive) continue;
          pg.vy += 880 * sdt; pg.y += pg.vy * sdt;
          if (pg.y + pg.r >= GROUND) {{
            if (pg.vy > 190) damagePig(pg, pg.vy * 0.1, g);
            pg.y = GROUND - pg.r; pg.vy = 0;
          }}
          for (const blk of blocks) {{
            if (!blk.alive) continue;
            if (EG.phys.circleRect(pg.x, pg.y, pg.r, blk)) {{
              if (blk.vy > 110) damagePig(pg, blk.vy * 0.14, g);
              pg.y = Math.min(pg.y, blk.y - pg.r); pg.vy = 0;
            }}
          }}
        }}
      }}

      if (pigs.every(p => !p.alive)) {{
        const bonus = birdQueue.length * 400;
        if (bonus) g.addScore(bonus);
        const stars = birdQueue.length >= 2 ? 3 : (birdQueue.length >= 1 ? 2 : 1);
        starsByLevel[curLevel] = Math.max(starsByLevel[curLevel] || 0, stars);
        unlocked = Math.max(unlocked, Math.min(LEVELS.length, curLevel + 1));
        EG.storage.set('8gen_slingshot_unlocked', unlocked);
        EG.storage.set('8gen_slingshot_stars', JSON.stringify(starsByLevel));
        lastResult = {{ stars, bonus }};
        EG.sfx.win(); screen = 'WIN';
        return;
      }}

      if (lead && lead.flying) {{
        const moving = activeBirds.some(b => b.alive && Math.hypot(b.vx, b.vy) > 36 && b.life < 5.5);
        if (!moving) settleT += dt; else settleT = 0;
        if (settleT > 0.7 || lead.life > 6) {{
          settleT = 0;
          if (!spawnNextBird()) {{ EG.sfx.gameover(); screen = 'LOSE'; }}
        }}
      }}
    }},
    draw(ctx, g) {{
      // Bright cartoon sky, clouds & rolling hills
      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, '#38bdf8'); sky.addColorStop(0.75, '#bae6fd'); sky.addColorStop(1, '#dcfce7');
      ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = 'rgba(255,255,255,0.8)';
      for (let i = 0; i < 4; i++) {{
        const cx = ((i * 250 + g.time * 12) % (W + 160)) - 80, cy = 85 + (i % 2) * 42;
        ctx.beginPath(); ctx.arc(cx, cy, 24, 0, Math.PI * 2); ctx.arc(cx + 22, cy - 8, 28, 0, Math.PI * 2); ctx.arc(cx + 46, cy, 22, 0, Math.PI * 2); ctx.fill();
      }}
      ctx.fillStyle = '#4ade80';
      ctx.beginPath(); ctx.arc(220, GROUND + 80, 220, Math.PI, 0); ctx.arc(640, GROUND + 90, 260, Math.PI, 0); ctx.fill();

      EG.camera.begin(ctx);
      ctx.fillStyle = '#15803d'; ctx.fillRect(0, GROUND, W, 14);
      ctx.fillStyle = '#78350f'; ctx.fillRect(0, GROUND + 14, W, H - GROUND - 14);

      // Slingshot fork
      ctx.strokeStyle = '#713f12'; ctx.lineWidth = 8; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(ANCHOR.x, GROUND); ctx.lineTo(ANCHOR.x, ANCHOR.y + 12); ctx.lineTo(ANCHOR.x - 14, ANCHOR.y - 8); ctx.moveTo(ANCHOR.x, ANCHOR.y + 12); ctx.lineTo(ANCHOR.x + 12, ANCHOR.y - 6); ctx.stroke();

      // Dotted trajectory & band
      const lead = activeBirds[0];
      if (lead && !lead.flying && screen === 'PLAY') {{
        const bx = dragging ? ANCHOR.x - Math.cos(aimAng) * Math.min(80, aimPow * 0.09) : ANCHOR.x;
        const by = dragging ? ANCHOR.y - Math.sin(aimAng) * Math.min(80, aimPow * 0.09) : ANCHOR.y;
        ctx.strokeStyle = '#451a03'; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(ANCHOR.x - 12, ANCHOR.y - 6); ctx.lineTo(bx, by); ctx.lineTo(ANCHOR.x + 12, ANCHOR.y - 6); ctx.stroke();
        ctx.fillStyle = 'rgba(15,23,42,0.55)';
        for (let i = 1; i <= 12; i++) {{
          const tt = i * 0.055;
          const px = ANCHOR.x + Math.cos(aimAng) * aimPow * tt;
          const py = ANCHOR.y + Math.sin(aimAng) * aimPow * tt + 0.5 * 940 * tt * tt;
          if (py > GROUND) break;
          ctx.beginPath(); ctx.arc(px, py, 3.2, 0, Math.PI * 2); ctx.fill();
        }}
      }}

      // Blocks
      for (const blk of blocks) {{
        if (!blk.alive) continue;
        const m = MAT[blk.mat] || MAT.wood;
        ctx.fillStyle = m.color; ctx.fillRect(blk.x, blk.y, blk.w, blk.h);
        ctx.strokeStyle = m.border; ctx.lineWidth = 2; ctx.strokeRect(blk.x, blk.y, blk.w, blk.h);
      }}
      // Pigs
      for (const pg of pigs) {{
        if (!pg.alive) continue;
        ctx.fillStyle = '#22c55e'; ctx.beginPath(); ctx.arc(pg.x, pg.y, pg.r, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = '#14532d'; ctx.lineWidth = 2; ctx.stroke();
        ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(pg.x - 6, pg.y - 3, 4, 0, Math.PI * 2); ctx.arc(pg.x + 6, pg.y - 3, 4, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#0f172a'; ctx.beginPath(); ctx.arc(pg.x - 6, pg.y - 3, 1.8, 0, Math.PI * 2); ctx.arc(pg.x + 6, pg.y - 3, 1.8, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#86efac'; ctx.beginPath(); ctx.ellipse(pg.x, pg.y + 4, 6, 4, 0, 0, Math.PI * 2); ctx.fill();
      }}
      // Remaining bird queue
      birdQueue.forEach((bk, idx) => {{
        const sp = BIRDS[bk] || BIRDS.red;
        ctx.fillStyle = sp.color; ctx.beginPath(); ctx.arc(70 - idx * 24, GROUND - sp.r, sp.r * 0.85, 0, Math.PI * 2); ctx.fill();
      }});
      // Active birds
      for (const b of activeBirds) {{
        if (!b.alive) continue;
        ctx.fillStyle = b.color; ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = '#0f172a'; ctx.lineWidth = 2; ctx.stroke();
        ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(b.x + 4, b.y - 3, 3.5, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#0f172a'; ctx.beginPath(); ctx.arc(b.x + 5, b.y - 3, 1.5, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#f97316'; ctx.beginPath(); ctx.moveTo(b.x + b.r - 2, b.y); ctx.lineTo(b.x + b.r + 7, b.y + 3); ctx.lineTo(b.x + b.r - 2, b.y + 6); ctx.fill();
      }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);

      // Top HUD bar
      ctx.fillStyle = 'rgba(15,23,42,0.78)'; ctx.fillRect(0, 0, W, 48);
      ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 14px sans-serif'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      ctx.fillText('LEVEL ' + curLevel + '/10   SCORE: ' + g.score + '   BIRDS: ' + (birdQueue.length + (lead && !lead.flying ? 1 : 0)) + ' (' + (lead ? (BIRDS[lead.kind]?.label || 'Bird') : '-') + ')', 16, 24);
      for (const [bx, lbl, col] of [[W - 260, g.state === 'PAUSED' ? 'RESUME' : 'PAUSE', '#334155'], [W - 176, 'RESTART', '#334155'], [W - 92, 'MENU', '#475569']]) {{
        ctx.fillStyle = col; ctx.fillRect(bx, 10, 74, 28);
        ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 11px sans-serif'; ctx.textAlign = 'center';
        ctx.fillText(lbl, bx + 37, 24);
      }}

      function drawBtn(x, y, w, h, label, bg) {{
        ctx.fillStyle = bg; ctx.fillRect(x, y, w, h);
        ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 2; ctx.strokeRect(x, y, w, h);
        ctx.fillStyle = '#ffffff'; ctx.font = 'bold 17px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(label, x + w / 2, y + h / 2);
      }}

      if (screen === 'MENU') {{
        ctx.fillStyle = 'rgba(15,23,42,0.72)'; ctx.fillRect(0, 0, W, H);
        ctx.textAlign = 'center'; ctx.fillStyle = '#facc15'; ctx.font = '900 40px sans-serif';
        ctx.fillText({js_t}, W / 2, 165);
        ctx.fillStyle = '#e2e8f0'; ctx.font = '15px sans-serif';
        ctx.fillText('4 Bird Powers · Wood / Glass / Stone Physics · 10 Levels', W / 2, 206);
        drawBtn(W/2 - 120, 250, 240, 48, '▶ PLAY', '#16a34a');
        drawBtn(W/2 - 120, 312, 240, 44, 'LEVELS (1-' + unlocked + ')', '#0284c7');
        drawBtn(W/2 - 120, 370, 240, 44, 'HOW TO PLAY', '#475569');
      }} else if (screen === 'LEVELS') {{
        ctx.fillStyle = 'rgba(15,23,42,0.85)'; ctx.fillRect(0, 0, W, H);
        ctx.textAlign = 'center'; ctx.fillStyle = '#facc15'; ctx.font = '900 32px sans-serif';
        ctx.fillText('SELECT LEVEL', W / 2, 115);
        for (let i = 0; i < LEVELS.length; i++) {{
          const col = i % 5, row = Math.floor(i / 5);
          const bx = W/2 - 235 + col * 98, by = 180 + row * 110;
          const open = i + 1 <= unlocked;
          drawBtn(bx, by, 82, 82, open ? ('L' + (i + 1) + ' ' + '★'.repeat(starsByLevel[i + 1] || 0)) : 'LOCK', open ? '#0284c7' : '#334155');
        }}
        drawBtn(W/2 - 90, 440, 180, 42, 'BACK', '#475569');
      }} else if (screen === 'HOWTO') {{
        ctx.fillStyle = 'rgba(15,23,42,0.88)'; ctx.fillRect(0, 0, W, H);
        ctx.textAlign = 'center'; ctx.fillStyle = '#38bdf8'; ctx.font = '900 30px sans-serif';
        ctx.fillText('HOW TO PLAY', W / 2, 120);
        ctx.fillStyle = '#f8fafc'; ctx.font = '16px sans-serif';
        ['1. Drag backward from the slingshot (or Up/Down + Space) and release to launch.',
         '2. Click, tap, or press Space in mid-air to trigger bird abilities:',
         '   Red: Balanced · Blue: 3-Way Split · Yellow: Turbo Boost · Heavy: Slam!',
         '3. Smash Glass, Wood, and Stone fortresses to eliminate all green creatures.'].forEach((line, idx) => {{
          ctx.fillText(line, W / 2, 200 + idx * 42);
        }});
        drawBtn(W/2 - 90, 450, 180, 42, 'BACK', '#0284c7');
      }} else if (screen === 'WIN') {{
        ctx.fillStyle = 'rgba(15,23,42,0.82)'; ctx.fillRect(0, 0, W, H);
        ctx.textAlign = 'center'; ctx.fillStyle = '#4ade80'; ctx.font = '900 40px sans-serif';
        ctx.fillText('LEVEL ' + curLevel + ' CLEARED!', W / 2, 185);
        ctx.fillStyle = '#facc15'; ctx.font = '34px sans-serif';
        ctx.fillText('★'.repeat(lastResult?.stars || 1) + '☆'.repeat(3 - (lastResult?.stars || 1)), W / 2, 240);
        ctx.fillStyle = '#f8fafc'; ctx.font = '18px sans-serif';
        ctx.fillText('Score: ' + g.score + '  (Bird Bonus +' + (lastResult?.bonus || 0) + ')', W / 2, 295);
        drawBtn(W/2 - 190, 360, 175, 46, curLevel < 10 ? 'NEXT LEVEL ▶' : 'PLAY AGAIN', '#16a34a');
        drawBtn(W/2 + 15, 360, 175, 46, 'LEVELS', '#0284c7');
      }} else if (screen === 'LOSE') {{
        ctx.fillStyle = 'rgba(15,23,42,0.82)'; ctx.fillRect(0, 0, W, H);
        ctx.textAlign = 'center'; ctx.fillStyle = '#f43f5e'; ctx.font = '900 40px sans-serif';
        ctx.fillText('OUT OF BIRDS!', W / 2, 210);
        ctx.fillStyle = '#f8fafc'; ctx.font = '18px sans-serif';
        ctx.fillText('Score: ' + g.score, W / 2, 265);
        drawBtn(W/2 - 190, 360, 175, 46, 'RETRY', '#ea580c');
        drawBtn(W/2 + 15, 360, 175, 46, 'LEVELS', '#0284c7');
      }}
    }}
  }});
    """)


def synth_fighting(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height}, FLOOR = H - 72;
  let p1, cpu;

  EG.create({{
    title: {js_t},
    subtitle: 'Arena Fighter · Time attacks & blocks to KO your rival',
    controlsHint: 'A/D move · W jump · Space/J strike · Shift/K block · P pause',
    width: W, height: H, palette: P, touchMode: 'platformer',
    init(g) {{
      p1 = {{ x: 220, y: FLOOR - 80, w: 42, h: 80, vx: 0, vy: 0, hp: 100, atkT: 0, cd: 0, block: false, dir: 1 }};
      cpu = {{ x: W - 262, y: FLOOR - 80, w: 42, h: 80, vx: 0, vy: 0, hp: 100, atkT: 0, cd: 0.6, dir: -1 }};
    }},
    update(dt, g) {{
      p1.block = EG.input.isDash() || EG.input.isDownDir();
      if (p1.cd > 0) p1.cd -= dt;
      if (p1.atkT > 0) p1.atkT -= dt;
      const move = (EG.input.isRight() ? 1 : 0) - (EG.input.isLeft() ? 1 : 0);
      p1.vx = p1.block ? 0 : move * 290;
      if (move !== 0) p1.dir = move;
      if (EG.input.isUp() && p1.y >= FLOOR - p1.h) {{ p1.vy = -680; EG.sfx.jump(); }}
      p1.vy += 1900 * dt;
      p1.x = EG.phys.clamp(p1.x + p1.vx * dt, 24, W - p1.w - 24);
      p1.y = Math.min(FLOOR - p1.h, p1.y + p1.vy * dt);
      if (p1.y >= FLOOR - p1.h) p1.vy = 0;

      if ((EG.input.justAction() || EG.input.wasPressed('KeyJ')) && p1.cd <= 0 && !p1.block) {{
        p1.atkT = 0.16; p1.cd = 0.34; EG.sfx.laser();
        if (Math.abs((p1.x + p1.dir * 48) - cpu.x) < 56 && Math.abs(p1.y - cpu.y) < 70) {{
          cpu.hp -= 14; cpu.x = EG.phys.clamp(cpu.x + p1.dir * 32, 24, W - cpu.w - 24);
          g.addScore(100); EG.sfx.hit(); EG.fx.hitstop(0.05); EG.camera.shake(7);
          EG.fx.burst(cpu.x + 21, cpu.y + 30, P.accent, 14, 180);
          if (cpu.hp <= 0) {{ cpu.hp = 0; g.win(); return; }}
        }}
      }}

      const dx = p1.x - cpu.x;
      cpu.dir = dx >= 0 ? 1 : -1;
      cpu.cd -= dt;
      if (cpu.atkT > 0) cpu.atkT -= dt;
      if (Math.abs(dx) > 64) cpu.vx = cpu.dir * 185;
      else {{
        cpu.vx = 0;
        if (cpu.cd <= 0) {{
          cpu.cd = 0.95; cpu.atkT = 0.18;
          if (Math.abs(dx) < 72 && Math.abs(p1.y - cpu.y) < 70) {{
            if (p1.block) {{ EG.sfx.click(); EG.fx.text('BLOCK!', p1.x + 21, p1.y - 12, P.primary); }}
            else {{
              p1.hp -= 12; EG.sfx.hurt(); EG.camera.shake(8);
              EG.fx.burst(p1.x + 21, p1.y + 30, P.danger, 12, 160);
              if (p1.hp <= 0) {{ p1.hp = 0; g.gameOver(); return; }}
            }}
          }}
        }}
      }}
      cpu.x = EG.phys.clamp(cpu.x + cpu.vx * dt, 24, W - cpu.w - 24);
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      ctx.fillStyle = P.surface; ctx.fillRect(0, FLOOR, W, H - FLOOR);
      ctx.fillStyle = P.primary; ctx.fillRect(p1.x, p1.y, p1.w, p1.h);
      if (p1.block) {{ ctx.strokeStyle = P.accent; ctx.lineWidth = 4; ctx.strokeRect(p1.x - 4, p1.y - 4, p1.w + 8, p1.h + 8); }}
      if (p1.atkT > 0) {{ ctx.fillStyle = P.accent; ctx.fillRect(p1.x + (p1.dir > 0 ? p1.w : -38), p1.y + 18, 38, 16); }}
      ctx.fillStyle = P.danger; ctx.fillRect(cpu.x, cpu.y, cpu.w, cpu.h);
      if (cpu.atkT > 0) {{ ctx.fillStyle = P.secondary; ctx.fillRect(cpu.x + (cpu.dir > 0 ? cpu.w : -38), cpu.y + 18, 38, 16); }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.gfx.bar(ctx, 24, 54, 240, 12, p1.hp / 100, P.primary);
      EG.gfx.bar(ctx, W - 264, 54, 240, 12, cpu.hp / 100, P.danger);
      EG.ui.hud(ctx, W, [
        {{ label: 'P1', value: p1.hp + '%', color: P.primary }},
        {{ label: 'SCORE', value: g.score, color: P.accent }},
        {{ label: 'CPU', value: cpu.hp + '%', color: P.danger }}
      ], P);
    }}
  }});
    """)
