#!/usr/bin/env python3
"""Buang watermark TikTok dengan inpainting OpenCV (hanya piksel logo, bukan seluruh kotak).
Guna: buang_watermark.py input.mp4 output.mp4 "x,y,w,h,t0,t1" ["x,y,w,h,t0,t1" ...]
"""
import subprocess, sys
import numpy as np, cv2

src, dst, *specs = sys.argv[1:]
boxes = [tuple(float(v) for v in s.split(",")) for s in specs]
W, H, FPS = 576, 1024, 30

dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                       stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", src,
                        "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "12", "-preset", "fast",
                        "-pix_fmt", "yuv420p", "-c:a", "copy", dst], stdin=subprocess.PIPE)
kern = np.ones((5, 5), np.uint8)
n = 0
while True:
    buf = dec.stdout.read(W * H * 3)
    if len(buf) < W * H * 3: break
    f = np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy(); t = n / FPS
    for x, y, w, h, t0, t1 in boxes:
        if not (t0 <= t <= t1): continue
        x, y, w, h = int(x), int(y), int(w), int(h)
        roi = f[y:y + h, x:x + w]
        mx, mn = roi.max(2).astype(int), roi.min(2).astype(int)
        # logo TikTok = putih terang, cyan, merah jambu (tepu)
        m = ((mx > 190) | ((mx - mn) > 90)).astype(np.uint8) * 255
        m = cv2.dilate(m, kern, iterations=1)
        f[y:y + h, x:x + w] = cv2.inpaint(roi, m, 4, cv2.INPAINT_TELEA)
    enc.stdin.write(f.tobytes()); n += 1
enc.stdin.close(); enc.wait(); dec.wait()
print("frames", n)
