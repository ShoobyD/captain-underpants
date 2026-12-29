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
    ('p048-krupp', '48–49', (660, 185, 1015, 575), False),
    ('p049-machines', '48–49', (120, 500, 652, 895), False),
    ('p074-professor', '74', (690, 20, 1255, 530), False),
    ('p075-enlarging', '74', (118, 590, 680, 890), False),
]

# "Flip-O-Rama" pages: the printed frame is straightened to a rectangle, so that the two
# drawings of a pair sit exactly on each other. Corners are in full scan pixels, clockwise
# from top left. The last pair of numbers moves the horizon (from, to; share of the height).
FLIPS = [
    ('flip-kick-1', 'עמוד 131', [(386, 413), (2304, 492), (2327, 2853), (391, 2848)], None),
    ('flip-kick-2', 'עמוד 133', [(393, 288), (2301, 429), (2309, 2685), (462, 2717)], None),
    ('flip-jump-1', 'עמוד 135', [(374, 522), (2404, 614), (2407, 3031), (458, 3046)], (.621, .627)),
    ('flip-jump-2', 'עמוד 137', [(682, 332), (2404, 498), (2463, 2605), (753, 2569)], (.633, .627)),
]
FLIP_W, FLIP_H, FLIP_EDGE = 960, 1190, 24  # the edge cut away holds the printed frame

# Areas outside the drawing (table edge, fingers, stray lettering) painted over.
# Polygons use the same preview pixels as the boxes.
WHITE = {
    'p000-chase': [[(122, 372), (325, 372), (325, 384), (240, 402), (122, 402)],
                   [(440, 372), (700, 372), (700, 402), (560, 402), (470, 384)]],
    'p048-krupp': [[(935, 185), (1015, 185), (1015, 345), (965, 345)]],
    'p074-professor': [[(690, 20), (850, 20), (690, 85)], [(1225, 20), (1255, 20), (1255, 110)]],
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


def straighten(im, corners, horizon):
    m = cv2.getPerspectiveTransform(np.float32(corners), np.float32([(0, 0), (FLIP_W, 0), (FLIP_W, FLIP_H), (0, FLIP_H)]))
    x, y = np.meshgrid(np.arange(FLIP_W, dtype=np.float32), np.arange(FLIP_H, dtype=np.float32))
    if horizon:
        y = np.interp(y, [0, horizon[1] * FLIP_H, FLIP_H], [0, horizon[0] * FLIP_H, FLIP_H]).astype(np.float32)
    src = cv2.perspectiveTransform(np.stack([x, y], -1).reshape(-1, 1, 2), np.linalg.inv(m)).reshape(FLIP_H, FLIP_W, 2)
    a = cv2.remap(cv2.GaussianBlur(np.asarray(im), (0, 0), .8), src.astype(np.float32), None, cv2.INTER_LINEAR)
    return Image.fromarray(a).crop((FLIP_EDGE, FLIP_EDGE, FLIP_W - FLIP_EDGE, FLIP_H - FLIP_EDGE))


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
    jobs = [(name, key, box, colour, None) for name, key, box, colour in CROPS]
    jobs += [(name, key, corners, False, horizon) for name, key, corners, horizon in FLIPS]
    for name, key, box, colour, horizon in jobs:
        if name.startswith('flip'):
            im = clean_grey(straighten(load(key), box, horizon))
        else:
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

