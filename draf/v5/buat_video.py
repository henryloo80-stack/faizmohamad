#!/usr/bin/env python3
"""Video berita Op Angsa v5 (gaya sendiri).
Guna: buat_video.py OUT.mp4 [VO.mp3]
Tanpa VO.mp3 -> render pratonton (suara latar senyap, sari kata & masa tetap ikut suara ElevenLabs).
"""
import os, sys, json, subprocess, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = sys.argv[1]
VO = sys.argv[2] if len(sys.argv) > 2 else None
SC = "/tmp/claude-0/s/020431361348/scratchpad"
V1C, V2C = f"{SC}/v/seg3/v1c.mp4", f"{SC}/v/seg3/v2c.mp4"   # sumber tanpa watermark
PHOTO = "/root/.claude/uploads/2858d466-892d-5e51-b517-b358a37ef04b/d13b2c85-image.jpg"
WORDS = json.load(open(f"{SC}/vo/words.json"))
TMP = f"{SC}/v5"; os.makedirs(TMP, exist_ok=True)

W, H, FPS = 1080, 1920, 30
TEMPO = 1.08                      # suara dipercepat sedikit -> jumlah < 60s
A_SS, A_END = 0.40, 10.92         # klip pembaca berita AWANI
A = A_END - A_SS                  # tempoh klip AWANI
VO0 = A + 0.15                    # suara ElevenLabs bermula
vt = lambda t: VO0 + t / TEMPO    # masa VO -> masa video
VO_LEN = 52.88 / TEMPO
TOTAL = VO0 + VO_LEN + 1.4

# ---------------- gaya ----------------
RED, YEL, WHITE, GREY = (225, 37, 27), (245, 184, 0), (255, 255, 255), (150, 158, 170)
F = "/usr/share/fonts/opentype/inter/"
SER_B = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
SER_I = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
_fc = {}
def font(p, s):
    if (p, s) not in _fc: _fc[(p, s)] = ImageFont.truetype(p, s)
    return _fc[(p, s)]
def ease(x): x = min(1, max(0, x)); return 1 - (1 - x) ** 3
def lerp(a, b, x): return a + (b - a) * x

CARD = (40, 560, 1040, 1460)      # kad media 1000x900
CW, CH = CARD[2] - CARD[0], CARD[3] - CARD[1]
_m = Image.new("L", (CW, CH), 0); ImageDraw.Draw(_m).rounded_rectangle((0, 0, CW - 1, CH - 1), 28, fill=255)
CARD_MASK = _m

def make_bg():
    y = np.linspace(0, 1, H)[:, None, None]
    top, bot = np.array([10, 13, 20]), np.array([20, 24, 36])
    g = (top * (1 - y) + bot * y) * np.ones((1, W, 1))
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(((xx - W * 0.85) / 500) ** 2 + ((yy - 200) / 420) ** 2))[..., None] * np.array([90, 10, 8])
    img = np.clip(g + glow, 0, 255).astype(np.uint8)
    for x in range(0, W, 54): img[:, x] = np.clip(img[:, x].astype(int) + 6, 0, 255)   # grid halus
    for yv in range(0, H, 54): img[yv, :] = np.clip(img[yv, :].astype(int) + 6, 0, 255)
    return Image.fromarray(img)
BG = make_bg()

# ---------------- sumber media ----------------
class Clip:
    """Baca frame dari video (576x1024) bermula pada ss, kadar 'speed'."""
    def __init__(self, path, ss, dur, speed=1.0):
        self.args = (path, ss, int(dur * speed * FPS) + 3); self.speed = speed
        self.p = None; self.idx = -1; self.last = None
    def at(self, t):   # baca secara berperingkat (masa hanya bergerak ke depan)
        if self.p is None:
            path, ss, n = self.args
            self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(ss), "-i", path, "-frames:v", str(n),
                                       "-r", str(FPS), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        want = int(t * self.speed * FPS)
        while self.idx < want:
            buf = self.p.stdout.read(576 * 1024 * 3)
            if len(buf) < 576 * 1024 * 3: break
            self.last = np.frombuffer(buf, np.uint8).reshape(1024, 576, 3); self.idx += 1
        return self.last

class Still:
    def __init__(self, path): self.img = np.array(Image.open(path).convert("RGB"))
    def at(self, t): return self.img

def view(src_img, r0, r1, x, out=(CW, CH)):
    """Ambil segi empat r=(x,y,w) (tinggi ikut nisbah out) dari r0->r1 dengan ease x, ubah saiz ke out."""
    asp = out[1] / out[0]
    rx, ry, rw = (lerp(a, b, x) for a, b in zip(r0, r1))
    s = out[0] / rw
    M = np.float32([[s, 0, -rx * s], [0, s, -ry * s]])
    return cv2.warpAffine(src_img, M, out, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

# ---------------- teks ----------------
def fit(text, path, size, maxw):
    while font(path, size).getlength(text) > maxw and size > 20: size -= 2
    return size

def ktext(d, img, t, t0, text, y, path, size, color=WHITE, maxw=960, center=True, stroke=0):
    """Teks kinetik: muncul + naik (slide-up)."""
    if t < t0: return
    a = ease((t - t0) / 0.28); size = fit(text, path, size, maxw); f = font(path, size)
    w = f.getlength(text); x = (W - w) / 2 if center else 60
    yy = y + (1 - a) * 40
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    ld.text((x + 3, yy + 5), text, font=f, fill=(0, 0, 0, int(150 * a)))
    ld.text((x, yy), text, font=f, fill=color + (int(255 * a),), stroke_width=stroke, stroke_fill=(0, 0, 0, int(255 * a)))
    img.alpha_composite(layer)

def tag(img, text, x, y, bg=RED, fg=WHITE, size=34, a=1.0):
    f = font(F + "Inter-ExtraBold.otf", size); w = f.getlength(text)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    d.rectangle((x, y, x + w + 36, y + size + 22), fill=bg + (int(255 * a),))
    d.text((x + 18, y + 8), text, font=f, fill=fg + (int(255 * a),))
    img.alpha_composite(layer); return x + w + 36

# ---------------- sari kata (perkataan demi perkataan) ----------------
PHRASES = []
cur = []
for w_, s, e in WORDS:
    cur.append((w_, vt(s), vt(e)))
    if w_[-1] in ".,?" or len(cur) >= 4:
        PHRASES.append(cur); cur = []
if cur: PHRASES.append(cur)
KEY = {"Februari", "Op", "Angsa.", "syarikat", "biasa.", "8", "pagi,", "5", "petang.", "graduan.", "A", "B.",
       "aplikasi", "judi", "Lamborghini,", "BMW", "RM82", "juta", "18,991", "tangkapan", "dua", "kali",
       "ganda", "terlibat?", "video", "seterusnya.", "Follow"}

def subtitles(img, t, y=1545):
    ph = None
    for i, p in enumerate(PHRASES):
        nxt = PHRASES[i + 1][0][1] if i + 1 < len(PHRASES) else p[-1][2] + 1.0
        if p[0][1] - 0.05 <= t < nxt: ph = p; break
    if not ph: return
    f = font(F + "Inter-ExtraBold.otf", 68); sp = f.getlength(" ")
    words = [w_.upper() for w_, _, _ in ph]; ws = [f.getlength(w_) for w_ in words]
    total = sum(ws) + sp * (len(ws) - 1)
    if total > 1000:
        f = font(F + "Inter-ExtraBold.otf", int(68 * 1000 / total)); sp = f.getlength(" "); ws = [f.getlength(w_) for w_ in words]
        total = sum(ws) + sp * (len(ws) - 1)
    x = (W - total) / 2; d = ImageDraw.Draw(img)
    for (w_, s, e), wd, ww in zip(ph, words, ws):
        if t < s - 0.02: col = (255, 255, 255, 110)
        elif s - 0.02 <= t < e + 0.15:
            col = YEL + (255,) if w_ in KEY else WHITE + (255,)
            pad = 10; d.rounded_rectangle((x - pad, y - 4, x + ww + pad, y + 84), 12, fill=(225, 37, 27, 235))
            col = WHITE + (255,)
        else: col = (YEL + (255,)) if w_ in KEY else (255, 255, 255, 255)
        d.text((x, y), wd, font=f, fill=col, stroke_width=4, stroke_fill=(0, 0, 0, 255))
        x += ww + sp

# ---------------- komponen babak ----------------
def card(img, media, label=None, label2=None, t=0):
    m = Image.fromarray(media).convert("RGBA")
    img.paste(m, (CARD[0], CARD[1]), CARD_MASK)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(CARD, 28, outline=(255, 255, 255, 70), width=3)
    if label:   # lower-third dalam kad
        a = ease((t - 0.5) / 0.35)
        if a > 0:
            f1, f2 = font(F + "Inter-ExtraBold.otf", 40), font(F + "Inter-Medium.otf", 30)
            x0 = CARD[0] + 30 - (1 - a) * 300; y0 = CARD[3] - 150
            w = max(f1.getlength(label), f2.getlength(label2 or "")) + 60
            lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
            ld.rectangle((x0, y0, x0 + w, y0 + 62), fill=RED + (int(255 * a),))
            ld.rectangle((x0, y0 + 62, x0 + w, y0 + 110), fill=(15, 18, 26, int(235 * a)))
            ld.text((x0 + 24, y0 + 9), label, font=f1, fill=(255, 255, 255, int(255 * a)))
            if label2: ld.text((x0 + 24, y0 + 69), label2, font=f2, fill=(220, 220, 220, int(255 * a)))
            img.alpha_composite(lay)

def backdrop(img, media):
    """Lapisan media kabur di belakang kad untuk kedalaman."""
    small = cv2.resize(media, (54, 96), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 6)
    big = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)
    lay = Image.fromarray((big * 0.35).astype(np.uint8)).convert("RGBA"); lay.putalpha(120)
    img.alpha_composite(lay)

def header(img, t, date):
    end = tag(img, "OP ANGSA", 60, 110)
    f = font(F + "Inter-SemiBold.otf", 32)
    ImageDraw.Draw(img).text((end + 22, 121), date, font=f, fill=GREY)

def credit(img, text):
    f = font(F + "Inter-Medium.otf", 26); w = f.getlength(text)
    ImageDraw.Draw(img).text(((W - w) / 2, 1840), text, font=f, fill=(170, 176, 188))

# ---------------- babak ----------------
SCENES = []
def scene(t0, t1, fx="punch"):
    def deco(fn): SCENES.append((t0, t1, fn, fx)); return fn
    return deco

# S1: pembaca berita AWANI
anchor = Clip(V2C, A_SS, A)
@scene(0, A, "flash")
def s1(img, t, lt):
    fr = anchor.at(lt)
    z = ease(lt / A)
    media = view(fr, (70, 428, 360), (100, 440, 320), z)
    backdrop(img, media); header(img, t, "11 FEB 2026  |  SERBUAN")
    ktext(None, img, lt, 0.2, "Op Angsa:", 265, SER_I, 70)
    ktext(None, img, lt, 0.55, "388 ditangkap.", 345, SER_B, 130, YEL)
    card(img, media, "BULETIN AWANI", "Laporan 13 Feb 2026", lt)
    credit(img, "Sumber: Astro AWANI")

# S2a: kad tarikh Feb -> Dis
@scene(vt(0), vt(2.3), "whip")
def s2a(img, t, lt):
    header(img, t, "DARI FEB KE DIS")
    d = ImageDraw.Draw(img)
    f = font(SER_B, 220); a = ease(lt / 0.3)
    txt = "11 FEB"; w = f.getlength(txt)
    d.text(((W - w) / 2, 560 - (1 - a) * 60), txt, font=f, fill=(255, 255, 255, int(255 * a)))
    if lt > 0.7:   # coretan
        p = ease((lt - 0.7) / 0.3); d.rectangle(((W - w) / 2, 690, (W - w) / 2 + w * p, 712), fill=RED)
    ktext(None, img, lt, 0.9, "SERBUAN", 820, F + "Inter-ExtraBold.otf", 48, GREY)
    ktext(None, img, lt, 1.15, "8 DIS 2026", 1000, SER_B, 190, YEL)
    ktext(None, img, lt, 1.4, "HASIL DIDEDAHKAN", 1230, F + "Inter-ExtraBold.otf", 56)

# S2b: Datuk M. Kumar (foto Sinar Harian)
photo = Still(PHOTO)
@scene(vt(2.3), vt(7.1), "punch")
def s2b(img, t, lt):
    D = vt(7.1) - vt(2.3)
    media = view(photo.at(0), (40, 0, 680), (250, 20, 420), ease(lt / D))
    backdrop(img, media); header(img, t, "8 DIS 2026  |  BUKIT AMAN")
    ktext(None, img, lt, 0.1, "8 Disember 2026:", 265, SER_I, 70)
    ktext(None, img, lt, 0.4, "Polis dedahkan.", 345, SER_B, 130)
    card(img, media, "DATUK M. KUMAR", "Pengarah JSJ Bukit Aman", lt)
    credit(img, "Foto: Sinar Harian")

# S3a: pejabat (footage komputer dirampas)
office = Clip(V2C, 105.2, 4.0)
@scene(vt(7.1), vt(9.95), "whip")
def s3a(img, t, lt):
    fr = office.at(lt)
    media = view(fr, (110, 428, 360), (150, 450, 300), ease(lt / 3))
    backdrop(img, media); header(img, t, "MODUS OPERANDI")
    ktext(None, img, lt, 0.1, "Dari luar...", 265, SER_I, 70)
    ktext(None, img, lt, 0.35, "syarikat biasa.", 345, SER_B, 130)
    card(img, media); credit(img, "Sumber: Astro AWANI")

# S3b: jam 8-5
v1_clock = Clip(V1C, 17.0, 4.0)
@scene(vt(9.95), vt(13.2), "zoom")
def s3b(img, t, lt):
    fr = v1_clock.at(lt)
    media = view(fr, (40, 300, 230), (20, 230, 330), ease(lt / 2.5))
    backdrop(img, media); header(img, t, "MODUS OPERANDI")
    ktext(None, img, lt, 0.1, "Waktu pejabat", 265, SER_I, 70)
    ktext(None, img, lt, 0.4, "8 pagi – 5 petang.", 345, SER_B, 120, YEL)
    card(img, media); credit(img, "Grafik: Paksi  |  Sumber: Kosmo!")

# S4: ratusan pekerja, termasuk graduan (grafik sendiri)
@scene(vt(13.2), vt(16.8), "whip")
def s4(img, t, lt):
    header(img, t, "MODUS OPERANDI")
    ktext(None, img, lt, 0.1, "Ratusan pekerja,", 265, SER_I, 70)
    ktext(None, img, lt, vt(15.4) - vt(13.2), "termasuk graduan.", 345, SER_B, 120, YEL)
    m = Image.new("RGB", (CW, CH), (18, 22, 32)); d = ImageDraw.Draw(m)
    cols, rows = 9, 7; gx, gy = CW / cols, CH / rows
    grad_t = vt(15.4) - vt(13.2)
    for r in range(rows):
        for c in range(cols):
            i = r * cols + c; ti = i * 0.022
            if lt < ti: continue
            a = ease((lt - ti) / 0.2); cx, cy = (c + 0.5) * gx, (r + 0.5) * gy + (1 - a) * 20
            grad = (i * 7) % 5 == 0 and lt > grad_t
            col = YEL if grad else (120, 130, 150)
            d.ellipse((cx - 17, cy - 40, cx + 17, cy - 6), fill=col)
            d.rounded_rectangle((cx - 30, cy, cx + 30, cy + 42), 16, fill=col)
            if grad:   # topi graduan
                d.polygon([(cx - 26, cy - 40), (cx, cy - 54), (cx + 26, cy - 40), (cx, cy - 28)], fill=(30, 30, 30))
    card(img, np.array(m)); credit(img, "Sumber: Kosmo!, 8 Dis 2026")

# S5a: Jabatan A -> Jabatan B
v1_dept = Clip(V1C, 19.6, 4.0)
@scene(vt(16.8), vt(20.6), "punch")
def s5a(img, t, lt):
    fr = v1_dept.at(lt)
    D = vt(20.6) - vt(16.8)
    media = view(fr, (40, 410, 190), (180, 410, 190), ease(lt / D))
    backdrop(img, media); header(img, t, "MODUS OPERANDI")
    ktext(None, img, lt, 0.1, "Tugasan dipecahkan:", 265, SER_I, 70)
    ktext(None, img, lt, 0.4, "Jabatan A → B", 345, SER_B, 130)
    card(img, media); credit(img, "Grafik: Paksi  |  Sumber: Kosmo!")

# S5b: telefon muncul ("Mereka tak tahu...")
v1_phone = Clip(V1C, 22.7, 2.2, speed=0.6)
@scene(vt(20.6), vt(23.7), "whip")
def s5b(img, t, lt):
    fr = v1_phone.at(lt)
    media = view(fr, (230, 280, 400), (300, 300, 260), ease(lt / 3))
    backdrop(img, media); header(img, t, "MODUS OPERANDI")
    ktext(None, img, lt, 0.1, "Mereka tak tahu,", 265, SER_I, 70)
    ktext(None, img, lt, 0.6, "hasil akhirnya...", 345, SER_B, 130)
    card(img, media); credit(img, "Grafik: Paksi (ilustrasi)")

# S6: APLIKASI JUDI
v1_777 = Clip(V1C, 25.2, 3.0, speed=0.5)
@scene(vt(23.7), vt(28.7), "flash")
def s6(img, t, lt):
    fr = v1_777.at(lt)
    media = view(fr, (330, 330, 200), (280, 290, 320), ease(lt / 2))
    backdrop(img, media); header(img, t, "DIDEDAHKAN")
    ktext(None, img, lt, 0.0, "Rupanya:", 265, SER_I, 70)
    ktext(None, img, lt, 0.15, "APLIKASI JUDI.", 345, SER_B, 130, YEL)
    card(img, media)
    for word, label, x in (("tempatan", "TEMPATAN", 120), ("luar", "LUAR NEGARA", 520)):
        ts = next(vt(s) for w_, s, e in WORDS if w_ == word) - vt(23.7)
        if lt > ts:
            a = ease((lt - ts) / 0.2); tag(img, label, x, int(1360 - a * 30), bg=YEL, fg=(15, 15, 15), size=44, a=a)
    credit(img, "Grafik: Paksi (ilustrasi)  |  Sumber: Kosmo!")

# S7: dokumen PDRM - Lamborghini & BMW
doc = Clip(V2C, 80.5, 5.0, speed=0.6)
@scene(vt(28.7), vt(33.4), "punch")
def s7(img, t, lt):
    fr = doc.at(lt).copy()
    D = vt(33.4) - vt(28.7)
    lb = next(vt(s) for w_, s, e in WORDS if w_.startswith("Lamborghini")) - vt(28.7)
    if lt > lb:   # sorotan kuning pada baris Lamborghini & BMW
        p = ease((lt - lb) / 0.5); ov = fr.copy()
        cv2.rectangle(ov, (95, 596), (int(95 + 395 * p), 628), (245, 184, 0), -1)
        fr = cv2.addWeighted(ov, 0.45, fr, 0.55, 0)
    media = view(fr, (80, 480, 420), (150, 540, 300), ease(lt / D))
    backdrop(img, media); header(img, t, "KENYATAAN PDRM")
    ktext(None, img, lt, 0.1, "Turut dirampas:", 265, SER_I, 70)
    ktext(None, img, lt, lb, "Lamborghini & BMW.", 345, SER_B, 120, YEL)
    card(img, media); credit(img, "Kenyataan PDRM, via Astro AWANI")

# S8: pembilang RM82.05 juta (skrin penuh)
loot = Clip(V2C, 100.8, 5.0)
@scene(vt(33.4), vt(38.1), "zoom")
def s8(img, t, lt):
    fr = loot.at(lt)
    big = cv2.resize(view(fr, (126, 428, 324), (150, 450, 280), ease(lt / 5), out=(W, W)), (H, H))[:, (H - W) // 2:(H + W) // 2]
    big = cv2.GaussianBlur(big, (0, 0), 14)
    lay = Image.fromarray((big * 0.28).astype(np.uint8)).convert("RGBA"); img.alpha_composite(lay)
    header(img, t, "ASET DISITA")
    ts = next(vt(s) for w_, s, e in WORDS if w_ == "RM82") - vt(33.4)
    v = 82.05 * ease((lt - ts) / 1.1) if lt > ts else 0
    d = ImageDraw.Draw(img)
    f1, f2 = font(SER_B, 300), font(F + "Inter-Black.otf", 110)
    txt = f"{v:.2f}"; w = f1.getlength(txt)
    d.text(((W - w) / 2, 640), txt, font=f1, fill=YEL, stroke_width=3, stroke_fill=(0, 0, 0))
    ktext(None, img, lt, 0.0, "LEBIH RM", 520, F + "Inter-ExtraBold.otf", 70)
    ktext(None, img, lt, ts + 0.3, "JUTA", 990, F + "Inter-Black.otf", 140)
    ktext(None, img, lt, ts + 1.4, "dibekukan & disita", 1200, SER_I, 80)
    credit(img, "Sumber: PDRM via Kosmo!, 8 Dis 2026")

# S9a: carta tangkapan (grafik sendiri)
@scene(vt(38.1), vt(43.4), "whip")
def s9a(img, t, lt):
    header(img, t, "STATISTIK JUDI")
    ktext(None, img, lt, 0.1, "Tangkapan judi", 265, SER_I, 70)
    ktext(None, img, lt, 0.35, "seluruh negara.", 345, SER_B, 120)
    m = Image.new("RGBA", (CW, CH), (18, 22, 32, 255)); d = ImageDraw.Draw(m)
    data = [("2024", 8000, (120, 130, 150)), ("2025", 7304, (120, 130, 150)), ("2026*", 18991, YEL)]
    fl, fv = font(F + "Inter-ExtraBold.otf", 52), font(SER_B, 84)
    for i, (yr, val, col) in enumerate(data):
        t0 = 0.3 + i * 0.5 if i < 2 else next(vt(s) for w_, s, e in WORDS if w_ == "18,991") - vt(38.1)
        p = ease((lt - t0) / 0.9) if lt > t0 else 0
        y = 140 + i * 240; maxw = CW - 120
        d.text((60, y), yr, font=fl, fill=WHITE)
        bw = maxw * (val / 18991) * p
        d.rounded_rectangle((60, y + 70, 60 + max(bw, 4), y + 150), 14, fill=col)
        if p > 0:
            s = f"{int(val * p):,}"
            tx = min(60 + bw + 20, CW - fv.getlength(s) - 30)
            d.text((tx, y + 66), s, font=fv, fill=WHITE if i < 2 else (15, 15, 15) if tx < 60 + bw else WHITE)
    d.text((60, CH - 80), "*setakat 7 Dis 2026", font=font(F + "Inter-Medium.otf", 30), fill=GREY)
    card(img, np.array(m.convert("RGB"))); credit(img, "Sumber: PDRM via Kosmo!, 8 Dis 2026")

# S9b: 2X (skrin penuh)
@scene(vt(43.4), vt(45.9), "flash")
def s9b(img, t, lt):
    header(img, t, "STATISTIK JUDI")
    d = ImageDraw.Draw(img); s = 1 + 0.6 * (1 - ease(lt / 0.25))
    f = font(SER_B, int(520 * s)); w = f.getlength("2X")
    d.text(((W - w) / 2, 620 - (s - 1) * 300), "2X", font=f, fill=YEL, stroke_width=4, stroke_fill=(0, 0, 0))
    ktext(None, img, lt, 0.3, "lebih dua kali ganda", 1240, SER_I, 84)
    ktext(None, img, lt, 0.5, "berbanding 2025", 1350, F + "Inter-ExtraBold.otf", 64, GREY)
    credit(img, "18,991 (2026) berbanding 7,304 (2025)")

# S10: teaser Bahagian 2
rng = np.random.default_rng(3)
@scene(vt(45.9), TOTAL, "flash")
def s10(img, t, lt):
    header(img, t, "BAHAGIAN 2")
    d = ImageDraw.Draw(img)
    ktext(None, img, lt, 0.1, "Syarikat apa?", 265, SER_B, 120)
    ktext(None, img, lt, 0.5, "Aplikasi apa?", 400, SER_B, 120, YEL)
    # ikon aplikasi kabur (glitch)
    noise = rng.integers(0, 255, (12, 12, 3), dtype=np.uint8)
    icon = cv2.resize(noise, (440, 440), interpolation=cv2.INTER_NEAREST)
    icon = cv2.GaussianBlur(icon, (0, 0), 18)
    ic = Image.fromarray(icon).convert("RGBA"); mk = Image.new("L", (440, 440), 0)
    ImageDraw.Draw(mk).rounded_rectangle((0, 0, 439, 439), 90, fill=255)
    jit = int(rng.integers(-8, 9)) if int(lt * 10) % 7 == 0 else 0
    img.paste(ic, ((W - 440) // 2 + jit, 600), mk)
    fq = font(SER_B, 300); w = fq.getlength("?")
    d.text(((W - w) / 2, 640), "?", font=fq, fill=WHITE, stroke_width=6, stroke_fill=(0, 0, 0))
    ts = next(vt(s) for w_, s, e in WORDS if w_ == "Kami") - vt(45.9)
    if lt > ts:
        a = ease((lt - ts) / 0.3)
        tag(img, "BAHAGIAN 2  |  AKAN DATANG", 140, int(1130 + (1 - a) * 40), size=52, a=a)
    tf = next(vt(s) for w_, s, e in WORDS if w_ == "Follow") - vt(45.9)
    if lt > tf:
        a = ease((lt - tf) / 0.25); pulse = 1 + 0.04 * np.sin(lt * 8)
        fb = font(F + "Inter-Black.otf", int(64 * pulse)); txt = "+ FOLLOW"; w = fb.getlength(txt)
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle(((W - w) / 2 - 50, 1290, (W + w) / 2 + 50, 1400), 55, fill=YEL + (int(255 * a),))
        ld.text(((W - w) / 2, 1305), txt, font=fb, fill=(15, 15, 15, int(255 * a)))
        img.alpha_composite(lay)
    credit(img, "Sumber: Astro AWANI · Kosmo! · Sinar Harian")

# ---------------- render ----------------
def fx_in(arr, kind, lt):
    """Kesan masuk babak: punch/whip/zoom/flash (6-8 frame pertama)."""
    p = lt * FPS
    if kind in ("punch", "zoom", "whip") and p < 8:
        s = 1 + (0.10 if kind != "whip" else 0.05) * (1 - p / 8)
        if kind == "zoom": s = 1 + 0.25 * (1 - ease(p / 8))
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s)
        if kind == "whip": M[0, 2] += 260 * (1 - ease(p / 6))
        arr = cv2.warpAffine(arr, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        k = int(60 * (1 - p / 8)) | 1
        if k > 3:
            ker = np.zeros((1, k), np.float32); ker[0] = 1 / k
            arr = cv2.filter2D(arr, -1, ker if kind == "whip" else cv2.getGaussianKernel(k, k / 4).T)
    if kind == "flash" and p < 6:
        a = 0.85 * (1 - p / 6); arr = (arr * (1 - a) + 255 * a).astype(np.uint8)
    return arr

def progress(img, t):
    ImageDraw.Draw(img).rectangle((0, 0, W * t / TOTAL, 10), fill=RED)

N = int(TOTAL * FPS)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                        "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                        "-pix_fmt", "yuv420p", f"{TMP}/video.mp4"], stdin=subprocess.PIPE)
CUTS = []
for i in range(N):
    t = i / FPS
    for t0, t1, fn, fx in SCENES:
        if t0 <= t < t1: break
    lt = t - t0
    img = BG.copy().convert("RGBA")
    fn(img, t, lt)
    if t >= VO0: subtitles(img, t)
    progress(img, t)
    arr = fx_in(np.array(img.convert("RGB")), fx, lt)
    enc.stdin.write(arr.tobytes())
    if i % 300 == 0: print(f"frame {i}/{N}", flush=True)
enc.stdin.close(); enc.wait()
CUTS = [t0 for t0, _, _, _ in SCENES[1:]]

# ---------------- audio ----------------
SR = 44100
def wav(path, st):
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(st, -1, 1) * 32767).astype("<i2").tobytes())

def whoosh(dur=0.6, peak=0.38, seed=0):
    r = np.random.default_rng(seed); n = int(SR * dur); t = np.arange(n) / SR
    x = r.standard_normal(n); fc = 300 + 5000 * np.exp(-((t - peak) / 0.14) ** 2)
    a = 1 - np.exp(-2 * np.pi * fc / SR); y = np.zeros(n); acc = 0.0
    for k in range(n): acc += a[k] * (x[k] - acc); y[k] = acc
    y -= np.convolve(y, np.ones(64) / 64, "same")
    y *= np.where(t < peak, (t / peak) ** 2, np.exp(-(t - peak) / 0.08)); y /= np.abs(y).max()
    pan = t / dur; return np.stack([y * np.sqrt(1 - pan), y * np.sqrt(pan)], 1) * 0.8

def boom(dur=1.3):
    t = np.arange(int(SR * dur)) / SR; f = 40 + 70 * np.exp(-t * 10)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3) + np.random.default_rng(1).standard_normal(len(t)) * np.exp(-t * 50) * 0.4
    y /= np.abs(y).max(); return np.stack([y, y], 1) * 0.9

def music(total):
    """Latar muzik berita yang tegang (dijana sendiri): denyut bass + tik + pad."""
    n = int(SR * total); t = np.arange(n) / SR; bpm = 100; beat = 60 / bpm
    out = np.zeros(n)
    ph = (t % beat); out += np.sin(2 * np.pi * 52 * ph) * np.exp(-ph * 9) * 0.55
    ph8 = (t % (beat / 2)); hat = np.random.default_rng(5).standard_normal(n)
    hat = hat - np.convolve(hat, np.ones(8) / 8, "same"); out += hat * np.exp(-ph8 * 70) * 0.10
    for fq in (110, 130.81, 164.81):   # Am
        out += 0.06 * (np.sin(2 * np.pi * fq * t) + 0.4 * np.sin(2 * np.pi * fq * 2.003 * t))
    out *= np.clip(t / 2, 0, 1) * np.clip((total - t) / 1.5, 0, 1)
    out /= np.abs(out).max(); return np.stack([out, out * 0.97], 1) * 0.9

wav(f"{TMP}/whoosh.wav", whoosh()); wav(f"{TMP}/boom.wav", boom()); wav(f"{TMP}/music.wav", music(TOTAL))
inputs = ["-ss", str(A_SS), "-t", f"{A:.3f}", "-i", V2C]
if VO: inputs += ["-i", VO]
else: inputs += ["-f", "lavfi", "-t", f"{VO_LEN:.2f}", "-i", "anullsrc=r=44100:cl=stereo"]
inputs += ["-i", f"{TMP}/music.wav", "-i", f"{TMP}/whoosh.wav", "-i", f"{TMP}/boom.wav"]
booms = [0.0, vt(2.3), vt(23.7), vt(43.4), vt(45.9)]
fc = [f"[0:a]aresample={SR},aformat=channel_layouts=stereo,loudnorm=I=-15:TP=-1.5,aresample={SR}[an]",
      f"[1:a]aresample={SR},aformat=channel_layouts=stereo,atempo={TEMPO},loudnorm=I=-14:TP=-1.5,aresample={SR},adelay={int(VO0*1000)}|{int(VO0*1000)}[vo]",
      "[an][vo]amix=inputs=2:normalize=0:duration=longest,asplit=2[sp][sc]",
      "[2:a]volume=0.22[mu]", "[mu][sc]sidechaincompress=threshold=0.04:ratio=6:attack=20:release=350[mud]",
      f"[3:a]volume=0.5,asplit={len(CUTS)}" + "".join(f"[w{j}]" for j in range(len(CUTS))),
      f"[4:a]volume=0.75,asplit={len(booms)}" + "".join(f"[b{j}]" for j in range(len(booms)))]
for j, c in enumerate(CUTS):
    ms = max(0, int((c - 0.38) * 1000)); fc.append(f"[w{j}]adelay={ms}|{ms}[wd{j}]")
for j, c in enumerate(booms):
    ms = int(c * 1000); fc.append(f"[b{j}]adelay={ms}|{ms}[bd{j}]")
fc.append("[sp][mud]" + "".join(f"[wd{j}]" for j in range(len(CUTS))) + "".join(f"[bd{j}]" for j in range(len(booms)))
          + f"amix=inputs={2 + len(CUTS) + len(booms)}:normalize=0:duration=first,alimiter=limit=0.95,atrim=0:{TOTAL:.3f}[ao]")
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[ao]",
                "-c:a", "pcm_s16le", f"{TMP}/audio.wav"], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{TMP}/video.mp4", "-i", f"{TMP}/audio.wav",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT], check=True)
print("OK", OUT, f"{TOTAL:.1f}s")
