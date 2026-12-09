#!/usr/bin/env python3
"""Draf 4: hook ikut sudut artikel Kosmo (8 Dis 2026) 'Syarikat punch card 8-5 rupanya kilang aplikasi judi'."""
import subprocess, os, sys, wave
import numpy as np

V = "/tmp/claude-0/s/020431361348/scratchpad/v"
OUT = sys.argv[1] if len(sys.argv) > 1 else f"{V}/draf3.mp4"
SEG = f"{V}/seg3"; os.makedirs(SEG, exist_ok=True)
FPS, W, H = 30, 1080, 1920
K = W / 576; k = lambda v: int(round(v * K))      # koordinat reka bentuk = 576x1024
IT = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
BD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
YEL = "0xF5B800"
XF = 0.25

def run(cmd): subprocess.run(cmd, check=True)

# ---------- 0) Sumber bersih: buang watermark TikTok ----------
V1C, V2C = f"{SEG}/v1c.mp4", f"{SEG}/v2c.mp4"
WM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "buang_watermark.py")
if not os.path.exists(V1C):   # @paksinews: kiri (0-5s), kanan bawah (5s-tamat)
    run(["python3", WM, f"{V}/v1.mp4", V1C, "6,462,112,104,0,5.2", "506,770,56,54,4.8,53", "464,822,112,46,4.8,53"])
if not os.path.exists(V2C):   # @501awani: kiri dalam footage (0-5s); kanan bawah di luar crop
    run(["python3", WM, f"{V}/v2.mp4", V2C, "6,462,112,104,0,5.2"])

def esc(s):
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")

def text(t0, s, y, size, font, t1=None, color="white", rise=18):
    en = f"gte(t,{t0})" if t1 is None else f"between(t,{t0},{t1})"
    return (f"drawtext=fontfile={font}:text='{esc(s)}':fontsize={k(size)}:fontcolor={color}"
            f":x=(w-text_w)/2:y={k(y)}+{k(rise)}*max(0\\,1-(t-{t0})/0.18)"
            f":alpha='min(1,max(0,(t-{t0})/0.12))':shadowcolor=black@0.7:shadowx=0:shadowy={k(4)}"
            f":enable='{en}'")

def zexpr(m):
    t = f"(on/{FPS})"; kind, *a = m
    if kind == "push":
        z0, z1, D = a; return f"{z0}+({z1}-{z0})*{t}/{D}"
    if kind == "punchout":
        z0, z1 = a; return f"{z1}+({z0}-{z1})*exp(-3.5*{t})"
    if kind == "pushpunch":
        z0, z1, D, p, amp = a
        return f"{z0}+({z1}-{z0})*{t}/{D}+{amp}*(1-exp(-18*max(0,{t}-{p})))"
    if kind == "reveal":      # close-up -> zoom keluar ke framing selamat
        z0, z1 = a[:2]; return f"{z1}+({z0}-{z1})*exp(-2.6*max(0,{t}-0.35))"

def zoom(m, fx=0.5, fy=0.5, size=(W, H)):
    sw, sh = size[0] * 2, size[1] * 2
    if m[0] == "reveal":      # fokus bergerak dari titik close-up ke framing akhir
        fx0, fy0 = m[3], m[4]; e = f"exp(-2.6*max(0,(on/{FPS})-0.35))"
        fx = f"({fx}+({fx0}-{fx})*{e})"; fy = f"({fy}+({fy0}-{fy})*{e})"
    return (f"scale={sw}:{sh}:flags=lanczos,zoompan=z='{zexpr(m)}':d=1:fps={FPS}:s={size[0]}x{size[1]}"
            f":x='(iw-iw/zoom)*{fx}':y='(ih-ih/zoom)*{fy}'")

AUD = "aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-15:TP=-1.5:LRA=11,aresample=44100"
ENC = ["-r", str(FPS), "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "192k"]

def render_v1(name, ss, to, vf, hold=0.0):
    D = to - ss; out = f"{SEG}/{name}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", f"{D:.3f}", "-i", V1C, "-vf", vf,
           "-af", AUD + (",apad" if hold else "")]
    if hold: cmd += ["-t", f"{D + hold:.3f}"]
    run(cmd + ENC + [out]); return out, D + hold

# Footage Awani: kawasan 576x324 pada y=428. Skop baharu: crop SEGI EMPAT SAMA (1:1), lebih besar.
SQ_Y = 352          # kedudukan segi empat dalam reka bentuk 576x1024
def sq(x0):          # crop 1:1 dari footage berita
    return f"crop=324:324:{x0}:428,setsar=1"

def news_layout(fg_label, bg_label, texts, credit="Astro AWANI"):
    t = list(texts)
    if credit:
        t.append(f"drawtext=fontfile={IT}:text='Sumber\\: {credit}':fontsize={k(15)}:fontcolor=white@0.75"
                 f":x=(w-text_w)/2:y={k(SQ_Y + 576 + 18)}")
    return (f"[{bg_label}][{fg_label}]overlay=0:{k(SQ_Y)},"
            f"drawbox=x=0:y={k(SQ_Y) - k(2)}:w={W}:h={k(2)}:color=white@0.85:t=fill,"
            f"drawbox=x=0:y={k(SQ_Y + 576)}:w={W}:h={k(2)}:color=white@0.85:t=fill,"
            + ",".join(t) + "[v]")

def bg_from(lbl_in, lbl_out):
    return (f"[{lbl_in}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"gblur=sigma={k(30)},eq=brightness=-0.30:saturation=0.7,fps={FPS}[{lbl_out}]")

def news(name, ss, to, x0, m, texts):
    D = to - ss; out = f"{SEG}/{name}.mp4"
    fc = (f"[0:v]{sq(x0)},split[a][b];" + bg_from("a", "bg") + ";"
          f"[b]{zoom(m, size=(W, W))},unsharp=5:5:0.6[fg];" + news_layout("fg", "bg", texts))
    run(["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", f"{D:.3f}", "-i", V2C,
         "-filter_complex", fc, "-map", "[v]", "-map", "0:a", "-af", AUD] + ENC + [out])
    return out, D

# ---------- 1) HOOK ----------
# Visual: B-roll telefon dirampas (3.5s) -> pembaca berita (sinkron). Audio: pembaca berita dari 0.4s.
HB = 3.5; HS, HE = 0.40, 11.0; DH = HE - HS
hook_txt = [
    # Beat A: angka besar
    text(0.00, "383", 40, 250, BD, t1=1.75, color=YEL, rise=30),
    text(0.30, "ditahan.", 268, 96, BD, t1=1.75),
    # Beat B: rasa ingin tahu
    text(1.80, "Syarikat ‘punch card’ 8-5...", 80, 40, IT, t1=HB),
    text(2.15, "Rupanya kilang", 140, 76, BD, t1=HB),
    text(2.55, "aplikasi judi.", 236, 76, BD, t1=HB, color=YEL),
    # Beat C: berita
    text(HB + 0.10, "Ops Angsa", 150, 46, IT, t1=7.2),
    text(HB + 0.40, "383 ditahan.", 204, 104, BD, t1=7.2),
    # Beat D: fakta dari artikel Kosmo
    text(7.25, "Ratusan pekerja,", 150, 46, IT),
    text(7.60, "termasuk graduan.", 214, 64, BD, color=YEL),
]
FA, FB, FAB = f"{SEG}/h_a.mp4", f"{SEG}/h_b.mp4", f"{SEG}/h_ab.mp4"
LOSS = ["-c:v", "libx264", "-crf", "12", "-preset", "fast", "-pix_fmt", "yuv420p", "-an"]
run(["ffmpeg", "-v", "error", "-y", "-ss", "97.2", "-t", f"{HB}", "-i", V2C, "-vf",
     f"{sq(126)},{zoom(('punchout', 1.40, 1.06), size=(W, W))}", "-frames:v", str(int(HB * FPS))] + LOSS + [FA])
run(["ffmpeg", "-v", "error", "-y", "-ss", f"{HS + HB}", "-t", f"{DH - HB:.3f}", "-i", V2C, "-vf",
     f"{sq(88)},{zoom(('push', 1.0, 1.10, DH - HB), 0.5, 0.45, size=(W, W))}"] + LOSS + [FB])
open(f"{SEG}/h.txt", "w").write(f"file '{FA}'\nfile '{FB}'\n")
run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{SEG}/h.txt", "-c", "copy", FAB])
fc = ("[0:v]unsharp=5:5:0.6,split[f1][f2];" + bg_from("f2", "bg") + ";"
      + news_layout("f1", "bg", hook_txt, credit="Astro AWANI, Kosmo!").replace("[v]",
          f",drawbox=x=0:y=0:w={W}:h={H}:color=white:t=fill:enable='lt(t,0.07)'[v]"))
run(["ffmpeg", "-v", "error", "-y", "-i", FAB, "-ss", str(HS), "-t", f"{DH:.3f}", "-i", V2C,
     "-filter_complex", fc, "-map", "[v]", "-map", "1:a", "-af", AUD, "-t", f"{DH:.3f}"] + ENC + [f"{SEG}/s1.mp4"])
segs = [(f"{SEG}/s1.mp4", DH)]

# ---------- 2-7) Radar Jenayah, skop berbeza setiap babak ----------
v1 = [  # (mula, tamat, motion, fx, fy) -- framing akhir kekal <=1.10 supaya teks tidak terpotong
    (0.30, 8.69,  ("push", 1.00, 1.08, 8.4), 0.75, 0.40),                       # peta: lebar
    (8.69, 13.96, ("reveal", 1.75, 1.07, 0.95, 0.22), 0.75, 0.30),              # close-up foto Datuk -> reveal
    (13.96, 22.75, ("pushpunch", 1.00, 1.05, 8.8, 4.5, 0.04), 0.75, 0.35),      # jam 8-5
    (22.75, 27.59, ("reveal", 2.00, 1.07, 0.90, 0.36), 0.80, 0.35),             # close-up telefon 777 -> reveal
    (27.59, 36.81, ("pushpunch", 1.00, 1.05, 9.2, 6.3, 0.05), 0.75, 0.35),      # carta
    (36.81, 43.41, ("reveal", 1.70, 1.06, 0.12, 0.20), 0.75, 0.30),             # close-up RM82.05 juta -> reveal
]
for i, (a, b, m, fx, fy) in enumerate(v1):
    segs.append(render_v1(f"s{i+2}", a, b, zoom(m, fx, fy) + ",setsar=1"))

# ---------- 8) Babak baharu: laptop & komputer dirampas ----------
segs.append(news("s8", 100.68, 110.03, 126, ("pushpunch", 1.05, 1.15, 9.4, 3.5, 0.12), [
    text(0.15, "Antara yang", 150, 46, IT),
    text(0.60, "dirampas.", 204, 104, BD),
]))

# ---------- 9) Penutup + CTA ----------
HOLD = 1.6; D9 = 52.60 - 43.41 + HOLD; c = D9 - 2.8
segs.append(render_v1("s9", 43.41, 52.60,
    f"tpad=stop_mode=clone:stop_duration={HOLD}," + zoom(("push", 1.00, 1.08, D9), 0.75, 0.35) + ",setsar=1,"
    f"drawbox=x=0:y=0:w={W}:h={H}:color=black@0.62:t=fill:enable='gte(t,{c})',"
    + text(c + 0.10, "Pendapat kamu?", 420, 50, IT) + ","
    + text(c + 0.55, "Komen.", 478, 130, BD, color=YEL), hold=HOLD))

# ---------- SFX ----------
def write_wav(path, st, sr=44100):
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(st, -1, 1) * 32767).astype("<i2").tobytes())

def make_whoosh(path, sr=44100, dur=0.7, peak=0.45, seed=0):
    rng = np.random.default_rng(seed); n = int(sr * dur); t = np.arange(n) / sr
    noise = rng.standard_normal(n)
    fc_ = 300 + 5200 * np.exp(-((t - peak) / 0.16) ** 2)
    a = 1 - np.exp(-2 * np.pi * fc_ / sr); y = np.zeros(n); acc = 0.0
    for i in range(n):
        acc += a[i] * (noise[i] - acc); y[i] = acc
    y = y - np.convolve(y, np.ones(64) / 64, "same")
    env = np.where(t < peak, (t / peak) ** 2.2, np.exp(-(t - peak) / 0.09))
    y = y * env; y /= np.abs(y).max(); pan = t / dur
    write_wav(path, np.stack([y * np.sqrt(1 - pan), y * np.sqrt(pan)], 1) * 0.9)
    return peak

def make_boom(path, sr=44100, dur=1.2):
    t = np.arange(int(sr * dur)) / sr
    f = 38 + 60 * np.exp(-t * 9)                      # pitch jatuh
    body = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 3.2)
    click = np.random.default_rng(1).standard_normal(len(t)) * np.exp(-t * 60) * 0.5
    y = body + click; y /= np.abs(y).max()
    write_wav(path, np.stack([y, y], 1) * 0.95)

WH, BM = f"{SEG}/whoosh.wav", f"{SEG}/boom.wav"
PEAK = make_whoosh(WH); make_boom(BM)

# ---------- Sambung ----------
trans = ["fadewhite", "hblur", "zoomin", "hblur", "smoothup", "zoomin", "fadewhite", "hblur"]
inputs, fc = [], []
for p, _ in segs: inputs += ["-i", p]
lv, la = "[0:v]", "[0:a]"
for i in range(1, len(segs)):
    off = sum(d for _, d in segs[:i]) - i * XF
    fc.append(f"{lv}[{i}:v]xfade=transition={trans[i-1]}:duration={XF}:offset={off:.3f}[v{i}]")
    fc.append(f"{la}[{i}:a]acrossfade=d={XF}:c1=tri:c2=tri[a{i}]")
    lv, la = f"[v{i}]", f"[a{i}]"
fc.append(f"{lv}format=yuv420p[vo]")
n = len(segs); wi, bi = n, n + 1
inputs += ["-i", WH, "-i", BM]
# whoosh: setiap transisi + pertukaran beat dalam hook
times = [1.80, HB] + [sum(d for _, d in segs[:i]) - i * XF + XF / 2 for i in range(1, n)]
fc.append(f"[{wi}:a]volume=0.55,asplit={len(times)}" + "".join(f"[w{j}]" for j in range(len(times))))
for j, tt in enumerate(times):
    ms = max(0, int((tt - PEAK) * 1000)); fc.append(f"[w{j}]adelay={ms}|{ms}[wd{j}]")
fc.append(f"[{bi}:a]volume=0.8[bm]")
fc.append(la + "".join(f"[wd{j}]" for j in range(len(times))) + "[bm]"
          + f"amix=inputs={len(times) + 2}:normalize=0:duration=first,alimiter=limit=0.95[ao]")
run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc),
     "-map", "[vo]", "-map", "[ao]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
     "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", OUT])
print("OK", OUT)
