#!/usr/bin/env python3
"""Yazılar akar, sonra bir çam ağacına dönüşür; kar yağar, hediyeler belirir.

Çalıştırma: python yazi_agaci.py   (çıkmak için Ctrl+C)
Python 3.7+ yeterli, ek kütüphane gerekmez.
"""
import math
import os
import random
import shutil
import sys
import time

if os.name == "nt":
    os.system("")  # Windows konsolunda ANSI renk kodlarını açar

SRC = "NOEL NOEL MERRY CHRISTMAS 2026 MUTLU YILLAR KAR YAGAR YILDIZ ISIK AGAC "
L = len(SRC)
CAPTION = "M E R R Y   C H R I S T M A S   2 0 2 6"

FPS = 24
DISSOLVE_T = 1.5   # önceki ağacın dağılması (sn)
FLOW_T = 4.0       # sadece akan yazılar (sn)
FORM_T = 6.0       # yazılar ağaca kilitlenir (sn)
HOLD_T = 7.0       # ağaç durur, her şey akmaya devam eder (sn)
CYCLE = FLOW_T + FORM_T + HOLD_T


def c(n):
    return f"\033[38;5;{n}m"


RESET = "\033[0m"
HEAD = c(255)
TRAIL = [c(n) for n in (194, 154, 118, 82, 46, 40, 34, 28, 22, 22)]
FOLIAGE = [c(n) for n in (22, 28, 29, 34, 35, 40, 46)]
FLICKER = [c(46), c(118), c(255)]
GOLD, RED, BROWN = c(220), c(196), c(94)
ORN = [c(196), c(220), c(39), c(201)]
SKY = c(24)
SKY_WIN = c(226)
SNOW = [c(255), c(117), c(252)]
GIFT_COLS = [c(196), c(33), c(40)]

# Ağaç katmanları: (üst, alt, en geniş yarıçap) — yükseklik oranı 0..1
TIERS = [(0.00, 0.36, 0.26), (0.18, 0.60, 0.40), (0.40, 0.82, 0.52), (0.62, 1.00, 0.60)]


def halfwidth(f):
    w = -1.0
    for top, bot, mw in TIERS:
        if top <= f <= bot:
            w = max(w, mw * (f - top) / (bot - top))
    return w


def build_scene(W, H):
    th = int(H * 0.64)                      # yaprak alanı yüksekliği
    top = 3                                 # ağacın en üst satırı
    maxhalf = max(3, min(W // 2 - 6, int(th * 0.85)))
    cx = W // 2

    cells = {}
    for r in range(th):
        f = r / max(1, th - 1)
        hw = halfwidth(f)
        if hw < 0:
            continue
        h = round(hw * maxhalf)
        for x in range(cx - h, cx + h + 1):
            thr = 0.8 * f + 0.2 * random.random()
            kind = "orn" if random.random() < 0.05 else "leaf"
            cells[(x, top + r)] = (kind, thr, random.random())

    bottom = top + th + 2
    for r in range(th, th + 3):             # gövde
        for x in (cx - 1, cx, cx + 1):
            cells[(x, top + r)] = ("trunk", 0.85, random.random())
    cells[(cx, top - 1)] = ("star", 0.0, 1.0)           # yıldız
    cells[(cx - 1, top - 1)] = ("glow", 0.0, 1.0)
    cells[(cx + 1, top - 1)] = ("glow", 0.0, 1.0)

    # hediyeler: (x, y, genişlik, yükseklik, renk, belirme anı 0..1)
    gy = bottom - 2
    gifts = [
        (cx - int(maxhalf * 0.95), gy, 8, 3, GIFT_COLS[0], 0.70),
        (cx + int(maxhalf * 0.35), gy, 6, 3, GIFT_COLS[1], 0.80),
        (cx + int(maxhalf * 0.85), gy + 1, 6, 2, GIFT_COLS[2], 0.90),
    ]

    # şehir silueti (alt kısım)
    ground = H - 3
    sky = {}
    x = 0
    while x < W:
        bw = random.randint(4, 9)
        bh = random.randint(2, 7)
        for xx in range(x, min(W, x + bw)):
            for yy in range(ground - bh, ground):
                if 0 <= yy < H:
                    sky[(xx, yy)] = (random.random() < 0.12)
        x += bw + random.randint(0, 2)

    snow = [
        {"x": random.uniform(0, W), "y": random.uniform(0, H),
         "v": random.uniform(2.5, 6.0), "d": random.uniform(-0.6, 0.6),
         "ch": random.choice("*.+"), "ph": random.uniform(0, 6.28)}
        for _ in range(max(25, W // 2))
    ]
    return {"cells": cells, "gifts": gifts, "sky": sky, "snow": snow,
            "W": W, "H": H, "cx": cx, "top": top}


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 2


class Stream:
    """Tek bir düşen yazı akıntısı."""

    def __init__(self, x, H, initial=False):
        self.x = x
        self.reset(H, initial)

    def reset(self, H, initial=False):
        self.len = random.randint(5, max(6, (2 * H) // 3))
        self.speed = random.uniform(8, 18)
        self.off = random.randrange(L)
        self.y = random.uniform(0, H) if initial else -self.len
        self.wait = 0.0 if initial else random.uniform(0, 2.5)

    def update(self, dt, H):
        if self.wait > 0:
            self.wait -= dt
            return
        self.y += self.speed * dt
        if self.y - self.len > H:
            self.reset(H)


def draw_sky(grid, scene):
    for (x, y), win in scene["sky"].items():
        grid[y][x] = ("+", SKY_WIN) if win else ("#", SKY)


def draw_streams(grid, streams, dt, H, W):
    for s in streams:
        s.update(dt, H)
        head = int(s.y)
        for k in range(s.len):
            yy = head - k
            if 0 <= yy < H and 0 <= s.x < W:
                col = HEAD if k == 0 else TRAIL[min(k // 3, len(TRAIL) - 1)]
                grid[yy][s.x] = (SRC[(s.off + yy) % L], col)


def draw_snow(grid, scene, dt, t):
    W, H = scene["W"], scene["H"]
    for f in scene["snow"]:
        f["y"] += f["v"] * dt
        f["x"] += (f["d"] + 0.5 * math.sin(t + f["ph"])) * dt * 3
        if f["y"] >= H:
            f["y"] = -1
            f["x"] = random.uniform(0, W)
        x, y = int(f["x"]) % W, int(f["y"])
        if 0 <= y < H:
            grid[y][x] = (f["ch"], random.choice(SNOW))


def draw_tree(grid, scene, cyc, t):
    W, H = scene["W"], scene["H"]
    pl = min(max((cyc - FLOW_T) / FORM_T, 0.0), 1.0)
    for (x, y), (kind, thr, rnd) in scene["cells"].items():
        if not (0 <= x < W and 0 <= y < H):
            continue
        locked = True
        if cyc < DISSOLVE_T:                       # önceki ağaç dağılıyor
            if rnd <= cyc / DISSOLVE_T:
                continue
        elif cyc < FLOW_T:
            continue
        elif cyc < FLOW_T + FORM_T:                # yazılar ağaca kilitleniyor
            if pl < thr - 0.12:
                continue
            locked = pl >= thr

        if not locked:                             # kilitlenmeden önce titreşim
            grid[y][x] = (SRC[random.randrange(L)], random.choice(FLICKER))
            continue

        if kind == "leaf":
            ch = SRC[(x * 5 + y * 3) % L]
            col = FOLIAGE[(x + y + int(t * 6)) % len(FOLIAGE)]
        elif kind == "orn":
            ch = "o"
            col = ORN[(x * 7 + y * 3 + int(t * 2)) % len(ORN)]
        elif kind == "trunk":
            ch, col = "#", BROWN
        elif kind == "glow":
            ch, col = "+", GOLD
        else:
            ch = "*"
            col = c(226) if int(t * 2) % 2 else GOLD
        grid[y][x] = (ch, col)


def draw_gifts(grid, scene, cyc, W, H):
    if cyc < FLOW_T:
        return
    pl = min(max((cyc - FLOW_T) / FORM_T, 0.0), 1.0)
    for x0, y0, w, h, col, when in scene["gifts"]:
        if pl < when:
            continue
        for dy in range(h):
            for dx in range(w):
                x, y = x0 + dx, y0 + dy
                if not (0 <= x < W and 0 <= y < H):
                    continue
                if dy == 0:
                    grid[y][x] = ("=", GOLD)
                elif dx == w // 2:
                    grid[y][x] = ("|", GOLD)
                else:
                    grid[y][x] = ("#", col)


def frame(t, dt, scene, streams):
    W, H = scene["W"], scene["H"]
    cyc = t % CYCLE
    grid = [[(" ", "")] * W for _ in range(H)]

    draw_sky(grid, scene)                              # 1) şehir
    draw_streams(grid, streams, dt, H, W)              # 2) akan yazılar
    draw_snow(grid, scene, dt, t)                      # 3) kar
    draw_tree(grid, scene, cyc, t)                     # 4) ağaç
    draw_gifts(grid, scene, cyc, W, H)                 # 5) hediyeler

    if cyc >= FLOW_T + FORM_T:                         # 6) başlık
        x0 = max(0, (W - len(CAPTION)) // 2)
        for i, ch in enumerate(CAPTION):
            if ch != " " and x0 + i < W:
                grid[H - 1][x0 + i] = (ch, GOLD)
    return grid


def render(grid):
    return "\n".join(
        "".join(f"{col}{ch}" if col else ch for ch, col in row) for row in grid
    )


def main():
    cols, rows = shutil.get_terminal_size((80, 24))
    W, H = cols - 1, rows - 1                # son sütun/satır: kaymayı önler
    if W < 41 or H < 22:
        sys.exit("Terminal en az 41x22 olmalı; pencereyi büyütüp tekrar dene.")

    scene = build_scene(W, H)
    streams = [Stream(x, H, initial=True) for x in range(W) if random.random() < 0.6]

    out = sys.stdout
    out.write("\033[?25l\033[2J")
    start = last = time.time()
    try:
        while True:
            now = time.time()
            t = now - start
            dt = min(now - last, 0.1)
            last = now
            grid = frame(t, dt, scene, streams)
            out.write("\033[H" + render(grid) + RESET)
            out.flush()
            time.sleep(max(0.0, 1 / FPS - (time.time() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        out.write(RESET + "\033[?25h\033[2J\033[H")
        out.flush()


if __name__ == "__main__":
    main()
