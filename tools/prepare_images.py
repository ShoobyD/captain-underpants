"""Crop and clean the drawings from the book scans. Originals are only read."""
import glob
import os
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCANS, OUT = os.path.join(ROOT, 'סריקות'), os.path.join(ROOT, 'images')
# Boxes are in preview pixels: the long side of every scan scaled to 1300.
K = 4000 / 1300
CROPS = [  # name, scan, box (x1, y1, x2, y2), colour?
    ('cover', 'כריכה קדמית', (128, 66, 878, 1262), True),
    ('cover-hero', 'כריכה קדמית', (140, 480, 805, 965), True),
    ('cover-robot', 'כריכה קדמית', (492, 412, 835, 725), True),
    ('cover-boys', 'כריכה קדמית', (116, 815, 340, 1045), True),
    ('back-blackboard', 'כריכה אחורית', (225, 122, 672, 318), True),
    ('p000-chase', 'עמוד שער', (128, 372, 818, 925), False),
    ('p058-class-laughs', '58', (642, 75, 1192, 690), False),
    ('p059-small-robot', '58', (18, 490, 622, 865), False),
    ('p078-giant-robot', '78', (690, 300, 1245, 860), False),
    ('p079-school-zapped', '78', (92, 135, 668, 640), False),
    ('p086-professor', '86', (640, 465, 1262, 870), False),
    ('p088-city', '88', (668, 370, 1275, 860), False),
    ('p090-tables-1-2', '90', (660, 405, 1250, 760), False),
    ('p091-table-3', '90', (105, 400, 610, 880), False),
    ('p116-giant-finger', '116', (645, 100, 1232, 890), False),
    ('p117-growing', '116', (45, 30, 630, 595), False),
    ('p144-krupp-dressing', '144', (668, 460, 1235, 880), False),
    ('p145-hose', '144', (30, 5, 655, 780), False),
    ('p146-arrest', '146', (642, 55, 1262, 490), False),
    ('p147-letter', '146', (75, 212, 600, 762), False),
    ('p148-prison-laughs', '148', (642, 10, 1255, 875), False),
    ('p149-tree-house', '148', (60, 560, 632, 925), False),
]

# Areas outside the drawing (table edge, fingers, stray lettering) painted over.
# Polygons use the same preview pixels as the boxes.
WHITE = {
    'p000-chase': [[(122, 372), (325, 372), (325, 384), (240, 402), (122, 402)],
                   [(440, 372), (700, 372), (700, 402), (560, 402), (470, 384)]],
    'p117-growing': [[(300, 30), (630, 30), (630, 116), (500, 72), (335, 34)]],
    'p145-hose': [[(470, 5), (655, 5), (655, 66), (600, 40)], [(30, 5), (44, 5), (38, 400), (30, 400)]],
    'p146-arrest': [[(642, 55), (800, 55), (642, 74)]],
    'p149-tree-house': [[(60, 850), (170, 905), (255, 925), (60, 925)], [(462, 880), (632, 850), (632, 925), (455, 925)]],
}


def load(key):
    path = next(p for p in glob.glob(os.path.join(SCANS, '*.jpg')) if key in os.path.basename(p))
    return ImageOps.exif_transpose(Image.open(path)).convert('RGB')


def clean_grey(im):
    """Even out the lighting so paper is white and ink is black."""
    g = np.asarray(im.convert('L'))
    small = cv2.resize(g, None, fx=.125, fy=.125, interpolation=cv2.INTER_AREA)
    paper = np.percentile(small, 97)
    bg = cv2.GaussianBlur(cv2.dilate(small, np.ones((41, 41), np.uint8)), (0, 0), 25)
    bg = np.maximum(cv2.resize(bg, g.shape[::-1]).astype(float), paper * .72)
    n = np.clip((g / bg - .12) / (.93 - .12), 0, 1)
    return Image.fromarray((n * 255).astype(np.uint8))


def clean_colour(im):
    a = np.asarray(im).astype(float)
    lo, hi = np.percentile(a, 1), np.percentile(a, 99)
    im = Image.fromarray((np.clip((a - lo) / (hi - lo), 0, 1) * 255).astype(np.uint8))
    hsv = np.asarray(im.convert('HSV')).astype(float)
    hsv[..., 1] = np.clip(hsv[..., 1] * 1.12, 0, 255)
    return Image.fromarray(hsv.astype(np.uint8), 'HSV').convert('RGB')


def main():
    os.makedirs(OUT, exist_ok=True)
    thumbs = []
    for name, key, box, colour in CROPS:
        im = load(key).crop([round(v * K) for v in box])
        im = clean_colour(im) if colour else clean_grey(im)
        for poly in WHITE.get(name, []):
            ImageDraw.Draw(im).polygon([((x - box[0]) * K, (y - box[1]) * K) for x, y in poly], fill='white')
        im.thumbnail((1600, 1600), Image.LANCZOS)
        im.save(os.path.join(OUT, name + '.jpg'), quality=88)
        t = im.convert('RGB')
        t.thumbnail((380, 340))
        thumbs.append((name, t))
    cols = 5
    rows = -(-len(thumbs) // cols)
    sheet = Image.new('RGB', (cols * 400, rows * 380), '#ffc93c')
    d = ImageDraw.Draw(sheet)
    for i, (name, t) in enumerate(thumbs):
        x, y = i % cols * 400 + 10, i // cols * 380 + 8
        sheet.paste(t, (x, y))
        d.text((x, y + 346), name, fill='black', font_size=18)
    sheet.save(sys.argv[1] if len(sys.argv) > 1 else os.path.join(OUT, '_contact-sheet.jpg'), quality=88)


main()

