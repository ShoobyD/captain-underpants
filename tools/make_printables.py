"""Build the printables: word search, colour-by-numbers page (from the p.145 scan) and answers.

Coordinates of the colouring page are in units of a 1736-wide picture.
"""
import base64
import io
import math
import os
import pathlib
import subprocess
import tempfile

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
K = 2580 / 1736

COLORS = {1: ('צָהֹב', '#ffe14d'), 2: ('כָּחֹל', '#8fd0f7'), 3: ('יָרֹק', '#7fce6b'), 4: ('צֶבַע גּוּף', '#f8c9a8'),
          5: ('חוּם', '#a9714b'), 6: ('אָדֹם', '#e8483b'), 7: ('אָפֹר', '#a9adb5'), 8: ('כָּתֹם', '#ff9d3c')}

# Grey shading of the scan that survives the threshold; wiped inside these polygons.
SHADING = [
    [(752, 974), (764, 974), (766, 1000), (764, 1030), (753, 1055), (748, 1040), (740, 1020), (738, 1005)],
    [(765, 1083), (795, 1082), (815, 1076), (818, 1085), (805, 1115), (765, 1115)],
    [(778, 1008), (790, 1006), (788, 1015), (780, 1019)],
    [(1170, 1158), (1179, 1158), (1183, 1190), (1187, 1215), (1180, 1215), (1170, 1185)],
    [(1198, 1160), (1216, 1160), (1245, 1155), (1250, 1150), (1258, 1158), (1265, 1167), (1275, 1177), (1283, 1187),
     (1283, 1205), (1285, 1296), (1268, 1298), (1258, 1278), (1250, 1262), (1243, 1240), (1236, 1222), (1228, 1205), (1198, 1185)],
    [(1098, 1337), (1160, 1336), (1165, 1324), (1175, 1324), (1180, 1300), (1190, 1298), (1200, 1324), (1207, 1340),
     (1200, 1370), (1165, 1397), (1148, 1394), (1115, 1375), (1098, 1352)],
    [(1415, 1881), (1452, 1882), (1452, 1897), (1448, 1910), (1420, 1910)],
    [(1488, 1900), (1511, 1899), (1519, 1901), (1524, 1911), (1532, 1918), (1530, 1928), (1511, 1933), (1488, 1930)],
    [(1567, 1918), (1576, 1918), (1576, 1926), (1567, 1926)],
    [(105, 2060), (150, 2071), (200, 2081), (250, 2087), (310, 2078), (350, 2066), (358, 2075), (340, 2092),
     (300, 2105), (250, 2112), (200, 2106), (150, 2098), (105, 2088)],
]

# Invisible lines that close the gaps of the drawing. Used only to fill the answer picture.
GAPS = [
    # Harold's hair and arm
    [(255, 1450), (237, 1607)], [(360, 1408), (412, 1412), (430, 1420)], [(655, 1672), (663, 1684)],
    # jet and splash
    [(713, 1492), (744, 1500)], [(1243, 1037), (1262, 1047)], [(1205, 1100), (1290, 1150)], [(1300, 1198), (1300, 1180)],
    [(1101, 1196), (1131, 1178)], [(1183, 1160), (1216, 1218), (1231, 1243), (1243, 1268), (1255, 1286), (1266, 1302), (1265, 1322)], [(1267, 1035), (1278, 1009)], [(1446, 1005), (1468, 1013)],
    [(1428, 918), (1440, 915)], [(1300, 888), (1265, 867)], [(1228, 834), (1252, 831)], [(1030, 212), (1042, 212)],
    [(1030, 560), (1036, 640), (1041, 730)], [(1029, 680), (1040, 692)], [(925, 640), (932, 662), (946, 695)],
    [(803, 763), (832, 778)], [(860, 843), (888, 850)], [(652, 862), (668, 880)], [(830, 1052), (858, 1050)],
    [(482, 284), (498, 262)], [(612, 472), (655, 505)], [(1010, 768), (1016, 772)],
    [(953, 372), (961, 384)], [(1264, 932), (1273, 919)], [(905, 622), (920, 634)],
    # hands
    [(598, 482), (626, 482)], [(1474, 798), (1483, 812)],
    # single drops
    [(90, 247), (98, 231)], [(297, 340), (444, 408)], [(258, 522), (263, 498)], [(420, 560), (605, 618)],
    [(240, 615), (320, 613)], [(370, 653), (476, 659)], [(181, 642), (185, 627), (202, 616), (245, 614)], [(58, 765), (46, 807)], [(355, 748), (370, 748)],
    [(435, 754), (476, 747)], [(518, 1002), (560, 986)], [(1243, 242), (1193, 298)], [(1420, 436), (1348, 513)],
    [(1515, 487), (1452, 510)], [(1495, 592), (1405, 610)], [(1460, 584), (1470, 598)], [(1645, 919), (1670, 924)], [(1520, 1175), (1498, 1136)],
    [(1620, 350), (1597, 355)], [(1625, 624), (1597, 625)], [(1694, 621), (1736, 616)], [(693, 157), (775, 258)],
    [(645, 100), (652, 108)], [(928, 97), (927, 203)],
    # grass line
    [(0, 1772), (258, 1772)], [(596, 1768), (1352, 1776)], [(1655, 1776), (1736, 1776)],
]

# (colour, x, y, size of the printed number; 0 = filled in the answer but not numbered)
SEEDS = [
    (1, 285, 1215, 62), (1, 312, 1367, 0), (1, 353, 1140, 0), (1, 443, 1329, 0),
    (4, 345, 1500, 44), (4, 505, 1735, 40), (4, 672, 1650, 32), (4, 638, 1722, 28), (4, 412, 1888, 26), (4, 461, 1856, 26),
    (3, 320, 1735, 54), (3, 515, 1675, 28), (3, 582, 1762, 0),
    (8, 664, 1556, 36), (8, 487, 1915, 40), (8, 230, 2100, 36), (6, 385, 1945, 28), (6, 536, 1921, 26),
    (5, 1590, 1480, 56), (5, 1325, 1625, 32), (5, 1700, 1655, 32), (5, 1432, 1838, 0), (5, 1493, 1862, 28), (5, 1547, 1862, 28),
    (6, 1423, 1738, 36), (6, 1437, 1672, 0), (6, 1385, 1893, 28), (6, 1492, 1912, 28),
    (4, 765, 475, 40), (4, 640, 578, 40), (4, 1203, 712, 34), (4, 1066, 590, 34), (4, 1083, 706, 0), (4, 1520, 688, 46), (4, 1273, 785, 0),
    (4, 1240, 815, 0), (5, 678, 995, 48), (5, 1105, 1435, 50), (7, 795, 1110, 34), (7, 800, 928, 30), (7, 815, 1002, 0),
    (7, 1165, 1345, 42), (7, 1252, 1110, 34), (7, 1262, 1185, 0),
    (2, 890, 1200, 64), (2, 1000, 850, 64), (2, 1036, 300, 44), (2, 1175, 430, 44), (2, 895, 480, 42), (2, 580, 380, 42), (2, 1300, 650, 40),
    (2, 1590, 1090, 42), (2, 660, 730, 36), (2, 1405, 1255, 32),
    (2, 1118, 1290, 28), (2, 1235, 1290, 28), (2, 1370, 1110, 0), (2, 1330, 780, 0),
    (2, 160, 262, 34), (2, 320, 520, 32), (2, 230, 638, 28), (2, 85, 780, 28), (2, 270, 822, 34), (2, 420, 900, 30),
    (2, 480, 1080, 28), (2, 1300, 130, 32), (2, 1345, 338, 32), (2, 1478, 358, 30), (2, 1605, 444, 26), (2, 1535, 556, 28), (2, 953, 290, 0),
    (2, 1675, 905, 28), (2, 1610, 1255, 28), (2, 1700, 325, 28), (2, 1700, 600, 28), (2, 652, 50, 28), (2, 922, 50, 0),
    (2, 730, 1617, 0), (2, 727, 1868, 0),
    (3, 900, 1960, 80), (3, 130, 1890, 64), (3, 1690, 1850, 0),
]

# Phrases by direction; in the grid they are written without the space.
PHRASES = {
    (0, 1): ['פרופסור פיפיקקי', 'כלבלב הכיווצים', 'מר פיפיש', 'בית הספר', 'מטוס נייר', 'קומיקס'],
    (1, 0): ['גורג והרולד', 'מכונת השמות', 'דפדופורמה', 'רובוט ענק', 'פיקווה', 'טוסטוס'],
    (1, 1): ['קפטן תחתונים', 'נשר הניפוחים', 'שם מטופש', 'פלמינגו', 'גרביל'],
}
# The approved board. Rows are in reading order: the first letter is the rightmost cell.
GRID = """
נכלבלבהכיווצים
קשפשמביתהספרןמ
רפרלשפלצספטטגכ
ובטהמםאלסכומוו
בנפןנימפוצסדרנ
וויחתינטחאטפגת
טוקכוחפגוהודוה
עפופגלתוופסוהש
נפותצרווחסשפרמ
קנהןפלבקנילווו
למטוסנייריםרלת
סוקומיקסלמםמדם
ןסשפמרפיפישהחע
פרופסורפיפיקקי
""".split()
N = len(GRID)
MARKS = ['#e6194b', '#0b84d8', '#2a9d3a', '#8e44ad', '#e67e00', '#00897b', '#c2185b', '#5d4037', '#3949ab',
         '#7a8b00', '#d84315', '#00838f', '#6a1b9a', '#455a64', '#ad1457', '#1b5e20', '#1565c0']


def pts(p):
    return (np.array(p) * K).round().astype('int32')


def line_art():
    grey = cv2.imdecode(np.fromfile(os.path.join(ROOT, 'images/p145-hose.jpg'), np.uint8), 0)
    grey = cv2.resize(grey, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    ink = (cv2.GaussianBlur(grey, (0, 0), 1.8) < 78).astype('uint8')

    def drop(mask, area):
        _, lab, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        keep = st[:, 4] >= area
        keep[0] = False
        return keep[lab].astype('uint8')
    for p in SHADING:
        cv2.fillPoly(ink, [pts(p)], 0)
    ink = drop(ink, 260)
    return 1 - drop(1 - ink, 150)


def answer(ink):
    walls = ink.copy()
    for p in GAPS:
        cv2.polylines(walls, [pts(p)], False, 1, 4)
    _, lab = cv2.connectedComponents(1 - walls, connectivity=4)
    sky = {lab[int(20 * K), int(850 * K)], lab[int(1650 * K), int(900 * K)]}
    out = np.full((*ink.shape, 3), 255, 'uint8')
    owner = {}
    for n, x, y, _ in SEEDS:
        r = lab[int(y * K), int(x * K)]
        if r == 0:
            print('seed on a line:', n, x, y)
            continue
        if r in sky:
            print('leaks to the background:', n, x, y)
            continue
        if owner.setdefault(r, n) != n:
            print('two colours in one area:', owner[r], n, x, y)
        out[lab == r] = [int(COLORS[n][1][i:i + 2], 16) for i in (1, 3, 5)]
    grown = cv2.erode(out, np.ones((5, 5), 'uint8'))  # close the thin invisible walls
    out[(walls == 1) & (ink == 0)] = grown[(walls == 1) & (ink == 0)]
    out[ink == 1] = 0
    return out


def uri(arr, fmt='PNG'):
    b = io.BytesIO()
    Image.fromarray(arr).save(b, fmt, optimize=True)
    return f'data:image/{fmt.lower()};base64,' + base64.b64encode(b.getvalue()).decode()


def word_search():
    """Find every phrase on the board: [(phrase, first cell, last cell)], longest first."""
    assert all(len(row) == N for row in GRID)

    def hits(word):
        k = len(word) - 1
        return [(r, c, a, b) for r in range(N) for c in range(N) for a in (-1, 0, 1) for b in (-1, 0, 1)
                if (a or b) and 0 <= r + a * k < N and 0 <= c + b * k < N
                and all(GRID[r + a * i][c + b * i] == ch for i, ch in enumerate(word))]
    found = []
    for way, phrases in PHRASES.items():
        for p in phrases:
            word = p.replace(' ', '')
            at = hits(word)
            assert len(at) == 1 and at[0][2:] == way, (p, at)
            r, c, a, b = at[0]
            found.append((p, (r, c), (r + a * (len(word) - 1), c + b * (len(word) - 1))))
    return sorted(found, key=lambda f: -len(f[0].replace(' ', '')))


def capsules(found):
    """Coloured outlines around the phrases, in cell units; columns count from the right."""
    out = ''
    for (_, (r, c), (r2, c2)), colour in zip(found, MARKS):
        x, y, dx, dy = N - c - .5, r + .5, c - c2, r2 - r
        out += (f'<rect x="-.36" y="-.36" width="{math.hypot(dx, dy) + .72:.3f}" height=".72" rx=".36" fill="{colour}" fill-opacity=".14" '
                f'stroke="{colour}" stroke-width=".06" transform="translate({x},{y}) rotate({math.degrees(math.atan2(dy, dx)):.2f})"/>')
    return f'<svg viewBox="0 0 {N} {N}">{out}</svg>'


CSS = '''@page{size:A4;margin:0}
@font-face{font-family:Comic;src:url(FONT);font-weight:100 800}
*{box-sizing:border-box;margin:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font-family:Comic,Arial;font-weight:600;color:#000}
.page{width:210mm;height:296.5mm;padding:11mm 12mm;overflow:hidden;break-after:page;display:flex;flex-direction:column;align-items:center;background:#fff}
.page:last-child{break-after:auto}
header{width:100%;display:flex;justify-content:space-between;align-items:center;gap:6mm}
h1{font-size:25pt;font-weight:800;line-height:1.35;border:1mm solid #000;padding:0 6mm 1.5mm;box-shadow:1.4mm 1.4mm 0 #000}
.who{font-size:14pt;white-space:nowrap}.who i{display:inline-block;width:46mm;border-bottom:.4mm solid #000}
.how{font-size:15pt;margin:5mm 0 4mm;text-align:center;line-height:1.5}
.legend{display:grid;grid-template-columns:repeat(4,1fr);gap:2mm 4mm;width:100%;margin:3mm 0}
.legend span{border:.6mm solid #000;border-radius:3mm;padding:0 3mm 1mm;font-size:14pt;display:flex;gap:3mm;align-items:center;justify-content:center}
.legend b{font-size:17pt}.legend i{width:7mm;height:5mm;border:.4mm solid #000;margin-top:1mm}
.art{position:relative;width:174mm;direction:ltr;border:.8mm solid #000}
.art img{display:block;width:100%}
.art svg{position:absolute;inset:0;width:100%;height:100%}
.art text{font:700 1px Arial;text-anchor:middle;dominant-baseline:central;fill:#000;stroke:#fff;paint-order:stroke;stroke-width:6px;stroke-linejoin:round}
.board{position:relative;direction:rtl;border:1mm solid #000}
.board svg{position:absolute;inset:0;width:100%;height:100%}
.grid{border-collapse:collapse}
.grid td{width:12.3mm;height:12.3mm;text-align:center;vertical-align:middle;font-size:20pt;line-height:1;border:.2mm solid #999;padding:0 0 1.3mm}
.words{display:flex;flex-wrap:wrap;justify-content:center;gap:2.2mm;width:100%;margin-top:5mm}
.words span{border:.6mm solid var(--c,#000);border-radius:3mm;font-size:14pt;padding:0 3.5mm 1.2mm}'''


def build():
    found = word_search()
    ink = line_art()
    key = answer(ink)
    h, w = ink.shape
    nums = ''.join(f'<text x="{x}" y="{y}" style="font-size:{s}px">{n}</text>' for n, x, y, s in SEEDS if s)
    svg = f'<svg viewBox="0 0 1736 {h / K:.1f}">{nums}</svg>'
    lines = np.where(ink == 1, 0, 255).astype('uint8')

    def head(t, who=True):
        return f'<header><h1>{t}</h1>' + ('<p class="who">שֵׁם: <i></i></p>' if who else '') + '</header>'

    def legend(paint):
        return '<div class="legend">' + ''.join(
            f'<span><b>{n}</b>{t}' + (f'<i style="background:{c}"></i>' if paint else '') + '</span>' for n, (t, c) in COLORS.items()) + '</div>'

    def table(show):
        rows = ''.join('<tr>' + ''.join(f'<td>{ch}</td>' for ch in row) + '</tr>' for row in GRID)
        chips = ''.join(f'<span{f" style=--c:{k}" if show else ""}>{f[0]}</span>' for f, k in zip(found, MARKS))
        return f'<div class="board"><table class="grid">{rows}</table>{capsules(found) if show else ""}</div><div class="words">{chips}</div>'

    ws = (f'<section class="page">{head("תִּפְזֹרֶת")}<p class="how" style="font-size:13.5pt;margin:4mm 0 3mm">מִצְאוּ אֶת {len(found)} הַבִּטּוּיִים מֵהַסֵּפֶר: מִיָּמִין לִשְׂמֹאל, מִלְמַעְלָה לְמַטָּה, אוֹ בַּאֲלַכְסוֹן.<br>'
          f'בִּטּוּי שֶׁל שְׁתֵּי מִלִּים כָּתוּב בַּלּוּחַ בְּלִי רֶוַח.</p>{table(False)}</section>')
    colour = (f'<section class="page">{head("צוֹבְעִים לְפִי מִסְפָּרִים")}{legend(False)}<div class="art"><img src="{uri(lines)}" alt="">{svg}</div>'
              f'<p class="how" style="margin:3mm 0 0;font-size:13pt">כָּל טִפּוֹת הַמַּיִם כְּחֻלּוֹת. מָה שֶׁאֵין בּוֹ מִסְפָּר נִשְׁאָר לָבָן.</p></section>')
    solved = (f'<section class="page">{head("תשובות: תפזורת", False)}<p class="how"></p>{table(True)}</section>'
              f'<section class="page">{head("תשובות: דף צביעה", False)}{legend(True)}<div class="art"><img src="{uri(key)}" alt=""></div></section>')

    font = pathlib.Path(ROOT, 'src/font/PlaypenSansHebrew.ttf').as_uri()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        def chrome(*a):
            subprocess.run([CHROME, '--headless', '--disable-gpu', '--allow-file-access-from-files', f'--user-data-dir={tmp}/profile', *a],
                           check=True, capture_output=True, timeout=120)
        for i, (name, body, thumb) in enumerate([('תפזורת', ws, 'print-word-search'), ('דף צביעה', colour, 'print-colouring'), ('תשובות להורה', solved, None)]):
            page = pathlib.Path(tmp, f'{i}.html')
            page.write_text(f'<!DOCTYPE html><html lang="he" dir="rtl"><meta charset="utf-8"><title>{name}</title><style>{CSS.replace("FONT", font)}</style>{body}</html>',
                            encoding='utf-8')
            chrome('--no-pdf-header-footer', f'--print-to-pdf={os.path.join(ROOT, name + ".pdf")}', page.as_uri())
            if thumb:
                chrome('--window-size=794,1121', '--force-device-scale-factor=1.5', '--hide-scrollbars', f'--screenshot={tmp}/t.png', page.as_uri())
                Image.open(f'{tmp}/t.png').convert('RGB').save(os.path.join(ROOT, 'images', thumb + '.jpg'), quality=88)
    print('done')


if __name__ == '__main__':
    build()

