#!/usr/bin/env python3
"""Kalp - minik yazılar alttan birike birike parlayan bir kalbe dönüşür,
kalp atar, mesaj çözülür, sonra kıvılcım olup dağılır ve baştan başlar.

Gereksinim:  py -3.13 -m pip install pygame numpy
Çalıştırma:  py -3.13 kalp.py
Tuşlar:      ESC = çık,  SPACE = baştan başlat,  F = tam ekran
"""
import math
import random
import sys

import numpy as np
import pygame

# ------------------------- kişiselleştir -------------------------
MESAJ = "I LOVE YOU ZEYNEP MELEK "                       # kalbi oluşturan yazı
BASLIK = "Love you."                                      # üstteki büyük yazı
TERMINAL = "> message decrypted: I love you, Zeynep Melek."
# -----------------------------------------------------------------

W, H = 800, 800
FPS = 60
CELL_W, CELL_H = 8, 10          # kalbin içindeki harf aralığı (piksel)
R = 190                         # kalbin büyüklüğü
HCX, HCY = W // 2, 440          # kalp denkleminin merkezi
HEART_MID = HCY - 0.125 * R     # kalbin görsel ortası (atış bu noktadan)

T_BUILD0, T_BUILD = 0.3, 5.5    # birikme başlangıcı ve süresi
T_TITLE = 6.8                   # başlık belirir
T_TYPE = 7.8                    # terminal yazısı yazılmaya başlar
T_EXPLODE = 15.0                # kalp patlar
T_END = 19.5                    # döngü baştan başlar

PALETTE = [(255, 45, 85), (255, 80, 115), (235, 25, 60),
           (255, 130, 160), (255, 200, 210), (255, 240, 240)]
WEIGHTS = [0.30, 0.25, 0.20, 0.13, 0.08, 0.04]
LEVELS = 10                     # parlaklık kademesi
NOISE = "ILOVEYOUZEYNPMK0123456789#$%&*+=<>?"
SPARK = "*+.'`"

_glyph_font = None
_cache = {}


def glyph(ch, ci, level):
    """Siyah zeminli harf yüzeyi (toplamalı karışım için), önbellekli."""
    key = (ch, ci, level)
    s = _cache.get(key)
    if s is None:
        k = level / LEVELS
        r, g, b = PALETTE[ci]
        s = _glyph_font.render(ch, True, (int(r * k), int(g * k), int(b * k)), (0, 0, 0))
        _cache[key] = s
    return s


def heartbeat(t):
    """Çift vuruşlu kalp atışı, 0..~1."""
    ph = t % 1.05
    return math.exp(-((ph - 0.10) / 0.05) ** 2) + 0.6 * math.exp(-((ph - 0.32) / 0.06) ** 2)


def build_background():
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.52) / H) ** 2)
    k = np.clip(1 - d * 1.7, 0, 1)[..., None] ** 1.6
    base = np.array([7, 3, 8], float)
    glow = np.array([58, 10, 30], float)
    arr = base + glow * k + np.random.normal(0, 1.2, (H, W, 1))
    return pygame.surfarray.make_surface(np.clip(arr, 0, 255).swapaxes(0, 1).astype(np.uint8))


class Heart:
    def __init__(self):
        self.build()

    def build(self):
        cols = np.arange(HCX - 1.2 * R, HCX + 1.2 * R, CELL_W)
        rows = np.arange(HCY - 1.3 * R, HCY + 1.05 * R, CELL_H)
        gx, gy = np.meshgrid(cols, rows)
        ci_idx, ri_idx = np.meshgrid(np.arange(len(cols)), np.arange(len(rows)))
        x = (gx - HCX) / R
        y = -(gy - HCY) / R
        inside = (x * x + y * y - 1) ** 3 - x * x * y ** 3 <= 0

        chars = np.array([MESAJ[(c + r * 7) % len(MESAJ)]
                          for r, c in zip(ri_idx.ravel(), ci_idx.ravel())]).reshape(gx.shape)
        keep = inside & (chars != " ")

        self.tx = gx[keep].astype(float)
        self.ty = gy[keep].astype(float)
        self.ch = list(chars[keep])
        n = len(self.tx)
        self.n = n

        # alttan yukarı: en alttaki harfler önce yerine oturur
        fb = (self.ty.max() - self.ty) / (self.ty.max() - self.ty.min())
        self.fd = np.random.uniform(0.9, 1.7, n)                       # uçuş süresi
        self.ta = T_BUILD0 + self.fd + T_BUILD * fb ** 0.95 + np.random.uniform(0, 0.5, n)
        self.sx = self.tx + np.random.normal(0, 70, n)
        self.sy = H + np.random.uniform(10, 160, n)
        self.wob = np.random.uniform(8, 30, n)
        self.ph = np.random.uniform(0, 6.28, n)

        self.ci = np.random.choice(len(PALETTE), n, p=WEIGHTS)
        self.bright = np.random.uniform(0.55, 1.0, n)

        self.x = self.sx.copy()
        self.y = self.sy.copy()
        self.exploded = False

        self.dust = np.column_stack([np.random.uniform(0, W, 70), np.random.uniform(0, H, 70),
                                     np.random.uniform(6, 22, 70)])

    # ---------- birikme + atış ----------
    def update_build(self, t):
        p = np.clip((t - (self.ta - self.fd)) / self.fd, 0, 1)
        e = 1 - (1 - p) ** 3
        x = self.sx + (self.tx - self.sx) * e + self.wob * np.sin(t * 3 + self.ph) * (1 - e)
        y = self.sy + (self.ty - self.sy) * e
        landed = p >= 1
        if t > T_BUILD0 + T_BUILD + 1.5:
            s = 1 + 0.045 * heartbeat(t)
            x = np.where(landed, HCX + (x - HCX) * s, x)
            y = np.where(landed, HEART_MID + (y - HEART_MID) * s, y)
        self.x, self.y = x, y
        return p > 0, landed

    def draw_build(self, layer, t):
        vis, landed = self.update_build(t)
        tw = np.random.uniform(0.8, 1.0, self.n)
        beat = heartbeat(t) if t > T_BUILD0 + T_BUILD + 1.5 else 0
        for i in np.nonzero(vis)[0]:
            x, y = self.x[i], self.y[i]
            if landed[i]:
                settled = t - self.ta[i] > 0.35
                ch = self.ch[i] if settled else random.choice(NOISE)
                lv = int(np.clip(self.bright[i] * tw[i] * LEVELS * (1 + 0.25 * beat), 1, LEVELS))
                ci = self.ci[i]
            else:                                           # uçan harf + kuyruk
                ch = random.choice(NOISE)
                lv = LEVELS
                ci = 4
                pygame.draw.line(layer, (90, 20, 40), (x, y + 4), (x, y + 18))
            s = glyph(ch, ci, lv)
            layer.blit(s, (int(x - s.get_width() / 2), int(y - s.get_height() / 2)),
                       special_flags=pygame.BLEND_ADD)

    # ---------- patlama ----------
    def explode(self):
        n = self.n
        ang = np.arctan2(self.y - HEART_MID, self.x - HCX) + np.random.normal(0, 0.7, n)
        spd = np.random.uniform(120, 700, n)
        self.ex, self.ey = self.x.copy(), self.y.copy()
        self.evx = np.cos(ang) * spd
        self.evy = np.sin(ang) * spd - 90
        self.elife = np.random.uniform(1.0, 3.2, n)
        self.eage = np.zeros(n)
        self.exploded = True

    def draw_explosion(self, layer, t, dt):
        if not self.exploded:
            self.explode()
        drag = 0.985 ** (dt * 60)
        self.eage += dt
        self.evx *= drag
        self.evy = self.evy * drag + 150 * dt
        self.ex += self.evx * dt
        self.ey += self.evy * dt

        age = t - T_EXPLODE                                 # ilk anda beyaz parlama
        if age < 0.5:                                       # yumuşak ışık halkaları
            k = (1 - age / 0.5) ** 2
            rad = 60 + 420 * age
            for j in range(10):
                rr = int(rad * (1 - j / 10)) + 2
                a = 22 * k
                pygame.draw.circle(layer, (int(a), int(a * 0.55), int(a * 0.65)),
                                   (HCX, int(HEART_MID)), rr)

        frac = 1 - self.eage / self.elife
        for i in np.nonzero(frac > 0)[0]:
            f = frac[i]
            ci = 5 if f > 0.75 else (3 if f > 0.45 else 0)
            lv = int(np.clip(f ** 1.3 * LEVELS, 1, LEVELS))
            x, y = self.ex[i], self.ey[i]
            k = lv / LEVELS
            c = PALETTE[ci]
            pygame.draw.line(layer, (int(c[0] * k * 0.6), int(c[1] * k * 0.6), int(c[2] * k * 0.6)),
                             (x, y), (x - self.evx[i] * 0.035, y - self.evy[i] * 0.035), 2)
            ch = self.ch[i] if f > 0.6 else random.choice(SPARK)
            s = glyph(ch, ci, lv)
            layer.blit(s, (int(x - s.get_width() / 2), int(y - s.get_height() / 2)),
                       special_flags=pygame.BLEND_ADD)

    def draw_dust(self, layer, dt):
        d = self.dust
        d[:, 1] -= d[:, 2] * dt
        d[d[:, 1] < -5, 1] = H + 5
        for x, y, v in d:
            b = int(30 + v * 3)
            layer.set_at((int(x) % W, int(y) % H), (b, b // 4, b // 3))


class Scene:
    def __init__(self):
        global _glyph_font
        _glyph_font = pygame.font.SysFont("consolas,dejavusansmono,couriernew,monospace", 10, bold=True)
        self.title_font = pygame.font.SysFont("georgia,timesnewroman,dejavuserif,serif", 78)
        self.term_font = pygame.font.SysFont("consolas,dejavusansmono,couriernew,monospace", 18, bold=True)
        self.bg = build_background()
        self.layer = pygame.Surface((W, H))
        self.heart = Heart()
        self.t = 0.0

    def restart(self):
        self.heart = Heart()
        self.t = 0.0

    def fade(self, t, start, dur=1.2):
        k = np.clip((t - start) / dur, 0, 1)
        if t > T_EXPLODE:
            k *= np.clip(1 - (t - T_EXPLODE) / 0.8, 0, 1)
        return float(k)

    def draw_texts(self, layer, t):
        k = self.fade(t, T_TITLE)
        if k > 0:
            col = (int(255 * k), int(236 * k), int(222 * k))
            s = self.title_font.render(BASLIK, True, col, (0, 0, 0))
            layer.blit(s, (W // 2 - s.get_width() // 2, 70), special_flags=pygame.BLEND_ADD)

        k = self.fade(t, T_TYPE, 0.3)
        if k > 0:
            n = int((t - T_TYPE) * 22)
            txt = TERMINAL[:n]
            if int(t * 2.5) % 2 == 0 or n < len(TERMINAL):
                txt += "_"
            col = (int(255 * k), int(170 * k), int(185 * k))
            s = self.term_font.render(txt, True, col, (0, 0, 0))
            s = pygame.transform.rotozoom(s, 6, 1)
            layer.blit(s, (W // 2 - 230, 690 - s.get_height() // 2), special_flags=pygame.BLEND_ADD)

    def frame(self, screen, dt):
        self.t += dt
        t = self.t
        if t > T_END:
            self.restart()
            t = 0.0

        layer = self.layer
        layer.fill((0, 0, 0))
        self.heart.draw_dust(layer, dt)
        if t < T_EXPLODE:
            self.heart.draw_build(layer, t)
        else:
            self.heart.draw_explosion(layer, t, dt)
        self.draw_texts(layer, t)

        # parıltı: katmanı küçültüp büyüterek bulanıklaştır, üstüne ekle
        g1 = pygame.transform.smoothscale(pygame.transform.smoothscale(layer, (W // 4, H // 4)), (W, H))
        g2 = pygame.transform.smoothscale(pygame.transform.smoothscale(layer, (W // 12, H // 12)), (W, H))
        screen.blit(self.bg, (0, 0))
        screen.blit(g2, (0, 0), special_flags=pygame.BLEND_ADD)
        screen.blit(g2, (0, 0), special_flags=pygame.BLEND_ADD)
        screen.blit(g1, (0, 0), special_flags=pygame.BLEND_ADD)
        screen.blit(layer, (0, 0), special_flags=pygame.BLEND_ADD)


def main():
    pygame.init()
    pygame.display.set_caption("Love you.")
    screen = pygame.display.set_mode((W, H), pygame.SCALED)
    scene = Scene()
    clock = pygame.time.Clock()
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_SPACE:
                    scene.restart()
                elif e.key == pygame.K_f:
                    pygame.display.toggle_fullscreen()
        scene.frame(screen, dt)
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    sys.exit(main())
