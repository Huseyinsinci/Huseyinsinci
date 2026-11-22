#!/usr/bin/env python3
"""Yazılar akar, sonra bir çam ağacına dönüşür ve akmaya devam eder.

Çalıştırma: python3 yazi_agaci.py   (çıkmak için Ctrl+C)
Ek kütüphane gerekmez; ANSI renkli bir terminal yeterli (en az 41x21 önerilir).
"""
import random
import shutil
import sys
import time

SRC = "NOEL NOEL MERRY CHRISTMAS 2026 MUTLU YILLAR KAR YAGAR YILDIZ ISIK AGAC "
L = len(SRC)
CAPTION = "M E R R Y   C H R I S T M A S   2 0 2 6"

FPS = 30
DISSOLVE_T = 1.5   # önceki ağacın dağılması (sn)
FLOW_T = 4.0       # sadece akan yazılar (sn)
FORM_T = 5.0       # yazılar ağaca kilitlenir (sn)
HOLD_T = 6.0       # ağaç durur, yazılar akmaya devam eder (sn)
CYCLE = FLOW_T + FORM_T + HOLD_T


def color(n):
    return f"\033[38;5;{n}m"


RESET = "\033[0m"
HEAD = color(255)
TRAIL = [color(n) for n in (154, 118, 82, 46, 40, 34, 28, 22)]
FOLIAGE = [color(n) for n in (22, 28, 34, 40, 46)]
GOLD = color(220)
RED = color(196)
BROWN = color(94)
CAP = color(220)

# Ağaç katmanları: (üst, alt, en geniş yarıçap) — yükseklik oranı 0..1
TIERS = [(0.00, 0.50, 0.30), (0.22, 0.76, 0.42), (0.46, 1.00, 0.55)]


def halfwidth(f):
    """f: 0 (uç) .. 1 (en alt). Katmanların en geniş olanı; ağaç dışıysa -1."""
    w = -1.0
    for top, bot, mw in TIERS:
        if top <= f <= bot:
            w = max(w, mw * (f - top) / (bot - top))
    return w


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 2


def build_tree(W, H):
    """Ağacın hücrelerini (x, y) -> (tür, büyüme eşiği, dağılma sayısı) olarak kurar."""
    th = int(H * 0.70)                      # yaprak alanının yüksekliği
    top = 2                                 # ağacın en üst satırı
    maxhalf = min(W // 2 - 4, int(th * 0.85))
    cx = W // 2
    cells = {}
    for r in range(th):
        f = r / max(1, th - 1)
        hw = halfwidth(f)
        if hw < 0:
            continue
        h = round(hw * maxhalf)
        for x in range(cx - h, cx + h + 1):
            thr = 0.8 * f + 0.2 * random.random()   # üstten alta doğru büyür
            kind = "orn" if random.random() < 0.04 else "leaf"
            cells[(x, top + r)] = (kind, thr, random.random())
    for r in range(th, th + 3):
        for x in (cx - 1, cx, cx + 1):
            cells[(x, top + r)] = ("trunk", 0.85, random.random())
    cells[(cx, top - 1)] = ("star", 0.0, 1.0)
    return cells


class Stream:
    """Tek bir düşen yazı akıntısı."""

    def __init__(self, x, H, initial=False):
        self.x = x
        self.reset(H, initial)

    def reset(self, H, initial=False):
        self.len = random.randint(5, max(6, (2 * H) // 3))
        self.speed = random.uniform(8, 18)          # satır / saniye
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


def draw_tree(grid, tree, cyc, t, W, H):
    grow = ease((cyc - FLOW_T) / FORM_T)
    for (x, y), (kind, thr, rnd) in tree.items():
        if not (0 <= x < W and 0 <= y < H):
            continue
        if cyc < DISSOLVE_T:                    # önceki ağaç dağılıyor
            if rnd <= cyc / DISSOLVE_T:
                continue
        elif cyc < FLOW_T:                      # sadece akış
            continue
        elif cyc < FLOW_T + FORM_T:             # yazılar ağaca kilitleniyor
            if thr > grow:
                continue
        if kind == "leaf":
            ch = SRC[(x * 5 + y * 3) % L]
            col = FOLIAGE[(x + y + int(t * 6)) % len(FOLIAGE)]
        elif kind == "orn":
            ch = "o"
            col = RED if (x + int(t * 3)) % 2 else GOLD
        elif kind == "trunk":
            ch, col = "#", BROWN
        else:
            ch = "*"
            col = GOLD if int(t * 2) % 2 else color(226)
        grid[y][x] = (ch, col)


def frame(t, dt, W, H, tree, streams):
    cyc = t % CYCLE
    grid = [[(" ", "")] * W for _ in range(H)]

    # 1) akan yazılar (arka plan)
    for s in streams:
        s.update(dt, H)
        head = int(s.y)
        for k in range(s.len):
            yy = head - k
            if 0 <= yy < H:
                col = HEAD if k == 0 else TRAIL[min(k // 3, len(TRAIL) - 1)]
                grid[yy][s.x] = (SRC[(s.off + yy) % L], col)

    # 2) ağaç, akan yazıların üstünde durur
    draw_tree(grid, tree, cyc, t, W, H)

    # 3) ağaç tamamlanınca alt satırda başlık
    if cyc >= FLOW_T + FORM_T:
        x0 = max(0, (W - len(CAPTION)) // 2)
        for i, ch in enumerate(CAPTION):
            if ch != " " and x0 + i < W:
                grid[H - 1][x0 + i] = (ch, CAP)
    return grid


def render(grid):
    return "\n".join(
        "".join(f"{col}{ch}" if col else ch for ch, col in row) for row in grid
    )


def main():
    cols, rows = shutil.get_terminal_size((80, 24))
    W, H = cols - 1, rows - 1               # son satır/sütun: kaymayı önler
    if W < 41 or H < 21:
        sys.exit("Terminal en az 41x21 olmalı.")

    tree = build_tree(W, H)
    streams = [Stream(x, H, initial=True) for x in range(W) if random.random() < 0.55]

    out = sys.stdout
    out.write("\033[?25l\033[2J")           # imleci gizle, ekranı temizle
    start = last = time.time()
    try:
        while True:
            now = time.time()
            t = now - start
            dt = min(now - last, 0.1)
            last = now
            grid = frame(t, dt, W, H, tree, streams)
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
