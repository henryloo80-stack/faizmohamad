#!/usr/bin/env python3
"""Draf: gabung video 1 + 2 dengan motion/transisi ala video 3."""
import subprocess, os, sys

V = "/tmp/claude-0/s/020431361348/scratchpad/v"
OUT = sys.argv[1] if len(sys.argv) > 1 else f"{V}/draf.mp4"
SEG = f"{V}/seg"; os.makedirs(SEG, exist_ok=True)
FPS, W, H = 30, 1080, 1920
K = W / 576  # skala dari koordinat asal 576x1024
k = lambda v: int(round(v * K))
IT = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
BD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
XF = 0.25  # tempoh transisi

def esc(s):
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")

def text(t0, s, y, size, font, t1=None, color="white"):
    """Teks kinetik: muncul + naik sedikit (slide-up) seperti video 3."""
    en = f"gte(t,{t0})" if t1 is None else f"between(t,{t0},{t1})"
    return (f"drawtext=fontfile={font}:text='{esc(s)}':fontsize={k(size)}:fontcolor={color}"
            f":x=(w-text_w)/2:y={k(y)}+{k(18)}*max(0\\,1-(t-{t0})/0.18)"
            f":alpha='min(1,max(0,(t-{t0})/0.15))':shadowcolor=black@0.6:shadowx=0:shadowy={k(3)}"
            f":enable='{en}'")

def zexpr(m):
    """Ekspresi zoom (masa = on/FPS). base push-in + punch."""
    t = f"(on/{FPS})"
    kind, *a = m
    if kind == "push":        # tolak perlahan dari a0 ke a1 sepanjang D
        z0, z1, D = a; e = f"{z0}+({z1}-{z0})*{t}/{D}"
    elif kind == "punchout":  # mula zoom besar, lega ke bawah (snap)
        z0, z1 = a; e = f"{z1}+({z0}-{z1})*exp(-3.5*{t})"
    elif kind == "pushpunch": # push + punch-in pada masa p
        z0, z1, D, p, amp = a
        e = f"{z0}+({z1}-{z0})*{t}/{D}+{amp}*(1-exp(-18*max(0,{t}-{p})))"
    return e

def zoom(m, fy=0.5, s=f"{W}x{H}"):
    z = zexpr(m)
    sw, sh = (int(x) * 2 for x in s.split("x"))
    return (f"scale={sw}:{sh}:flags=lanczos,zoompan=z='{z}':d=1:fps={FPS}:s={s}"
            f":x='(iw-iw/zoom)*0.5':y='(ih-ih/zoom)*{fy}'")

AUD = "aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-15:TP=-1.5:LRA=11,aresample=44100"

def render(name, src, ss, to, vf, fc=None, hold=0.0):
    D = to - ss
    out = f"{SEG}/{name}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", f"{D:.3f}", "-i", f"{V}/{src}"]
    if fc:
        cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "0:a"]
    else:
        cmd += ["-vf", vf]
    cmd += ["-af", AUD + (",apad" if hold else "")] + (["-t", f"{D+hold:.3f}"] if hold else [])
    cmd += ["-r", str(FPS), "-c:v", "libx264", "-preset", "fast", "-crf", "16",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", out]
    subprocess.run(cmd, check=True)
    return out, D + hold

def news(name, ss, to, texts, m):
    """Footage Awani dicrop, diletak atas latar blur + teks kinetik (gaya video 3)."""
    D = to - ss
    fg = zoom(m, 0.5, f"{W}x{k(324)}")
    fc = (f"[0:v]crop=576:324:0:428,setsar=1,split[a][b];"
          f"[a]scale={k(1820)}:{H},crop={W}:{H},gblur=sigma={k(28)},eq=brightness=-0.22:saturation=0.8,fps={FPS}[bg];"
          f"[b]{fg}[fg];"
          f"[bg][fg]overlay=0:{k(380)},drawbox=x=0:y={k(378)}:w={W}:h={k(2)}:color=white@0.8:t=fill,"
          f"drawbox=x=0:y={k(704)}:w={W}:h={k(2)}:color=white@0.8:t=fill,"
          + ",".join(texts) + "[v]")
    return render(name, "v2.mp4", ss, to, None, fc)

segs = []
# 1) HOOK – berita Awani (anchor)
segs.append(news("s1", 0.40, 11.0, [
    text(0.15, "Sindiket judi online", 170, 46, IT),
    text(0.80, "383 ditahan.", 222, 104, BD),
    text(3.0, "Ops Angsa  |  KL, Selangor, Pulau Pinang", 740, 28, IT),
], ("push", 1.0, 1.12, 10.6)))
# 2-7) Explainer Radar Jenayah (video 1)
v1 = [  # (mula, tamat, motion, fokus-y)
    (0.30, 8.69,  ("push", 1.0, 1.10, 8.4), 0.40),
    (8.69, 13.96, ("punchout", 1.18, 1.02), 0.30),
    (13.96, 22.75, ("push", 1.0, 1.08, 8.8), 0.35),
    (22.75, 27.59, ("punchout", 1.22, 1.06), 0.38),
    (27.59, 36.81, ("pushpunch", 1.0, 1.05, 9.2, 6.3, 0.12), 0.40),
    (36.81, 43.41, ("punchout", 1.25, 1.03), 0.33),
]
for i, (a, b, m, fy) in enumerate(v1):
    segs.append(render(f"s{i+2}", "v1.mp4", a, b, zoom(m, fy) + ",setsar=1"))
# 8) Barang rampasan – footage Awani
segs.append(news("s8", 95.0, 105.9, [
    text(0.15, "Antara yang", 170, 46, IT),
    text(0.70, "dirampas.", 222, 104, BD),
], ("pushpunch", 1.05, 1.15, 10.9, 4.0, 0.10)))
# 9) Penutup + CTA
HOLD = 1.6; D9 = 52.60 - 43.41 + HOLD; c = D9 - 2.8
segs.append(render("s9", "v1.mp4", 43.41, 52.60,
    f"tpad=stop_mode=clone:stop_duration={HOLD}," + zoom(("push", 1.0, 1.08, D9), 0.40) + ",setsar=1,"
    f"drawbox=x=0:y=0:w={W}:h={H}:color=black@0.6:t=fill:enable='gte(t,{c})',"
    + text(c + 0.10, "Pendapat kamu?", 420, 50, IT) + ","
    + text(c + 0.55, "Komen.", 478, 130, BD), hold=HOLD))

# Sambung dengan transisi (whip-blur / zoom / flash)
trans = ["fadewhite", "hblur", "zoomin", "hblur", "smoothup", "zoomin", "fadewhite", "hblur"]
inputs, fc, off = [], [], 0.0
for p, _ in segs: inputs += ["-i", p]
lv, la = "[0:v]", "[0:a]"
for i in range(1, len(segs)):
    off = sum(d for _, d in segs[:i]) - i * XF
    fc.append(f"{lv}[{i}:v]xfade=transition={trans[i-1]}:duration={XF}:offset={off:.3f}[v{i}]")
    fc.append(f"{la}[{i}:a]acrossfade=d={XF}:c1=tri:c2=tri[a{i}]")
    lv, la = f"[v{i}]", f"[a{i}]"
fc.append(f"{lv}format=yuv420p[vo]")

# Whoosh pada setiap transisi (dijana sendiri, tiada aset luar)
import numpy as np, wave
def make_whoosh(path, sr=44100, dur=0.7, peak=0.45, seed=0):
    rng = np.random.default_rng(seed); n = int(sr * dur); t = np.arange(n) / sr
    noise = rng.standard_normal(n)
    # potongan lowpass bergerak: naik ke puncak kemudian turun
    fc_ = 300 + 5200 * np.exp(-((t - peak) / 0.16) ** 2)
    a = 1 - np.exp(-2 * np.pi * fc_ / sr); y = np.zeros(n); acc = 0.0
    for i in range(n):
        acc += a[i] * (noise[i] - acc); y[i] = acc
    y = y - np.convolve(y, np.ones(64) / 64, "same")  # buang dengung rendah
    env = np.where(t < peak, (t / peak) ** 2.2, np.exp(-(t - peak) / 0.09))
    y = y * env; y /= np.abs(y).max()
    pan = np.clip((t / dur), 0, 1)  # bergerak kiri -> kanan
    st = np.stack([y * np.sqrt(1 - pan), y * np.sqrt(pan)], 1) * 0.9
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((st * 32767).astype("<i2").tobytes())
    return peak
WH = f"{SEG}/whoosh.wav"; PEAK = make_whoosh(WH)
n = len(segs); wh_idx = n
inputs += ["-i", WH]
times = [sum(d for _, d in segs[:i]) - i * XF + XF / 2 for i in range(1, n)]
fc.append(f"[{wh_idx}:a]volume=0.55,asplit={len(times)}" + "".join(f"[w{j}]" for j in range(len(times))))
for j, tt in enumerate(times):
    ms = max(0, int((tt - PEAK) * 1000))
    fc.append(f"[w{j}]adelay={ms}|{ms}[wd{j}]")
fc.append(f"{la}" + "".join(f"[wd{j}]" for j in range(len(times)))
          + f"amix=inputs={len(times)+1}:normalize=0:duration=first,alimiter=limit=0.95[ao]")
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc),
                "-map", "[vo]", "-map", "[ao]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", OUT], check=True)
print("OK", OUT)
