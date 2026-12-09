"""Muzik latar asli untuk Skuad Sungai, dijana dengan numpy (tiada servis luar)."""
import sys, wave
import numpy as np

DUR = float(sys.argv[1]); OUT = sys.argv[2]
SR = 44100; N = int(DUR * SR) + SR
t = np.arange(N) / SR
L = np.zeros(N); R = np.zeros(N)
BPM = 108; BEAT = 60 / BPM; BAR = 4 * BEAT

def hz(m): return 440 * 2 ** ((m - 69) / 12)
# D - Bm - G - A
CHORDS = [[50, 54, 57, 62], [47, 54, 59, 62], [43, 50, 55, 59], [45, 52, 57, 61]]

def env(n, a, r):
    e = np.ones(n); a = min(int(a * SR), n); r = min(int(r * SR), n - a)
    e[:a] = np.linspace(0, 1, a); e[n - r:] = np.linspace(1, 0, r) if r else e[n - r:]
    return e

def add(sig, start, gain, pan=0.0):
    s = int(start * SR); e = min(N, s + len(sig))
    if s >= N: return
    L[s:e] += sig[: e - s] * gain * (1 - pan) ; R[s:e] += sig[: e - s] * gain * (1 + pan)

def section(x):
    """Tenaga muzik 0..1 mengikut babak."""
    pts = [(0, .25), (11, .55), (25, .8), (34.8, .4), (37.8, 1), (47.9, .6), (DUR, .3)]
    return float(np.interp(x, [p[0] for p in pts], [p[1] for p in pts]))

nbars = int(DUR / BAR) + 1
rng = np.random.default_rng(7)
for b in range(nbars):
    t0 = b * BAR; ch = CHORDS[b % 4]; en = section(t0)
    # pad
    n = int(BAR * SR * 1.05); tt = np.arange(n) / SR
    pad = sum(np.sin(2 * np.pi * hz(m) * tt + np.sin(2 * np.pi * 0.3 * tt)) for m in ch) / 4
    add(pad * env(n, 0.6, 0.5), t0, 0.16)
    # bass
    n = int(BEAT * 2 * SR); tt = np.arange(n) / SR
    for k in (0, 2):
        bs = np.sin(2 * np.pi * hz(ch[0] - 12) * tt) * np.exp(-tt * 2.5)
        add(bs, t0 + k * BEAT, 0.28 * min(1, en * 1.6))
    # arpeggio pluk
    if t0 >= 11:
        notes = [ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[2] + 24]
        n = int(BEAT * SR); tt = np.arange(n) / SR
        for k in range(8):
            m = notes[k % 4]
            pl = (np.sin(2 * np.pi * hz(m) * tt) + 0.3 * np.sin(4 * np.pi * hz(m) * tt)) * np.exp(-tt * 9)
            add(pl, t0 + k * BEAT / 2, 0.11 * en, pan=0.35 if k % 2 else -0.35)
    # dram
    if en >= 0.55 and t0 < DUR - 6:
        n = int(0.35 * SR); tt = np.arange(n) / SR
        kick = np.sin(2 * np.pi * (50 + 90 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 9)
        snare = rng.standard_normal(n) * np.exp(-tt * 18)
        for k in range(4):
            add(kick, t0 + k * BEAT, 0.5 * en)
            if k % 2: add(snare, t0 + k * BEAT, 0.12 * en)
        if en >= 0.9:  # tom/tabla tambahan
            for k in range(8):
                hat = rng.standard_normal(int(0.05 * SR)) * np.exp(-np.arange(int(0.05 * SR)) / SR * 80)
                add(hat, t0 + k * BEAT / 2 + BEAT / 4, 0.05)

def whoosh(at, d=1.2, g=0.35):
    n = int(d * SR); tt = np.arange(n) / SR
    noise = rng.standard_normal(n)
    sp = np.fft.rfft(noise); f = np.fft.rfftfreq(n, 1 / SR)
    sp *= np.exp(-((f - 1500) / 1200) ** 2); w = np.fft.irfft(sp, n)
    w /= np.abs(w).max(); add(w * np.sin(np.pi * tt / d) ** 2, at - d / 2, g)

def chime(at):
    n = int(3 * SR); tt = np.arange(n) / SR
    for i, m in enumerate([74, 78, 81, 86]):
        add(np.sin(2 * np.pi * hz(m) * tt) * np.exp(-tt * 1.5), at + i * 0.12, 0.12, pan=(i - 1.5) / 3)

for a in (11, 25, 34.8, 37.8): whoosh(a)
chime(49.3); chime(55.2)

mix = np.stack([L, R], 1)[: int(DUR * SR)]
fade = int(2.5 * SR); mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
mix[: SR] *= np.linspace(0, 1, SR)[:, None]
mix = mix / np.abs(mix).max() * 0.8
with wave.open(OUT, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
