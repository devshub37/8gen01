"""Action, shooter, platformer, runner, racing, and RPG game synthesizers on EightGenRuntime."""

from __future__ import annotations

import html
import json

from eightgen.core.engine.blueprint import GameBlueprint
from eightgen.core.engine.compiler import EngineCompiler
from eightgen.core.engine.runtime import RUNTIME_PLACEHOLDER


def wrap_eg_document(
    blueprint: GameBlueprint,
    title: str,
    game_js: str,
) -> str:
    """Wrap an EG game script into a single-file HTML document and compile it."""
    safe_title = html.escape(title or blueprint.title, quote=True)
    raw = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>{safe_title}</title>
</head>
<body>
  <div id="eg-shell">
    <canvas id="gameCanvas" width="{blueprint.canvas_width}" height="{blueprint.canvas_height}"></canvas>
  </div>
  {RUNTIME_PLACEHOLDER}
  <script>
  {game_js.strip()}
  </script>
</body>
</html>"""
    return EngineCompiler.compile(raw, blueprint=blueprint)


def _js_str(val: str) -> str:
    return json.dumps(str(val)).replace("</", "<\\/")


def synth_space_shooter(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  let shipSpr, enemySpr, heavySpr, bossSpr, stars, player, bullets, eBullets, enemies, pickups, shotTimer, combo, waveBanner;

  function makeSprites() {{
    shipSpr = EG.gfx.sprite([
      '...CC...',
      '..CWWC..',
      '..CCCC..',
      '.CCSSCC.',
      'CCSCCSSC',
      'CCCCCCCC',
      '.C.AA.C.'
    ], {{ C: P.primary, W: '#ffffff', S: P.secondary, A: P.accent }}, 4);
    enemySpr = EG.gfx.sprite([
      '.DD..DD.',
      'DDDDDDDD',
      'DDWDDWDD',
      'DDDDDDDD',
      '.D.DD.D.',
      'D......D'
    ], {{ D: P.danger, W: '#ffffff' }}, 4);
    heavySpr = EG.gfx.sprite([
      '..AAAA..',
      '.ADDDDA.',
      'ADWDDWDA',
      'ADDDDDDA',
      'AA.DD.AA',
      '.A....A.'
    ], {{ A: P.accent, D: P.danger, W: '#ffffff' }}, 5);
    bossSpr = EG.gfx.sprite([
      '...SSSS...',
      '..SDDDDS..',
      '.SDWDDWDS.',
      'SDDDDDDDDS',
      'SDAA..AADS',
      '.SDDDDDDS.',
      '..D.DD.D..'
    ], {{ S: P.secondary, D: P.danger, A: P.accent, W: '#ffffff' }}, 6);
  }}

  function spawnWave(g) {{
    waveBanner = 2.0;
    if (g.wave % 3 === 0) {{
      enemies.push({{
        x: W / 2, y: -50, vx: 110, vy: 55, r: 34, hp: 18 + g.wave * 4, maxHp: 18 + g.wave * 4,
        kind: 'boss', shootT: 1.0, diveT: 99, flash: 0
      }});
      return;
    }}
    const count = 6 + g.wave * 2;
    for (let i = 0; i < count; i++) {{
      const kind = i % 5 === 0 ? 'heavy' : (i % 3 === 0 ? 'diver' : 'grunt');
      enemies.push({{
        x: 70 + ((i % 6) * (W - 140) / 5) + EG.rng.range(-18, 18),
        y: -30 - Math.floor(i / 6) * 58,
        vx: (i % 2 === 0 ? 1 : -1) * (45 + g.wave * 6),
        vy: kind === 'diver' ? 135 : (kind === 'heavy' ? 58 : 85),
        r: kind === 'heavy' ? 20 : 15,
        hp: kind === 'heavy' ? 4 : 1 + Math.floor(g.wave / 4),
        maxHp: kind === 'heavy' ? 4 : 1 + Math.floor(g.wave / 4),
        kind, shootT: EG.rng.range(0.8, 2.4), diveT: EG.rng.range(1.5, 3.8), flash: 0
      }});
    }}
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'Eliminate waves · Collect spread & shield modules',
    controlsHint: 'WASD / Arrows / Drag move · Space / Hold fire · P pause',
    width: W, height: H, palette: P, touchMode: 'paddle',
    init(g) {{
      if (!shipSpr) makeSprites();
      stars = EG.gfx.starfield(85, W, H, 3);
      player = {{ x: W / 2, y: H - 72, r: 7, speed: 420, spread: 1, shield: 0, invuln: 0 }};
      bullets = []; eBullets = []; enemies = []; pickups = [];
      shotTimer = 0; combo = 0; waveBanner = 0;
      spawnWave(g);
    }},
    update(dt, g) {{
      const ax = EG.input.axis();
      player.x += ax.x * player.speed * dt;
      player.y += ax.y * player.speed * dt;
      const ptr = EG.input.pointer();
      if (ptr.isDown) {{
        player.x = EG.phys.lerp(player.x, ptr.x, Math.min(1, dt * 13));
        player.y = EG.phys.lerp(player.y, ptr.y, Math.min(1, dt * 13));
      }}
      player.x = EG.phys.clamp(player.x, 24, W - 24);
      player.y = EG.phys.clamp(player.y, 90, H - 28);
      if (player.invuln > 0) player.invuln -= dt;
      if (waveBanner > 0) waveBanner -= dt;

      if (Math.random() < 0.55) EG.fx.trail(player.x + EG.rng.range(-4, 4), player.y + 16, P.primary, 2.5, 0.18);

      shotTimer -= dt;
      if (EG.input.isAction() && shotTimer <= 0) {{
        shotTimer = player.spread >= 3 ? 0.13 : 0.15;
        EG.sfx.laser();
        bullets.push({{ x: player.x, y: player.y - 18, px: player.x, py: player.y - 18, vx: 0, vy: -860, col: P.primary }});
        if (player.spread >= 2) {{
          bullets.push({{ x: player.x - 12, y: player.y - 12, px: player.x - 12, py: player.y - 12, vx: -140, vy: -820, col: P.secondary }});
          bullets.push({{ x: player.x + 12, y: player.y - 12, px: player.x + 12, py: player.y - 12, vx: 140, vy: -820, col: P.secondary }});
        }}
        if (player.spread >= 3) {{
          bullets.push({{ x: player.x - 16, y: player.y - 6, px: player.x - 16, py: player.y - 6, vx: -280, vy: -760, col: P.accent }});
          bullets.push({{ x: player.x + 16, y: player.y - 6, px: player.x + 16, py: player.y - 6, vx: 280, vy: -760, col: P.accent }});
        }}
      }}

      for (let i = bullets.length - 1; i >= 0; i--) {{
        const b = bullets[i];
        b.px = b.x; b.py = b.y;
        b.x += b.vx * dt; b.y += b.vy * dt;
        if (b.y < -20 || b.x < -20 || b.x > W + 20) bullets.splice(i, 1);
      }}
      for (let i = eBullets.length - 1; i >= 0; i--) {{
        const b = eBullets[i];
        b.x += b.vx * dt; b.y += b.vy * dt;
        if (b.y > H + 20 || b.x < -20 || b.x > W + 20) {{ eBullets.splice(i, 1); continue; }}
        if (player.invuln <= 0 && EG.phys.dist(b.x, b.y, player.x, player.y) < player.r + 5) {{
          eBullets.splice(i, 1);
          damagePlayer(g);
        }}
      }}

      for (let i = enemies.length - 1; i >= 0; i--) {{
        const e = enemies[i];
        if (e.flash > 0) e.flash -= dt;
        if (e.kind === 'boss') {{
          e.y = Math.min(115, e.y + e.vy * dt);
          e.x += e.vx * dt;
          if (e.x < 70 || e.x > W - 70) e.vx *= -1;
          e.shootT -= dt;
          if (e.shootT <= 0) {{
            e.shootT = 0.9;
            for (let k = -2; k <= 2; k++) {{
              const ang = Math.PI / 2 + k * 0.24;
              eBullets.push({{ x: e.x, y: e.y + 24, vx: Math.cos(ang) * 260, vy: Math.sin(ang) * 260 }});
            }}
          }}
        }} else {{
          e.x += e.vx * dt;
          e.y += e.vy * dt;
          if (e.x < 30 || e.x > W - 30) e.vx *= -1;
          e.diveT -= dt;
          if (e.kind === 'diver' && e.diveT <= 0) {{
            e.vx = EG.phys.clamp((player.x - e.x) * 1.4, -220, 220);
            e.vy = 220;
            e.diveT = 99;
          }}
          e.shootT -= dt;
          if (e.shootT <= 0 && e.y > 30 && e.y < H - 180) {{
            e.shootT = Math.max(1.1, 2.8 - g.wave * 0.12);
            const ang = EG.phys.angle(e.x, e.y, player.x, player.y);
            eBullets.push({{ x: e.x, y: e.y + 12, vx: Math.cos(ang) * 240, vy: Math.sin(ang) * 240 }});
          }}
        }}

        if (e.y > H + 40) {{ enemies.splice(i, 1); continue; }}

        let killed = false;
        for (let j = bullets.length - 1; j >= 0; j--) {{
          const b = bullets[j];
          if (EG.phys.segmentCircle(b.px, b.py, b.x, b.y, e.x, e.y, e.r)) {{
            bullets.splice(j, 1);
            e.hp -= 1; e.flash = 0.08;
            EG.fx.burst(b.x, b.y, P.accent, 6, 140, {{ shape: 'spark' }});
            if (e.hp <= 0) {{
              killed = true;
              combo++;
              const pts = (e.kind === 'boss' ? 800 : (e.kind === 'heavy' ? 160 : 80)) + Math.min(200, combo * 10);
              g.addScore(pts);
              EG.sfx.explosion();
              EG.fx.burst(e.x, e.y, e.kind === 'boss' ? P.secondary : P.danger, e.kind === 'boss' ? 36 : 16, 240);
              EG.fx.ring(e.x, e.y, P.primary, e.r * 2.4, 0.28);
              EG.fx.text('+' + pts, e.x, e.y - 10, P.accent);
              if (e.kind === 'boss') {{ EG.fx.hitstop(0.06); EG.camera.shake(11); }}
              else EG.camera.shake(3.5);
              if (e.kind === 'boss' || Math.random() < 0.16) {{
                pickups.push({{ x: e.x, y: e.y, kind: Math.random() < 0.45 ? 'shield' : 'spread', life: 8 }});
              }}
              enemies.splice(i, 1);
              break;
            }} else {{
              EG.sfx.hit();
            }}
          }}
        }}
        if (!killed && player.invuln <= 0 && EG.phys.dist(player.x, player.y, e.x, e.y) < player.r + e.r - 4) {{
          if (e.kind !== 'boss') enemies.splice(i, 1);
          damagePlayer(g);
        }}
      }}

      for (let i = pickups.length - 1; i >= 0; i--) {{
        const p = pickups[i];
        p.y += 75 * dt; p.life -= dt;
        if (p.life <= 0 || p.y > H + 20) {{ pickups.splice(i, 1); continue; }}
        if (EG.phys.dist(player.x, player.y, p.x, p.y) < 28) {{
          EG.sfx.powerup();
          if (p.kind === 'shield') {{ player.shield = 1; EG.fx.text('SHIELD!', p.x, p.y - 12, P.success); }}
          else {{ player.spread = Math.min(3, player.spread + 1); EG.fx.text('SPREAD UP!', p.x, p.y - 12, P.accent); }}
          pickups.splice(i, 1);
        }}
      }}

      if (enemies.length === 0) {{
        g.wave++;
        EG.sfx.powerup();
        spawnWave(g);
      }}
    }},
    draw(ctx, g) {{
      const grad = ctx.createLinearGradient(0, 0, 0, H);
      grad.addColorStop(0, P.bg); grad.addColorStop(1, P.bg2);
      ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);
      EG.gfx.drawStarfield(ctx, stars, 1 / 60, W, H, g.state === 'PLAYING' ? 1.4 : 0.4, P.text);

      EG.camera.begin(ctx);
      for (const b of bullets) {{
        ctx.strokeStyle = b.col; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.moveTo(b.x, b.y + 12); ctx.lineTo(b.x, b.y); ctx.stroke();
      }}
      ctx.fillStyle = P.danger;
      for (const b of eBullets) {{ ctx.beginPath(); ctx.arc(b.x, b.y, 4.5, 0, Math.PI * 2); ctx.fill(); }}

      for (const p of pickups) {{
        ctx.fillStyle = p.kind === 'shield' ? P.success : P.accent;
        ctx.beginPath(); ctx.arc(p.x, p.y, 11, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#020617'; ctx.font = 'bold 12px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(p.kind === 'shield' ? 'S' : 'W', p.x, p.y);
      }}

      for (const e of enemies) {{
        const spr = e.kind === 'boss' ? bossSpr : (e.kind === 'heavy' ? heavySpr : enemySpr);
        EG.gfx.drawSprite(ctx, spr, e.x, e.y, {{ alpha: e.flash > 0 ? 0.55 : 1 }});
        if (e.hp < e.maxHp) EG.gfx.bar(ctx, e.x - e.r, e.y - e.r - 10, e.r * 2, 5, e.hp / e.maxHp, P.danger);
      }}

      if (!(player.invuln > 0 && Math.floor(g.time * 20) % 2 === 0)) {{
        EG.gfx.drawSprite(ctx, shipSpr, player.x, player.y);
        if (player.shield > 0) {{
          ctx.strokeStyle = P.success; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.arc(player.x, player.y, 24, 0, Math.PI * 2); ctx.stroke();
        }}
      }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);

      if (waveBanner > 0 && g.state === 'PLAYING') {{
        ctx.save(); ctx.globalAlpha = Math.min(1, waveBanner);
        ctx.fillStyle = P.primary; ctx.font = '900 28px sans-serif'; ctx.textAlign = 'center';
        ctx.fillText(g.wave % 3 === 0 ? 'BOSS WAVE ' + g.wave : 'WAVE ' + g.wave, W / 2, H * 0.42);
        ctx.restore();
      }}
      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'WAVE', value: g.wave, color: P.primary }},
        {{ label: 'LIVES', value: '♥'.repeat(Math.max(0, g.lives)), color: P.danger }},
        {{ label: 'BEST', value: g.best, color: P.accent }}
      ], P);
    }}
  }});

  function damagePlayer(g) {{
    combo = 0;
    if (player.shield > 0) {{
      player.shield = 0; player.invuln = 1.0;
      EG.sfx.hit(); EG.fx.ring(player.x, player.y, P.success, 44, 0.25); EG.camera.shake(6);
      return;
    }}
    g.lives--; player.spread = Math.max(1, player.spread - 1); player.invuln = 1.4;
    EG.sfx.hurt(); EG.fx.flash(P.danger, 0.3, 0.16); EG.camera.shake(10); EG.fx.hitstop(0.05);
    if (g.lives <= 0) g.gameOver();
  }}
    """)


def synth_twin_stick(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  let heroSpr, chaserSpr, tankSpr, player, bullets, eBullets, enemies, gems, spawnT, fireT, upgradeOpen, choices;

  const UPGRADES = [
    {{ id: 'rate', title: 'Rapid Core', desc: '+25% Fire Rate' }},
    {{ id: 'mult', title: 'Split Barrel', desc: '+1 Projectile' }},
    {{ id: 'spd', title: 'Overdrive', desc: '+18% Move Speed & Heal' }}
  ];

  function spawnEnemy(g) {{
    const side = EG.rng.int(0, 3);
    const x = side === 0 ? -24 : (side === 1 ? W + 24 : EG.rng.range(0, W));
    const y = side === 2 ? -24 : (side === 3 ? H + 24 : EG.rng.range(0, H));
    const roll = Math.random();
    const kind = roll < 0.18 && g.wave >= 2 ? 'tank' : (roll < 0.40 ? 'shooter' : 'chaser');
    enemies.push({{
      x, y, vx: 0, vy: 0, kind,
      r: kind === 'tank' ? 20 : 13,
      hp: kind === 'tank' ? 5 + g.wave : (kind === 'shooter' ? 2 : 1 + Math.floor(g.wave / 3)),
      speed: kind === 'tank' ? 75 : (kind === 'shooter' ? 95 : 135 + g.wave * 6),
      telegraph: 0, shootT: EG.rng.range(1.4, 2.8)
    }});
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'Move · Aim · Dash · Pick upgrades to survive the horde',
    controlsHint: 'WASD move · Mouse/Auto aim · Shift dash · 1/2/3 upgrade',
    width: W, height: H, palette: P, touchMode: 'twinstick',
    init(g) {{
      if (!heroSpr) {{
        heroSpr = EG.gfx.sprite(['.PP.', 'PWWP', 'PPPP', '.PP.'], {{ P: P.primary, W: '#ffffff' }}, 6);
        chaserSpr = EG.gfx.sprite(['.DD.', 'DWWD', 'DDDD', 'D..D'], {{ D: P.danger, W: '#ffffff' }}, 5);
        tankSpr = EG.gfx.sprite(['.AA.', 'ADDA', 'AWWA', 'AAAA'], {{ A: P.accent, D: P.danger, W: '#ffffff' }}, 7);
      }}
      player = {{
        x: W / 2, y: H / 2, r: 12, speed: 250, hp: 100, maxHp: 100,
        dashT: 0, dashCd: 0, invuln: 0, fireRate: 0.18, mult: 1, xp: 0, xpNext: 6, level: 1, aim: 0
      }};
      bullets = []; eBullets = []; enemies = []; gems = [];
      spawnT = 0.4; fireT = 0; upgradeOpen = false; choices = [];
      for (let i = 0; i < 4; i++) spawnEnemy(g);
    }},
    update(dt, g) {{
      if (upgradeOpen) {{
        let pick = -1;
        if (EG.input.wasPressed('Digit1') || EG.input.wasPressed('1')) pick = 0;
        if (EG.input.wasPressed('Digit2') || EG.input.wasPressed('2')) pick = 1;
        if (EG.input.wasPressed('Digit3') || EG.input.wasPressed('3')) pick = 2;
        const ptr = EG.input.pointer();
        if (ptr.justDown) {{
          for (let i = 0; i < 3; i++) {{
            const bx = W / 2 - 220 + i * 150;
            if (ptr.x >= bx && ptr.x <= bx + 140 && ptr.y >= H / 2 - 55 && ptr.y <= H / 2 + 55) pick = i;
          }}
        }}
        if (pick >= 0 && choices[pick]) {{
          const c = choices[pick];
          if (c.id === 'rate') player.fireRate = Math.max(0.07, player.fireRate * 0.78);
          if (c.id === 'mult') player.mult = Math.min(5, player.mult + 1);
          if (c.id === 'spd') {{ player.speed += 38; player.hp = Math.min(player.maxHp, player.hp + 30); }}
          upgradeOpen = false;
          EG.sfx.powerup();
        }}
        return;
      }}

      const ax = EG.input.axis();
      if (EG.input.justDash() && player.dashCd <= 0) {{
        player.dashT = 0.15; player.dashCd = 0.85; player.invuln = 0.24;
        EG.sfx.dash(); EG.fx.ring(player.x, player.y, P.primary, 32, 0.22);
      }}
      if (player.dashCd > 0) player.dashCd -= dt;
      if (player.invuln > 0) player.invuln -= dt;

      if (player.dashT > 0) {{
        player.dashT -= dt;
        const dir = (ax.x || ax.y) ? ax : EG.phys.vec(player.aim, 1);
        player.x += dir.x * 560 * dt; player.y += dir.y * 560 * dt;
        EG.fx.trail(player.x, player.y, P.primary, 5, 0.18);
      }} else {{
        player.x += ax.x * player.speed * dt;
        player.y += ax.y * player.speed * dt;
      }}
      player.x = EG.phys.clamp(player.x, 24, W - 24);
      player.y = EG.phys.clamp(player.y, 64, H - 24);

      const ptr = EG.input.pointer();
      let nearest = null, bestD = 9999;
      for (const e of enemies) {{
        const d = EG.phys.dist(player.x, player.y, e.x, e.y);
        if (d < bestD) {{ bestD = d; nearest = e; }}
      }}
      if (ptr.x || ptr.y) player.aim = EG.phys.angle(player.x, player.y, ptr.x, ptr.y);
      if ((EG.input.isAction() || nearest) && nearest && !ptr.isDown && !EG.input.hasInteracted()) {{
        player.aim = EG.phys.angle(player.x, player.y, nearest.x, nearest.y);
      }} else if (nearest && ptr.isDown === false && EG.input.isAction()) {{
        player.aim = EG.phys.angle(player.x, player.y, nearest.x, nearest.y);
      }}

      fireT -= dt;
      if ((EG.input.isAction() || ptr.isDown || nearest) && fireT <= 0) {{
        fireT = player.fireRate;
        if (EG.input.isAction() || ptr.isDown) EG.sfx.laser();
        for (let k = 0; k < player.mult; k++) {{
          const spread = (k - (player.mult - 1) / 2) * 0.14;
          const a = player.aim + spread;
          bullets.push({{ x: player.x, y: player.y, px: player.x, py: player.y, vx: Math.cos(a) * 860, vy: Math.sin(a) * 860, life: 1.1 }});
        }}
      }}

      for (let i = bullets.length - 1; i >= 0; i--) {{
        const b = bullets[i];
        b.px = b.x; b.py = b.y;
        b.x += b.vx * dt; b.y += b.vy * dt; b.life -= dt;
        if (b.life <= 0) bullets.splice(i, 1);
      }}
      for (let i = eBullets.length - 1; i >= 0; i--) {{
        const b = eBullets[i];
        b.x += b.vx * dt; b.y += b.vy * dt;
        if (b.x < -20 || b.x > W + 20 || b.y < -20 || b.y > H + 20) {{ eBullets.splice(i, 1); continue; }}
        if (player.invuln <= 0 && EG.phys.dist(b.x, b.y, player.x, player.y) < player.r + 5) {{
          eBullets.splice(i, 1); hitPlayer(g, 20);
        }}
      }}

      spawnT -= dt;
      if (spawnT <= 0) {{
        spawnEnemy(g);
        spawnT = Math.max(0.28, 1.15 - g.time * 0.012);
      }}
      g.wave = 1 + Math.floor(g.time / 20);

      EG.phys.separate(enemies, 28, 130, dt);
      for (let i = enemies.length - 1; i >= 0; i--) {{
        const e = enemies[i];
        const a = EG.phys.angle(e.x, e.y, player.x, player.y);
        const dist = EG.phys.dist(e.x, e.y, player.x, player.y);
        if (e.kind === 'shooter' && dist < 240) {{
          e.shootT -= dt;
          if (e.shootT <= 0.4) e.telegraph = 0.4;
          if (e.shootT <= 0) {{
            e.shootT = 2.4; e.telegraph = 0;
            eBullets.push({{ x: e.x, y: e.y, vx: Math.cos(a) * 260, vy: Math.sin(a) * 260 }});
          }}
        }} else {{
          e.x += Math.cos(a) * e.speed * dt;
          e.y += Math.sin(a) * e.speed * dt;
        }}
        let dead = false;
        for (let j = bullets.length - 1; j >= 0; j--) {{
          const b = bullets[j];
          if (EG.phys.segmentCircle(b.px, b.py, b.x, b.y, e.x, e.y, e.r)) {{
            bullets.splice(j, 1);
            e.hp--;
            e.x += Math.cos(a) * -18; e.y += Math.sin(a) * -18;
            EG.fx.burst(b.x, b.y, P.accent, 5, 140, {{ shape: 'spark' }});
            if (e.hp <= 0) {{
              dead = true;
              g.addScore(e.kind === 'tank' ? 80 : 30);
              EG.sfx.explosion(); EG.fx.burst(e.x, e.y, P.danger, 12, 200);
              gems.push({{ x: e.x, y: e.y, life: 12 }});
              enemies.splice(i, 1);
              break;
            }}
          }}
        }}
        if (!dead && player.invuln <= 0 && EG.phys.dist(e.x, e.y, player.x, player.y) < player.r + e.r) {{
          hitPlayer(g, 18);
        }}
      }}

      for (let i = gems.length - 1; i >= 0; i--) {{
        const gm = gems[i];
        gm.life -= dt;
        const d = EG.phys.dist(gm.x, gm.y, player.x, player.y);
        if (d < 120) {{
          const a = EG.phys.angle(gm.x, gm.y, player.x, player.y);
          gm.x += Math.cos(a) * 320 * dt; gm.y += Math.sin(a) * 320 * dt;
        }}
        if (d < 20) {{
          gems.splice(i, 1);
          EG.sfx.pickup(); g.addScore(15); player.xp++;
          if (player.xp >= player.xpNext) {{
            player.xp = 0; player.xpNext += 4; player.level++;
            choices = UPGRADES.slice(); upgradeOpen = true;
            EG.fx.slowMo(0.3, 0.15);
          }}
        }} else if (gm.life <= 0) gems.splice(i, 1);
      }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.gfx.bgGrid(ctx, W, H, 44, 'rgba(148,163,184,0.08)');
      EG.camera.begin(ctx);
      for (const gm of gems) {{
        ctx.fillStyle = P.success; ctx.beginPath(); ctx.arc(gm.x, gm.y, 5, 0, Math.PI * 2); ctx.fill();
      }}
      for (const b of bullets) {{
        ctx.strokeStyle = P.primary; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(b.px, b.py); ctx.lineTo(b.x, b.y); ctx.stroke();
      }}
      ctx.fillStyle = P.danger;
      for (const b of eBullets) {{ ctx.beginPath(); ctx.arc(b.x, b.y, 5, 0, Math.PI * 2); ctx.fill(); }}
      for (const e of enemies) {{
        if (e.telegraph > 0) {{
          ctx.strokeStyle = 'rgba(244,63,94,0.45)'; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.moveTo(e.x, e.y); ctx.lineTo(player.x, player.y); ctx.stroke();
        }}
        EG.gfx.drawSprite(ctx, e.kind === 'tank' ? tankSpr : chaserSpr, e.x, e.y);
      }}
      if (player.dashCd > 0) {{
        ctx.strokeStyle = 'rgba(56,189,248,0.4)'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(player.x, player.y, 20, 0, Math.PI * 2 * (1 - player.dashCd / 0.85)); ctx.stroke();
      }}
      EG.gfx.drawSprite(ctx, heroSpr, player.x, player.y, {{ angle: player.aim }});
      EG.fx.draw(ctx);
      EG.camera.end(ctx);

      EG.gfx.bar(ctx, 16, 52, 180, 8, player.hp / player.maxHp, P.success);
      EG.gfx.bar(ctx, 210, 52, 140, 8, player.xp / player.xpNext, P.accent);
      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'LVL', value: player.level, color: P.accent }},
        {{ label: 'WAVE', value: g.wave, color: P.primary }},
        {{ label: 'BEST', value: g.best, color: P.secondary }}
      ], P);

      if (upgradeOpen) {{
        ctx.fillStyle = 'rgba(2,6,23,0.82)'; ctx.fillRect(0, 0, W, H);
        ctx.textAlign = 'center'; ctx.fillStyle = P.accent; ctx.font = 'bold 26px sans-serif';
        ctx.fillText('LEVEL UP — CHOOSE UPGRADE (1 / 2 / 3)', W / 2, H / 2 - 90);
        for (let i = 0; i < 3; i++) {{
          const bx = W / 2 - 220 + i * 150, by = H / 2 - 55;
          ctx.fillStyle = P.surface; ctx.fillRect(bx, by, 140, 110);
          ctx.strokeStyle = P.primary; ctx.lineWidth = 2; ctx.strokeRect(bx, by, 140, 110);
          ctx.fillStyle = P.primary; ctx.font = 'bold 15px sans-serif';
          ctx.fillText('[' + (i + 1) + '] ' + choices[i].title, bx + 70, by + 38);
          ctx.fillStyle = P.text; ctx.font = '12px sans-serif';
          ctx.fillText(choices[i].desc, bx + 70, by + 72);
        }}
      }}
    }}
  }});

  function hitPlayer(g, dmg) {{
    player.hp -= dmg; player.invuln = 0.65;
    EG.sfx.hurt(); EG.camera.shake(9); EG.fx.flash(P.danger, 0.28, 0.14);
    if (player.hp <= 0) {{ player.hp = 0; g.gameOver(); }}
  }}
    """)


def synth_asteroids(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  let stars, ship, bullets, rocks, shotT;

  function makeRock(x, y, size) {{
    const r = size === 3 ? 38 : (size === 2 ? 22 : 12);
    const spd = size === 3 ? 68 : (size === 2 ? 115 : 175);
    const ang = EG.rng.range(0, Math.PI * 2);
    const pts = [];
    for (let i = 0; i < 9; i++) {{
      const a = (Math.PI * 2 * i) / 9;
      pts.push({{ a, d: r * EG.rng.range(0.76, 1.15) }});
    }}
    return {{ x, y, vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd, r, size, rot: 0, vrot: EG.rng.range(-1.8, 1.8), pts }};
  }}

  function spawnRocks(count) {{
    for (let i = 0; i < count; i++) {{
      let rx = EG.rng.range(0, W), ry = EG.rng.range(0, H);
      if (EG.phys.dist(rx, ry, ship.x, ship.y) < 140) rx = (ship.x + W / 2) % W;
      rocks.push(makeRock(rx, ry, 3));
    }}
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'Newtonian inertia · Thrust, rotate, split asteroids',
    controlsHint: 'A/D rotate · W thrust · Space shoot · Shift hyperspace',
    width: W, height: H, palette: P, touchMode: 'platformer',
    init(g) {{
      stars = EG.gfx.starfield(80, W, H, 3);
      ship = {{ x: W / 2, y: H / 2, vx: 0, vy: 0, angle: -Math.PI / 2, r: 10, invuln: 2.0 }};
      bullets = []; rocks = []; shotT = 0;
      spawnRocks(4 + g.wave);
    }},
    update(dt, g) {{
      if (EG.input.isLeft()) ship.angle -= 4.2 * dt;
      if (EG.input.isRight()) ship.angle += 4.2 * dt;
      if (EG.input.isUp()) {{
        ship.vx += Math.cos(ship.angle) * 460 * dt;
        ship.vy += Math.sin(ship.angle) * 460 * dt;
        const spd = Math.hypot(ship.vx, ship.vy);
        if (spd > 440) {{ ship.vx = (ship.vx / spd) * 440; ship.vy = (ship.vy / spd) * 440; }}
        EG.fx.trail(ship.x - Math.cos(ship.angle) * 14, ship.y - Math.sin(ship.angle) * 14, P.accent, 3, 0.2);
      }}
      if (EG.input.justDash()) {{
        ship.x = EG.rng.range(60, W - 60); ship.y = EG.rng.range(80, H - 60);
        ship.vx *= 0.25; ship.vy *= 0.25; ship.invuln = 0.6;
        EG.sfx.dash(); EG.fx.ring(ship.x, ship.y, P.secondary, 36, 0.25);
      }}
      const damp = Math.pow(0.45, dt);
      ship.vx *= damp; ship.vy *= damp;
      ship.x += ship.vx * dt; ship.y += ship.vy * dt;
      EG.phys.wrap(ship, W, H, 16);
      if (ship.invuln > 0) ship.invuln -= dt;

      shotT -= dt;
      if (EG.input.isAction() && shotT <= 0) {{
        shotT = 0.16; EG.sfx.laser();
        bullets.push({{
          x: ship.x + Math.cos(ship.angle) * 16, y: ship.y + Math.sin(ship.angle) * 16,
          px: ship.x, py: ship.y,
          vx: Math.cos(ship.angle) * 760 + ship.vx * 0.25,
          vy: Math.sin(ship.angle) * 760 + ship.vy * 0.25,
          life: 0.9
        }});
      }}

      for (let i = bullets.length - 1; i >= 0; i--) {{
        const b = bullets[i];
        b.px = b.x; b.py = b.y;
        b.x += b.vx * dt; b.y += b.vy * dt; b.life -= dt;
        EG.phys.wrap(b, W, H, 8);
        if (b.life <= 0) bullets.splice(i, 1);
      }}

      for (let i = rocks.length - 1; i >= 0; i--) {{
        const rk = rocks[i];
        rk.x += rk.vx * dt; rk.y += rk.vy * dt; rk.rot += rk.vrot * dt;
        EG.phys.wrap(rk, W, H, rk.r);
        let hit = false;
        for (let j = bullets.length - 1; j >= 0; j--) {{
          const b = bullets[j];
          if (EG.phys.segmentCircle(b.px, b.py, b.x, b.y, rk.x, rk.y, rk.r)) {{
            bullets.splice(j, 1); hit = true; break;
          }}
        }}
        if (hit) {{
          rocks.splice(i, 1);
          const pts = rk.size === 3 ? 40 : (rk.size === 2 ? 80 : 120);
          g.addScore(pts);
          EG.sfx.explosion(); EG.fx.burst(rk.x, rk.y, P.secondary, 12, 180); EG.camera.shake(4);
          if (rk.size > 1) {{
            rocks.push(makeRock(rk.x, rk.y, rk.size - 1));
            rocks.push(makeRock(rk.x, rk.y, rk.size - 1));
          }}
          continue;
        }}
        if (ship.invuln <= 0 && EG.phys.dist(ship.x, ship.y, rk.x, rk.y) < ship.r + rk.r - 4) {{
          g.lives--; EG.sfx.hurt(); EG.fx.burst(ship.x, ship.y, P.danger, 20, 220); EG.camera.shake(10);
          if (g.lives <= 0) {{ g.gameOver(); return; }}
          ship.x = W / 2; ship.y = H / 2; ship.vx = 0; ship.vy = 0; ship.invuln = 2.2;
        }}
      }}
      if (rocks.length === 0) {{ g.wave++; EG.sfx.powerup(); spawnRocks(4 + g.wave); }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.gfx.drawStarfield(ctx, stars, 1 / 60, W, H, 0.3, P.text);
      EG.camera.begin(ctx);
      ctx.strokeStyle = P.secondary; ctx.lineWidth = 2;
      for (const rk of rocks) {{
        ctx.beginPath();
        rk.pts.forEach((pt, idx) => {{
          const px = rk.x + Math.cos(pt.a + rk.rot) * pt.d;
          const py = rk.y + Math.sin(pt.a + rk.rot) * pt.d;
          if (idx === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }});
        ctx.closePath(); ctx.stroke();
      }}
      ctx.fillStyle = P.accent;
      for (const b of bullets) {{ ctx.beginPath(); ctx.arc(b.x, b.y, 3, 0, Math.PI * 2); ctx.fill(); }}

      if (!(ship.invuln > 0 && Math.floor(g.time * 18) % 2 === 0)) {{
        ctx.save(); ctx.translate(ship.x, ship.y); ctx.rotate(ship.angle);
        ctx.strokeStyle = P.primary; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.moveTo(16, 0); ctx.lineTo(-12, -10); ctx.lineTo(-7, 0); ctx.lineTo(-12, 10); ctx.closePath(); ctx.stroke();
        ctx.restore();
      }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'WAVE', value: g.wave, color: P.primary }},
        {{ label: 'LIVES', value: '▲'.repeat(Math.max(0, g.lives)), color: P.primary }},
        {{ label: 'BEST', value: g.best, color: P.accent }}
      ], P);
    }}
  }});
    """)


def synth_platformer(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height}, LEVEL_W = 2720;
  const GRAVITY = 2200, JUMP_V = -760, MAX_FALL = 1200;
  const RUN_SPEED = 325, ACCEL = 2400, AIR_ACCEL = 1600, FRICTION = 3000;
  const COYOTE = 0.10, JUMP_BUFFER = 0.12;

  const platforms = [
    {{ x: 0, y: 496, w: 960, h: 44 }},
    {{ x: 1090, y: 496, w: 920, h: 44 }},
    {{ x: 2120, y: 496, w: 600, h: 44 }},
    {{ x: 210, y: 408, w: 180, h: 18 }},
    {{ x: 460, y: 336, w: 155, h: 18 }},
    {{ x: 690, y: 266, w: 125, h: 18 }},
    {{ x: 1170, y: 398, w: 185, h: 18 }},
    {{ x: 1450, y: 328, w: 170, h: 18 }},
    {{ x: 1740, y: 398, w: 135, h: 18 }},
    {{ x: 1980, y: 328, w: 125, h: 18 }},
    {{ x: 2260, y: 416, w: 150, h: 18 }}
  ];
  const hazards = [
    {{ x: 330, y: 482, w: 72, h: 14 }},
    {{ x: 1520, y: 482, w: 92, h: 14 }},
    {{ x: 2170, y: 482, w: 80, h: 14 }}
  ];
  const coinSeeds = [
    [255,368],[295,368],[335,368],[500,296],[540,296],[580,296],[725,226],[765,226],
    [1210,358],[1250,358],[1290,358],[1490,288],[1530,288],[1570,288],[1770,358],[1810,358],
    [2005,288],[2045,288],[2285,376],[2325,376]
  ];
  const enemySeeds = [
    {{ x: 600, y: 462, left: 550, right: 760 }},
    {{ x: 1320, y: 462, left: 1190, right: 1420 }},
    {{ x: 1840, y: 462, left: 1760, right: 1980 }}
  ];
  let player, mover, coins, enemies, checkpoint, invuln, prevJump, heroSpr, enemySpr;

  function respawn(g) {{
    g.lives--; EG.sfx.hurt(); EG.camera.shake(9); EG.fx.hitstop(0.05);
    if (g.lives <= 0) {{ g.gameOver(); return; }}
    player.x = checkpoint; player.y = 420; player.vx = 0; player.vy = 0;
    player.coyote = 0; player.buffer = 0; player.jumps = 0; invuln = 1.2;
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'Reach the flag · Stomp enemies · Collect coins',
    controlsHint: 'A/D or Arrows run · Space/W jump · P pause · R restart',
    width: W, height: H, worldW: LEVEL_W, worldH: H, palette: P, touchMode: 'platformer',
    init(g) {{
      if (!heroSpr) {{
        heroSpr = EG.gfx.sprite(['.PPPP.', 'PWWWWP', 'PPPPPP', '.PPPP.', '.P..P.'], {{ P: P.text, W: P.primary }}, 5);
        enemySpr = EG.gfx.sprite(['.DDDD.', 'DDWDDW', 'DDDDDD', 'D.DD.D'], {{ D: P.danger, W: '#ffffff' }}, 5);
      }}
      player = {{ x: 60, y: 430, w: 28, h: 36, vx: 0, vy: 0, onGround: false, coyote: 0, buffer: 0, jumps: 0, squash: 1 }};
      mover = {{ x: 965, y: 390, w: 110, h: 16, minX: 955, maxX: 1095, vx: 90 }};
      coins = coinSeeds.map(c => ({{ x: c[0], y: c[1], r: 9, taken: false }}));
      enemies = enemySeeds.map(e => ({{ x: e.x, y: e.y, w: 30, h: 32, left: e.left, right: e.right, dir: 1, alive: true }}));
      checkpoint = 60; invuln = 0; prevJump = false;
    }},
    update(dt, g) {{
      if (invuln > 0) invuln -= dt;
      player.squash = EG.phys.lerp(player.squash, 1, Math.min(1, dt * 14));

      mover.x += mover.vx * dt;
      if (mover.x < mover.minX || mover.x + mover.w > mover.maxX) mover.vx *= -1;

      const jumpHeld = EG.input.isAction() || EG.input.isUp();
      const jumpReleased = !jumpHeld && prevJump;
      if (jumpHeld && !prevJump) player.buffer = JUMP_BUFFER;
      prevJump = jumpHeld;

      const dir = (EG.input.isRight() ? 1 : 0) - (EG.input.isLeft() ? 1 : 0);
      const acc = player.onGround ? ACCEL : AIR_ACCEL;
      if (dir !== 0) {{
        player.vx = EG.phys.clamp(player.vx + dir * acc * dt, -RUN_SPEED, RUN_SPEED);
      }} else if (player.onGround) {{
        const drag = FRICTION * dt;
        player.vx = Math.abs(player.vx) <= drag ? 0 : player.vx - Math.sign(player.vx) * drag;
      }}

      if (player.onGround) {{ player.coyote = COYOTE; player.jumps = 0; }}
      else player.coyote = Math.max(0, player.coyote - dt);
      if (player.buffer > 0) player.buffer -= dt;

      if (player.buffer > 0 && (player.onGround || player.coyote > 0 || player.jumps < 1)) {{
        if (!player.onGround && player.coyote <= 0) player.jumps++;
        player.vy = JUMP_V; player.onGround = false; player.coyote = 0; player.buffer = 0; player.squash = 1.18;
        EG.sfx.jump(); EG.fx.burst(player.x + player.w / 2, player.y + player.h, P.primary, 7, 110);
      }}
      if (jumpReleased && player.vy < 0) player.vy *= 0.52;
      player.vy = Math.min(MAX_FALL, player.vy + GRAVITY * dt);

      const wasGround = player.onGround;
      const allSolids = platforms.concat([mover]);
      const res = EG.phys.moveAndSlide(player, allSolids, dt, {{ w: LEVEL_W }});
      if (!wasGround && res.onGround) {{
        player.squash = 0.85;
        EG.fx.burst(player.x + player.w / 2, player.y + player.h, P.muted, 6, 85);
      }}
      if (player.y > H + 110) respawn(g);

      if (player.x > 1130 && checkpoint < 1160) checkpoint = 1160;
      if (player.x > 2150 && checkpoint < 2180) checkpoint = 2180;

      for (const h of hazards) {{
        if (invuln <= 0 && EG.phys.aabb(player, h)) {{ respawn(g); break; }}
      }}
      for (const e of enemies) {{
        if (!e.alive) continue;
        e.x += e.dir * 60 * dt;
        if (e.x < e.left || e.x + e.w > e.right) e.dir *= -1;
        if (invuln <= 0 && EG.phys.aabb(player, e)) {{
          if (player.vy > 110 && player.y + player.h < e.y + 18) {{
            e.alive = false; player.vy = -440; g.addScore(100);
            EG.sfx.explosion(); EG.fx.hitstop(0.05); EG.camera.shake(6);
            EG.fx.burst(e.x + e.w / 2, e.y + e.h / 2, P.danger, 16, 200);
            EG.fx.text('+100', e.x + e.w / 2, e.y, P.accent);
          }} else respawn(g);
        }}
      }}
      for (const c of coins) {{
        if (!c.taken && EG.phys.dist(player.x + player.w / 2, player.y + player.h / 2, c.x, c.y) < 26) {{
          c.taken = true; g.addScore(25); EG.sfx.coin();
          EG.fx.burst(c.x, c.y, P.accent, 10, 140); EG.fx.text('+25', c.x, c.y - 10, P.accent);
        }}
      }}
      if (player.x + player.w > 2500 && player.y + player.h > 380) {{
        EG.fx.burst(2530, 440, P.success, 32, 260);
        g.win();
      }}
      EG.camera.follow(player.x + 120, H / 2, dt, {{ lerp: 8 }});
    }},
    draw(ctx, g) {{
      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, P.bg); sky.addColorStop(1, P.bg2);
      ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = 'rgba(148,163,184,0.14)';
      for (let i = 0; i < 16; i++) {{
        const px = ((i * 190 - EG.camera.x * 0.4) % (W + 200)) - 100;
        ctx.fillRect(px, 410 - (i % 4) * 22, 100, 140);
      }}

      EG.camera.begin(ctx);
      for (const p of platforms.concat([mover])) {{
        ctx.fillStyle = P.surface; ctx.fillRect(p.x, p.y, p.w, p.h);
        ctx.fillStyle = P.primary; ctx.fillRect(p.x, p.y, p.w, 3);
      }}
      ctx.fillStyle = P.danger;
      for (const h of hazards) {{
        for (let x = h.x; x < h.x + h.w; x += 14) {{
          ctx.beginPath(); ctx.moveTo(x, h.y + h.h); ctx.lineTo(x + 7, h.y); ctx.lineTo(x + 14, h.y + h.h); ctx.fill();
        }}
      }}
      for (const c of coins) {{
        if (c.taken) continue;
        const bob = Math.sin(g.time * 5 + c.x) * 3;
        ctx.fillStyle = P.accent; ctx.beginPath(); ctx.arc(c.x, c.y + bob, c.r, 0, Math.PI * 2); ctx.fill();
      }}
      for (const e of enemies) {{
        if (e.alive) EG.gfx.drawSprite(ctx, enemySpr, e.x + e.w / 2, e.y + e.h / 2, {{ flipX: e.dir < 0 }});
      }}
      ctx.fillStyle = P.success; ctx.fillRect(2500, 416, 8, 80);
      ctx.beginPath(); ctx.moveTo(2508, 416); ctx.lineTo(2565, 440); ctx.lineTo(2508, 464); ctx.fill();

      if (!(invuln > 0 && Math.floor(g.time * 20) % 2 === 0)) {{
        EG.gfx.drawSprite(ctx, heroSpr, player.x + player.w / 2, player.y + player.h / 2, {{ scale: player.squash }});
      }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);

      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'LIVES', value: '♥'.repeat(Math.max(0, g.lives)), color: P.danger }},
        {{ label: 'BEST', value: g.best, color: P.accent }}
      ], P);
    }}
  }});
    """)


def synth_runner(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height}, GROUND = H - 72;
  const COYOTE = 0.08, JUMP_BUFFER = 0.10;
  let runner, obstacles, coins, speed, spawnT, prevJump, coyote, buffer;

  EG.create({{
    title: {js_t},
    subtitle: 'Jump spikes & duck under drones as speed ramps up',
    controlsHint: 'Space / Up / Tap jump · Down / S duck · P pause · R restart',
    width: W, height: H, palette: P, touchMode: 'tap',
    init(g) {{
      runner = {{ x: 96, y: GROUND - 44, w: 30, h: 44, vy: 0, duck: false, onGround: true }};
      obstacles = []; coins = []; speed = 320; spawnT = 0.9; prevJump = false; coyote = 0; buffer = 0;
    }},
    update(dt, g) {{
      speed = Math.min(680, 320 + g.time * 4.5);
      g.addScore(Math.round(dt * 20));
      runner.duck = EG.input.isDownDir() && runner.onGround;
      const targetH = runner.duck ? 24 : 44;
      if (runner.onGround) runner.y = GROUND - targetH;
      runner.h = targetH;

      const jHeld = EG.input.isAction() || EG.input.isUp();
      if (jHeld && !prevJump) buffer = JUMP_BUFFER;
      if (!jHeld && prevJump && runner.vy < 0) runner.vy *= 0.55;
      prevJump = jHeld;

      if (runner.onGround) coyote = COYOTE; else coyote = Math.max(0, coyote - dt);
      if (buffer > 0) buffer -= dt;

      if (buffer > 0 && (runner.onGround || coyote > 0)) {{
        runner.vy = -780; runner.onGround = false; coyote = 0; buffer = 0;
        EG.sfx.jump(); EG.fx.burst(runner.x + 15, GROUND, P.primary, 6, 100);
      }}
      runner.vy = Math.min(1300, runner.vy + 2250 * dt);
      runner.y += runner.vy * dt;
      if (runner.y >= GROUND - runner.h) {{
        if (!runner.onGround) EG.fx.burst(runner.x + 15, GROUND, P.muted, 5, 75);
        runner.y = GROUND - runner.h; runner.vy = 0; runner.onGround = true;
      }}

      spawnT -= dt;
      if (spawnT <= 0) {{
        const aerial = Math.random() < 0.32 && g.time > 4;
        if (aerial) {{
          obstacles.push({{ x: W + 40, y: GROUND - 56, w: 36, h: 24, kind: 'drone' }});
        }} else {{
          const h = EG.rng.range(30, 52);
          obstacles.push({{ x: W + 40, y: GROUND - h, w: EG.rng.range(22, 34), h, kind: 'spike' }});
          for (let c = -1; c <= 1; c++) {{
            coins.push({{ x: W + 55 + c * 32, y: GROUND - h - 55 + Math.abs(c) * 14, r: 8, taken: false }});
          }}
        }}
        spawnT = Math.max(0.72, 460 / speed + EG.rng.range(-0.15, 0.35));
      }}

      const box = {{ x: runner.x + 4, y: runner.y + 4, w: runner.w - 8, h: runner.h - 6 }};
      for (let i = obstacles.length - 1; i >= 0; i--) {{
        const o = obstacles[i];
        o.x -= speed * dt;
        if (EG.phys.aabb(box, o)) {{
          EG.sfx.hurt(); EG.camera.shake(10); EG.fx.burst(runner.x + 15, runner.y + 20, P.danger, 20, 220);
          g.gameOver(); return;
        }}
        if (o.x + o.w < -40) obstacles.splice(i, 1);
      }}
      for (let i = coins.length - 1; i >= 0; i--) {{
        const c = coins[i];
        c.x -= speed * dt;
        if (!c.taken && EG.phys.circleRect(c.x, c.y, c.r, runner)) {{
          c.taken = true; g.addScore(30); EG.sfx.coin(); EG.fx.burst(c.x, c.y, P.accent, 8, 120);
        }}
        if (c.x < -30 || c.taken) coins.splice(i, 1);
      }}
    }},
    draw(ctx, g) {{
      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, P.bg); sky.addColorStop(1, P.bg2);
      ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      ctx.fillStyle = P.surface; ctx.fillRect(0, GROUND, W, H - GROUND);
      ctx.fillStyle = P.primary; ctx.fillRect(0, GROUND, W, 3);
      for (const c of coins) {{ ctx.fillStyle = P.accent; ctx.beginPath(); ctx.arc(c.x, c.y, c.r, 0, Math.PI * 2); ctx.fill(); }}
      for (const o of obstacles) {{
        ctx.fillStyle = o.kind === 'drone' ? P.secondary : P.danger;
        ctx.fillRect(o.x, o.y, o.w, o.h);
      }}
      ctx.fillStyle = P.primary; ctx.fillRect(runner.x, runner.y, runner.w, runner.h);
      ctx.fillStyle = P.text; ctx.fillRect(runner.x + runner.w - 10, runner.y + 6, 6, 6);
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'DIST', value: g.score, color: P.text }},
        {{ label: 'SPEED', value: Math.round(speed) + 'px/s', color: P.primary }},
        {{ label: 'BEST', value: g.best, color: P.accent }}
      ], P);
    }}
  }});
    """)


def synth_flappy(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  let drone, pipes, orbs, spawnT, prevFlap;

  EG.create({{
    title: {js_t},
    subtitle: 'Tap or press Space to fly through glowing gates',
    controlsHint: 'Space / Up / Click / Tap flap · P pause · R restart',
    width: W, height: H, palette: P, touchMode: 'tap',
    init(g) {{
      drone = {{ x: 120, y: H * 0.45, vy: 0, r: 13, tilt: 0 }};
      pipes = []; orbs = []; spawnT = 0.6; prevFlap = false;
    }},
    update(dt, g) {{
      const flap = EG.input.isAction() || EG.input.isUp();
      if (flap && !prevFlap) {{
        drone.vy = -510;
        EG.sfx.jump();
        EG.fx.burst(drone.x - 10, drone.y + 4, P.primary, 7, 120);
      }}
      prevFlap = flap;

      drone.vy = Math.min(880, drone.vy + 1650 * dt);
      drone.y += drone.vy * dt;
      drone.tilt = EG.phys.clamp(drone.vy / 650, -0.5, 1.0);

      if (drone.y - drone.r < 0 || drone.y + drone.r > H) {{
        EG.sfx.hurt(); EG.camera.shake(8); g.gameOver(); return;
      }}

      const scroll = Math.min(310, 210 + g.score * 2.5);
      spawnT -= dt;
      if (spawnT <= 0) {{
        const gap = Math.max(150, 200 - g.score * 1.1);
        const top = EG.rng.range(70, H - gap - 70);
        pipes.push({{ x: W + 20, w: 54, top, gap, passed: false }});
        if (Math.random() < 0.35) orbs.push({{ x: W + 47, y: top + gap / 2, r: 9, taken: false }});
        spawnT = 1.55;
      }}

      for (let i = pipes.length - 1; i >= 0; i--) {{
        const p = pipes[i];
        p.x -= scroll * dt;
        if (!p.passed && p.x + p.w < drone.x) {{
          p.passed = true; g.addScore(1); EG.sfx.combo(g.score % 8);
        }}
        if (EG.phys.circleRect(drone.x, drone.y, drone.r, {{ x: p.x, y: 0, w: p.w, h: p.top }}) ||
            EG.phys.circleRect(drone.x, drone.y, drone.r, {{ x: p.x, y: p.top + p.gap, w: p.w, h: H - p.top - p.gap }})) {{
          EG.sfx.hurt(); EG.camera.shake(9); EG.fx.burst(drone.x, drone.y, P.danger, 18, 220);
          g.gameOver(); return;
        }}
        if (p.x + p.w < -20) pipes.splice(i, 1);
      }}
      for (let i = orbs.length - 1; i >= 0; i--) {{
        const o = orbs[i];
        o.x -= scroll * dt;
        if (!o.taken && EG.phys.dist(drone.x, drone.y, o.x, o.y) < drone.r + o.r) {{
          o.taken = true; g.addScore(3); EG.sfx.pickup();
          EG.fx.burst(o.x, o.y, P.accent, 10, 140); EG.fx.text('+3', o.x, o.y - 10, P.accent);
        }}
        if (o.x < -20 || o.taken) orbs.splice(i, 1);
      }}
    }},
    draw(ctx, g) {{
      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, P.bg); sky.addColorStop(1, P.bg2);
      ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);
      EG.gfx.bgGrid(ctx, W, H, 48, 'rgba(56,189,248,0.06)', g.time * 90, 0);
      EG.camera.begin(ctx);
      for (const p of pipes) {{
        ctx.fillStyle = P.surface; ctx.fillRect(p.x, 0, p.w, p.top);
        ctx.fillRect(p.x, p.top + p.gap, p.w, H - p.top - p.gap);
        ctx.fillStyle = P.primary; ctx.fillRect(p.x - 3, p.top - 10, p.w + 6, 10);
        ctx.fillRect(p.x - 3, p.top + p.gap, p.w + 6, 10);
      }}
      for (const o of orbs) {{ ctx.fillStyle = P.accent; ctx.beginPath(); ctx.arc(o.x, o.y, o.r, 0, Math.PI * 2); ctx.fill(); }}
      ctx.save(); ctx.translate(drone.x, drone.y); ctx.rotate(drone.tilt);
      ctx.fillStyle = P.text; ctx.beginPath(); ctx.ellipse(0, 0, 17, 11, 0, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = P.primary; ctx.beginPath(); ctx.arc(6, -2, 5, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = P.accent; ctx.fillRect(-16, -3, 7, 6);
      ctx.restore();
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'SCORE', value: g.score, color: P.text }},
        {{ label: 'BEST', value: g.best, color: P.accent }}
      ], P);
    }}
  }});
    """)


def synth_racing(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  const CX = W / 2, CY = H / 2, RX = 330, RY = 210, TRACK_W = 115;
  let car, rival, driftCharge, boostT, nextCp, lap;

  function onTrack(x, y) {{
    const nx = (x - CX) / RX, ny = (y - CY) / RY;
    const d = Math.hypot(nx, ny);
    return d >= 0.72 && d <= 1.28;
  }}

  EG.create({{
    title: {js_t},
    subtitle: 'Hold Space in corners to charge a Drift Boost · 3 Laps',
    controlsHint: 'W/S accel/brake · A/D steer · Space drift · P pause · R restart',
    width: W, height: H, palette: P, touchMode: 'dpad',
    init(g) {{
      car = {{ x: CX, y: CY - RY, vx: 0, vy: 0, angle: 0, speed: 0 }};
      rival = {{ ang: -Math.PI / 2 - 0.15, speed: 0.92 }};
      driftCharge = 0; boostT = 0; nextCp = 1; lap = 1;
    }},
    update(dt, g) {{
      const accel = EG.input.isUp() ? 1 : (EG.input.isDownDir() ? -0.6 : 0);
      const steer = (EG.input.isRight() ? 1 : 0) - (EG.input.isLeft() ? 1 : 0);
      const handbrake = EG.input.isAction();

      if (boostT > 0) boostT -= dt;
      const top = boostT > 0 ? 540 : (onTrack(car.x, car.y) ? 400 : 210);
      if (accel !== 0) car.speed += accel * 520 * dt;
      else car.speed *= Math.pow(0.25, dt);
      car.speed = EG.phys.clamp(car.speed, -140, top);

      const turnRate = (handbrake ? 3.5 : 2.5) * EG.phys.clamp(Math.abs(car.speed) / 140, 0.25, 1.1);
      car.angle += steer * turnRate * (car.speed >= 0 ? 1 : -1) * dt;

      const grip = handbrake ? 0.06 : 0.16;
      const fx = Math.cos(car.angle) * car.speed, fy = Math.sin(car.angle) * car.speed;
      car.vx = EG.phys.lerp(car.vx, fx, Math.min(1, dt * grip * 60));
      car.vy = EG.phys.lerp(car.vy, fy, Math.min(1, dt * grip * 60));
      car.x = EG.phys.clamp(car.x + car.vx * dt, 30, W - 30);
      car.y = EG.phys.clamp(car.y + car.vy * dt, 64, H - 30);

      if (handbrake && Math.abs(steer) > 0 && car.speed > 180) {{
        driftCharge += dt;
        EG.fx.trail(car.x, car.y, P.muted, 4, 0.35);
      }} else if (driftCharge >= 0.65) {{
        boostT = 1.1; car.speed = 540; driftCharge = 0;
        EG.sfx.powerup(); EG.fx.burst(car.x, car.y, P.accent, 14, 180); EG.camera.zoomPunch(0.03);
      }} else {{
        driftCharge = 0;
      }}

      rival.ang += rival.speed * dt;
      const trackAng = Math.atan2((car.y - CY) / RY, (car.x - CX) / RX);
      const q = (trackAng < 0 ? trackAng + Math.PI * 2 : trackAng);
      if (nextCp === 1 && q > 0.2 && q < 1.6) nextCp = 2;
      else if (nextCp === 2 && q > 2.2 && q < 3.8) nextCp = 3;
      else if (nextCp === 3 && q > 4.2 && q < 5.6) {{
        nextCp = 1; lap++; g.addScore(500); EG.sfx.combo(lap);
        EG.fx.text('LAP ' + Math.min(3, lap) + '/3', car.x, car.y - 24, P.accent);
        if (lap > 3) g.win();
      }}
      g.addScore(Math.round(Math.max(0, car.speed) * dt * 0.05));
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.camera.begin(ctx);
      ctx.strokeStyle = P.surface; ctx.lineWidth = TRACK_W;
      ctx.beginPath(); ctx.ellipse(CX, CY, RX, RY, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.strokeStyle = P.primary; ctx.lineWidth = 2; ctx.setLineDash([14, 14]);
      ctx.beginPath(); ctx.ellipse(CX, CY, RX, RY, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = P.text; ctx.fillRect(CX - 3, CY - RY - TRACK_W / 2, 6, TRACK_W);

      const rx = CX + Math.cos(rival.ang) * (RX + 18), ry = CY + Math.sin(rival.ang) * (RY + 18);
      ctx.save(); ctx.translate(rx, ry); ctx.rotate(rival.ang + Math.PI / 2);
      ctx.fillStyle = P.danger; ctx.fillRect(-14, -8, 28, 16); ctx.restore();

      ctx.save(); ctx.translate(car.x, car.y); ctx.rotate(car.angle);
      ctx.fillStyle = boostT > 0 ? P.accent : P.primary; ctx.fillRect(-15, -9, 30, 18);
      ctx.fillStyle = P.bg; ctx.fillRect(2, -6, 8, 12);
      ctx.restore();
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'LAP', value: Math.min(3, lap) + '/3', color: P.primary }},
        {{ label: 'SPD', value: Math.round(Math.abs(car.speed)), color: P.text }},
        {{ label: 'SCORE', value: g.score, color: P.accent }}
      ], P);
    }}
  }});
    """)


def synth_adventure(bp: GameBlueprint, title: str | None = None) -> str:
    t = title or bp.title
    js_t = _js_str(t)
    pal = bp.to_runtime_palette_js()
    return wrap_eg_document(bp, t, f"""
  const P = {pal};
  const W = {bp.canvas_width}, H = {bp.canvas_height};
  let heroSpr, slimeSpr, walls, hero, slimes, keysLoot, chest, slashT, dashCd;

  EG.create({{
    title: {js_t},
    subtitle: 'Collect 3 keys and unlock the vault chest',
    controlsHint: 'WASD move · Space/Click sword slash · Shift dash · P pause',
    width: W, height: H, palette: P, touchMode: 'dpad',
    init(g) {{
      if (!heroSpr) {{
        heroSpr = EG.gfx.sprite(['.PP.', 'PWWP', 'PPPP', '.PP.'], {{ P: P.primary, W: '#ffffff' }}, 6);
        slimeSpr = EG.gfx.sprite(['.DD.', 'DDDD', 'DWWD', 'DDDD'], {{ D: P.danger, W: '#ffffff' }}, 6);
      }}
      walls = [
        {{ x: 0, y: 0, w: W, h: 48 }}, {{ x: 0, y: H - 24, w: W, h: 24 }},
        {{ x: 0, y: 0, w: 24, h: H }}, {{ x: W - 24, y: 0, w: 24, h: H }},
        {{ x: 200, y: 150, w: 120, h: 28 }}, {{ x: 520, y: 150, w: 120, h: 28 }},
        {{ x: 200, y: 380, w: 120, h: 28 }}, {{ x: 520, y: 380, w: 120, h: 28 }}
      ];
      hero = {{ x: 100, y: H / 2, w: 24, h: 24, vx: 0, vy: 0, dirX: 1, dirY: 0, hp: 5, invuln: 0, keys: 0 }};
      slimes = [
        {{ x: 380, y: 140, w: 24, h: 24, hp: 2, invuln: 0 }},
        {{ x: 460, y: 420, w: 24, h: 24, hp: 2, invuln: 0 }},
        {{ x: 680, y: 260, w: 24, h: 24, hp: 3, invuln: 0 }}
      ];
      keysLoot = [{{ x: 120, y: 110, taken: false }}, {{ x: 740, y: 110, taken: false }}, {{ x: 740, y: 480, taken: false }}];
      chest = {{ x: W / 2 - 16, y: H / 2 - 16, w: 32, h: 28 }};
      slashT = 0; dashCd = 0;
    }},
    update(dt, g) {{
      if (hero.invuln > 0) hero.invuln -= dt;
      if (dashCd > 0) dashCd -= dt;
      const ax = EG.input.axis();
      if (ax.x || ax.y) {{ hero.dirX = ax.x; hero.dirY = ax.y; }}
      const spd = EG.input.justDash() && dashCd <= 0 ? (dashCd = 0.7, EG.sfx.dash(), 620) : 210;
      hero.vx = ax.x * spd; hero.vy = ax.y * spd;
      EG.phys.moveAndSlide(hero, walls, dt, {{ w: W }});

      if (slashT > 0) slashT -= dt;
      if (EG.input.justAction() && slashT <= 0) {{
        slashT = 0.16; EG.sfx.laser();
        const sx = hero.x + 12 + hero.dirX * 30, sy = hero.y + 12 + hero.dirY * 30;
        EG.fx.ring(sx, sy, P.primary, 28, 0.16);
        for (let i = slimes.length - 1; i >= 0; i--) {{
          const s = slimes[i];
          if (EG.phys.dist(sx, sy, s.x + 12, s.y + 12) < 38) {{
            s.hp--; EG.sfx.hit(); EG.fx.hitstop(0.045); EG.camera.shake(5);
            s.x += hero.dirX * 26; s.y += hero.dirY * 26;
            if (s.hp <= 0) {{
              g.addScore(150); EG.sfx.explosion(); EG.fx.burst(s.x + 12, s.y + 12, P.danger, 14, 180);
              slimes.splice(i, 1);
            }}
          }}
        }}
      }}

      for (const s of slimes) {{
        const a = EG.phys.angle(s.x, s.y, hero.x, hero.y);
        s.vx = Math.cos(a) * 82; s.vy = Math.sin(a) * 82;
        EG.phys.moveAndSlide(s, walls, dt, {{ w: W }});
        if (hero.invuln <= 0 && EG.phys.aabb(hero, s)) {{
          hero.hp--; hero.invuln = 0.9; EG.sfx.hurt(); EG.camera.shake(8);
          if (hero.hp <= 0) {{ g.gameOver(); return; }}
        }}
      }}
      for (const k of keysLoot) {{
        if (!k.taken && EG.phys.dist(hero.x + 12, hero.y + 12, k.x, k.y) < 26) {{
          k.taken = true; hero.keys++; g.addScore(100); EG.sfx.pickup();
          EG.fx.burst(k.x, k.y, P.accent, 12, 140); EG.fx.text('KEY ' + hero.keys + '/3', k.x, k.y - 12, P.accent);
        }}
      }}
      if (hero.keys >= 3 && EG.phys.aabb(hero, chest)) {{
        g.addScore(500); EG.fx.burst(chest.x + 16, chest.y + 14, P.success, 32, 240);
        g.win();
      }}
    }},
    draw(ctx, g) {{
      ctx.fillStyle = P.bg; ctx.fillRect(0, 0, W, H);
      EG.gfx.bgGrid(ctx, W, H, 40, 'rgba(148,163,184,0.07)');
      EG.camera.begin(ctx);
      ctx.fillStyle = P.surface;
      for (const w of walls) ctx.fillRect(w.x, w.y, w.w, w.h);
      ctx.fillStyle = hero.keys >= 3 ? P.success : P.muted;
      ctx.fillRect(chest.x, chest.y, chest.w, chest.h);
      for (const k of keysLoot) {{
        if (!k.taken) {{ ctx.fillStyle = P.accent; ctx.beginPath(); ctx.arc(k.x, k.y, 9, 0, Math.PI * 2); ctx.fill(); }}
      }}
      for (const s of slimes) EG.gfx.drawSprite(ctx, slimeSpr, s.x + 12, s.y + 12);
      if (!(hero.invuln > 0 && Math.floor(g.time * 18) % 2 === 0)) EG.gfx.drawSprite(ctx, heroSpr, hero.x + 12, hero.y + 12);
      if (slashT > 0) {{
        ctx.strokeStyle = P.accent; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(hero.x + 12 + hero.dirX * 22, hero.y + 12 + hero.dirY * 22, 20, 0, Math.PI * 2); ctx.stroke();
      }}
      EG.fx.draw(ctx);
      EG.camera.end(ctx);
      EG.ui.hud(ctx, W, [
        {{ label: 'HP', value: '♥'.repeat(Math.max(0, hero.hp)), color: P.danger }},
        {{ label: 'KEYS', value: hero.keys + '/3', color: P.accent }},
        {{ label: 'SCORE', value: g.score, color: P.text }}
      ], P);
    }}
  }});
    """)
