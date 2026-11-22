#!/usr/bin/env python3
"""Winter Night - yazılar akar, bir çam ağacına dönüşür; kar yağar, hediyeler belirir.

Gereksinim:  py -m pip install pygame numpy
Çalıştırma:  py yazi_agaci_pygame.py     (çıkmak için ESC veya pencereyi kapat)
"""
import math
import random
import sys

import numpy as np
import pygame

WIN_W, WIN_H = 960, 640
CELL_W, CELL_H = 12, 16
COLS, ROWS = WIN_W // CELL_W, WIN_H // CELL_H      # 80 x 40 hücre
FPS = 30

SRC = "NOEL NOEL MERRY CHRISTMAS 2026 MUTLU YILLAR KAR YAGAR YILDIZ ISIK AGAC "
L = len(SRC)
CAPTION = "M E R R Y   C H R I S T M A S   2 0 2 6"

DISSOLVE_T = 1.5    # önceki ağacın dağılması (sn)
FLOW_T = 4.0        # sadece akan yazılar (sn)
FORM_T = 6.0        # yazılar ağaca kilitlenir (sn)
HOLD_T = 7.0        # ağaç durur, her şey akmaya devam eder (sn)
CYCLE = FLOW_T + FORM_T + HOLD_T

HEAD = (235, 255, 235)
TRAIL = [(160, 255, 160), (95, 235, 115), (45, 195, 85), (25, 150, 65),
         (18, 110, 50), (12, 80, 38)]
FOLIAGE = [(40, 190, 80), (60, 220, 100), (90, 240, 120), (130, 255, 150), (170, 255, 180)]
FLICKER = [(90, 240, 120), (255, 240, 150), (255, 255, 255)]
GOLD = (255, 207, 70)
BRIGHT_GOLD = (255, 240, 150)
RED = (235, 45, 55)
BROWN = (120, 75, 40)
ORN = [(235, 45, 55), (255, 207, 70), (70, 150, 255), (220, 90, 230)]
GIFT_COLS = [(235, 45, 55), (60, 140, 255), (60, 200, 90)]
SNOW_COL = (235, 240, 255)

# Ağaç katmanları: (üst, alt, en geniş yarıçap) — yükseklik oranı 0..1
TIERS = [(0.00, 0.36, 0.26), (0.18, 0.60, 0.40), (0.40, 0.82, 0.52), (0.62, 1.00, 0.60)]

_font = None
_gcache = {}


def glyph(ch, col):
    key = (ch, col)
    s = _gcache.get(key)
    if s is None:
        s = _font.render(ch, True, col)
        _gcache[key] = s
    return s


def build_background():
    """Gece gökyüzü, yıldızlar, şehir siluети ve kar yüzeyi (bir kez çizilir)."""
    rng = np.random.default_rng(7)
    y = np.linspace(0, 1, WIN_H)[:, None]
    top = np.array([6, 10, 34], dtype=float)
    bot = np.array([30, 50, 105], dtype=float)
    grad = top + (bot - top) * y                        # WIN_H x 3
    arr = np.repeat(grad[:, None, :], WIN_W, axis=1)    # WIN_H x WIN_W x 3
    arr += rng.normal(0, 2, arr.shape)                  # hafif gürültü
    surf = pygame.surfarray.make_surface(np.clip(arr, 0, 255).swapaxes(0, 1).astype(np.uint8))

    # yıldızlar
    for _ in range(140):
        x, yy = rng.integers(0, WIN_W), rng.integers(0, WIN_H // 2)
        b = int(rng.integers(120, 255))
        surf.set_at((int(x), int(yy)), (b, b, min(255, b + 20)))

    # şehir siluети
    ground = WIN_H - 70
    x = 0
    while x < WIN_W:
        bw = random.randint(28, 60)
        bh = random.randint(60, 190)
        pygame.draw.rect(surf, (8, 14, 40), (x, ground - bh, bw, bh + 70))
        for wy in range(ground - bh + 8, ground - 8, 12):
            for wx in range(x + 5, x + bw - 5, 9):
                if random.random() < 0.35:
                    pygame.draw.rect(surf, (255, 215, 110), (wx, wy, 3, 4))
        x += bw + random.randint(0, 6)

    return surf


def build_tree():
    th = int(ROWS * 0.68)                       # yaprak alanı yüksekliği
    top = 3
    maxhalf = min(COLS // 2 - 6, int(th * 0.9))
    cx = COLS // 2

    rr, cc = np.mgrid[0:ROWS, 0:COLS]
    f = (rr - top) / max(1, th - 1)
    hw = np.full((ROWS, COLS), -1.0)
    for a, b, mw in TIERS:
        m = (f >= a) & (f <= b)
        hw = np.where(m, np.maximum(hw, mw * (f - a) / (b - a)), hw)
    half = np.rint(np.clip(hw, 0, None) * maxhalf).astype(int)
    leaf = (rr >= top) & (rr < top + th) & (hw >= 0) & (np.abs(cc - cx) <= half)
    lock = np.clip(0.8 * f + 0.2 * np.random.rand(ROWS, COLS), 0, 1)
    dis = np.random.rand(ROWS, COLS)

    cells = []  # (r, c, tür, kilitlenme, dağılma)
    for r, c in zip(*np.nonzero(leaf)):
        kind = "orn" if random.random() < 0.05 else "leaf"
        cells.append((int(r), int(c), kind, float(lock[r, c]), float(dis[r, c])))
    for r in range(top + th, top + th + 3):          # gövde
        for c in (cx - 1, cx, cx + 1):
            cells.append((r, c, "trunk", 0.85, random.random()))
    cells.append((top - 1, cx, "star", 0.0, 1.0))    # yıldız
    cells.append((top - 1, cx - 1, "glow", 0.0, 1.0))
    cells.append((top - 1, cx + 1, "glow", 0.0, 1.0))

    # hediyeler: (satır, sütun, genişlik, yükseklik, renk, belirme anı)
    gy = top + th
    gifts = [
        (gy - 1, cx - int(maxhalf * 0.95), 8, 3, GIFT_COLS[0], 0.70),
        (gy - 1, cx + int(maxhalf * 0.35), 6, 3, GIFT_COLS[1], 0.80),
        (gy, cx + int(maxhalf * 0.85), 6, 2, GIFT_COLS[2], 0.90),
    ]
    return cells, gifts


class Stream:
    """Tek bir düşen yazı akıntısı (hücre sütununda)."""

    def __init__(self, c, initial=False):
        self.c = c
        self.reset(initial)

    def reset(self, initial=False):
        self.len = random.randint(6, 26)
        self.speed = random.uniform(9, 20)           # satır/sn
        self.off = random.randrange(L)
        self.y = random.uniform(0, ROWS) if initial else -self.len
        self.wait = 0.0 if initial else random.uniform(0, 2.5)

    def update(self, dt):
        if self.wait > 0:
            self.wait -= dt
            return
        self.y += self.speed * dt
        if self.y - self.len > ROWS:
            self.reset()


class Snow:
    def __init__(self, n):
        self.x = np.random.uniform(0, WIN_W, n)
        self.y = np.random.uniform(0, WIN_H, n)
        self.v = np.random.uniform(35, 80, n)
        self.ph = np.random.uniform(0, 6.28, n)
        self.r = np.random.choice([1, 1, 2], n)

    def update(self, dt, t):
        self.y += self.v * dt
        self.x += np.sin(t + self.ph) * 18 * dt
        wrap = self.y > WIN_H
        self.y[wrap] = -2
        self.x[wrap] = np.random.uniform(0, WIN_W, wrap.sum())


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 2


def draw_cells(screen, ch, colr):
    for r in range(ROWS):
        row_ch = ch[r]
        row_col = colr[r]
        for c in range(COLS):
            if row_ch[c] is not None:
                s = glyph(row_ch[c], row_col[c])
                x = c * CELL_W + (CELL_W - s.get_width()) // 2
                y = r * CELL_H + (CELL_H - s.get_height()) // 2
                screen.blit(s, (x, y))


def frame(screen, st, t, dt):
    cyc = t % CYCLE
    ch = [[None] * COLS for _ in range(ROWS)]
    colr = [[None] * COLS for _ in range(ROWS)]

    # 1) akan yazılar
    for s in st["streams"]:
        s.update(dt)
        head = int(s.y)
        for k in range(s.len):
            r = head - k
            if 0 <= r < ROWS:
                ch[r][s.c] = SRC[(s.off + r) % L]
                colr[r][s.c] = HEAD if k == 0 else TRAIL[min(k // 3, len(TRAIL) - 1)]

    # 2) ağaç
    pl = min(max((cyc - FLOW_T) / FORM_T, 0.0), 1.0)
    for r, c, kind, lock, rnd in st["cells"]:
        locked = True
        if cyc < DISSOLVE_T:                        # önceki ağaç dağılıyor
            if rnd <= cyc / DISSOLVE_T:
                continue
        elif cyc < FLOW_T:
            continue
        elif cyc < FLOW_T + FORM_T:                 # yazılar kilitleniyor
            if pl < lock - 0.12:
                continue
            locked = pl >= lock

        if not locked:                              # kilitlenmeden önce titreşim
            ch[r][c] = SRC[random.randrange(L)]
            colr[r][c] = random.choice(FLICKER)
            continue

        if kind == "leaf":
            ch[r][c] = SRC[(c * 5 + r * 3) % L]
            colr[r][c] = FOLIAGE[(c + r + int(t * 6)) % len(FOLIAGE)]
        elif kind == "orn":
            ch[r][c] = "o"
            colr[r][c] = ORN[(c * 7 + r * 3 + int(t * 2)) % len(ORN)]
        elif kind == "trunk":
            ch[r][c], colr[r][c] = "#", BROWN
        elif kind == "glow":
            ch[r][c], colr[r][c] = "+", GOLD
        else:
            ch[r][c] = "*"
            colr[r][c] = BRIGHT_GOLD if int(t * 2) % 2 else GOLD

    # 3) hediyeler
    if cyc >= FLOW_T:
        for r0, c0, w, h, col, when in st["gifts"]:
            if pl < when:
                continue
            for dy in range(h):
                for dx in range(w):
                    r, c = r0 + dy, c0 + dx
                    if not (0 <= r < ROWS and 0 <= c < COLS):
                        continue
                    if dy == 0:
                        ch[r][c], colr[r][c] = "=", GOLD
                    elif dx == w // 2:
                        ch[r][c], colr[r][c] = "|", GOLD
                    else:
                        ch[r][c], colr[r][c] = "#", col

    # 4) başlık
    if cyc >= FLOW_T + FORM_T:
        x0 = max(0, (COLS - len(CAPTION)) // 2)
        for i, letter in enumerate(CAPTION):
            if letter != " " and x0 + i < COLS:
                ch[ROWS - 1][x0 + i] = letter
                colr[ROWS - 1][x0 + i] = BRIGHT_GOLD

    # çizim: arka plan, kar, hücreler
    screen.blit(st["bg"], (0, 0))
    st["snow"].update(dt, t)
    for x, y, r in zip(st["snow"].x, st["snow"].y, st["snow"].r):
        pygame.draw.circle(screen, SNOW_COL, (int(x), int(y)), int(r))
    draw_cells(screen, ch, colr)


def make_state():
    cells, gifts = build_tree()
    return {
        "bg": build_background(),
        "cells": cells,
        "gifts": gifts,
        "streams": [Stream(c, initial=True) for c in range(COLS) if random.random() < 0.6],
        "snow": Snow(120),
    }


def init_font():
    global _font
    _font = pygame.font.SysFont("consolas,couriernew,courier", 14, bold=True)


def main():
    pygame.init()
    pygame.display.set_caption("Winter Night")
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    init_font()
    st = make_state()
    clock = pygame.time.Clock()
    t = 0.0
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.1)
        t += dt
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                running = False
        frame(screen, st, t, dt)
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    sys.exit(main())
