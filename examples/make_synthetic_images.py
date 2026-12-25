"""Generate synthetic placeholder skin images for examples/synthetic_csv.

These are procedurally drawn illustrations, NOT clinical images and NOT
derived from any patient data. They exist so the PanDerm inference path and
image loading can be exercised before de-identified hospital data arrives.
Burrow tracks are drawn from the polyline_xy coordinates in
burrow_tracks.csv (128x128 coordinate space, scaled x4 onto 512x512).
"""
import math, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).parent / "synthetic_csv" / "images"
S = 512
SCALE = 4  # polyline coordinate space 128 -> 512

def skin_base(seed, tone=(222, 178, 150), circular=False):
    rng = random.Random(seed)
    img = Image.new("RGB", (S, S), tone)
    px = img.load()
    for y in range(S):
        for x in range(S):
            n = rng.randint(-14, 14)
            blotch = int(10 * math.sin(x / 47.0 + seed) * math.cos(y / 53.0))
            px[x, y] = tuple(max(0, min(255, c + n + blotch)) for c in tone)
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    d = ImageDraw.Draw(img, "RGBA")
    # faint skin lines
    for i in range(60):
        x0, y0 = rng.randrange(S), rng.randrange(S)
        ang, ln = rng.uniform(0, 6.28), rng.uniform(20, 70)
        d.line([(x0, y0), (x0 + ln * math.cos(ang), y0 + ln * math.sin(ang))],
               fill=(190, 140, 115, 60), width=1)
    if circular:  # dermoscopy vignette
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).ellipse([8, 8, S - 8, S - 8], fill=255)
        black = Image.new("RGB", (S, S), (18, 14, 12))
        img = Image.composite(img, black, mask.filter(ImageFilter.GaussianBlur(6)))
        d = ImageDraw.Draw(img, "RGBA")
    return img, d

def burrow(d, points, width=7, alpha=200, endpoint=True):
    pts = [(x * SCALE, y * SCALE) for x, y in points]
    # smooth through points
    smooth = []
    for i in range(len(pts) - 1):
        for t in [j / 20 for j in range(20)]:
            smooth.append((pts[i][0] + (pts[i+1][0]-pts[i][0]) * t,
                           pts[i][1] + (pts[i+1][1]-pts[i][1]) * t))
    smooth.append(pts[-1])
    wavy = [(x + 3 * math.sin(i / 6.0), y + 3 * math.cos(i / 6.0))
            for i, (x, y) in enumerate(smooth)]
    d.line(wavy, fill=(150, 105, 80, alpha), width=width + 4, joint="curve")
    d.line(wavy, fill=(105, 72, 52, alpha), width=width, joint="curve")
    d.line(wavy, fill=(70, 45, 32, alpha), width=2, joint="curve")
    if endpoint:  # dark triangular mite endpoint
        ex, ey = wavy[-1]
        d.ellipse([ex-9, ey-9, ex+9, ey+9], fill=(45, 28, 20, 230))

def papules(d, seed, count, r=(7, 14), color=(196, 96, 84)):
    rng = random.Random(seed)
    for _ in range(count):
        x, y = rng.randrange(60, S-60), rng.randrange(60, S-60)
        rr = rng.randrange(*r)
        d.ellipse([x-rr, y-rr, x+rr, y+rr], fill=color + (170,))
        d.ellipse([x-rr//2, y-rr//2, x+rr//2, y+rr//2], fill=(220, 130, 110, 170))

def excoriations(d, seed, count):
    rng = random.Random(seed)
    for _ in range(count):
        x, y = rng.randrange(70, S-70), rng.randrange(70, S-70)
        ang = rng.uniform(0, 6.28)
        for off in (-6, 0, 6):
            d.line([(x, y+off), (x + 55*math.cos(ang), y+off + 55*math.sin(ang))],
                   fill=(165, 70, 55, 190), width=3)

def crusts(d, seed, count):
    rng = random.Random(seed)
    for _ in range(count):
        x, y = rng.randrange(50, S-50), rng.randrange(50, S-50)
        rr = rng.randrange(10, 26)
        d.ellipse([x-rr, y-rr//2, x+rr, y+rr//2], fill=(150, 110, 70, 200))
        d.ellipse([x-rr//2, y-rr//3, x+rr//2, y+rr//3], fill=(120, 85, 50, 200))

def finish(img, name):
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, S-26, S, S], fill=(0, 0, 0, 150))
    d.text((10, S-19), "SYNTHETIC ILLUSTRATION - NOT A CLINICAL IMAGE",
           fill=(255, 230, 180, 255))
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / name, quality=90)
    print("wrote", OUT / name)

def main():
    # SYN_I001: dermoscopy, interdigital, day 0. B001 serpiginous + B002 linear,
    # 5 papules, 3 excoriations (lesions.csv).
    img, d = skin_base(1, circular=True)
    papules(d, 11, 5); excoriations(d, 12, 3)
    burrow(d, [(10,20),(30,35),(55,30),(80,50)], endpoint=True)
    burrow(d, [(15,80),(60,85),(110,82)], width=5, alpha=160, endpoint=False)
    finish(img, "syn_i001.jpg")

    # SYN_I002: same episode, day 14 follow-up - tracks fainter, fewer lesions.
    img, d = skin_base(2, tone=(226, 186, 160), circular=True)
    papules(d, 21, 2); excoriations(d, 22, 1)
    burrow(d, [(10,20),(30,35),(55,30),(80,50)], width=5, alpha=90, endpoint=False)
    finish(img, "syn_i002.jpg")

    # SYN_I003: clinical photo, back, day 0. B003 curved (no polyline recorded,
    # drawn illustratively), 20 crusts.
    img, d = skin_base(3, tone=(214, 168, 140))
    crusts(d, 31, 20); papules(d, 32, 8)
    burrow(d, [(25,90),(45,70),(70,78),(95,55)], width=6, alpha=170, endpoint=False)
    finish(img, "syn_i003.jpg")

if __name__ == "__main__":
    main()
