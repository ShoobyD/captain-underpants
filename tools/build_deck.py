"""Build the single-file deck: inline the font and the cropped images."""
import base64
import io
import json
import os
import re
from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def data(mime, raw):
    return f'data:{mime};base64,' + base64.b64encode(raw).decode()


def font():
    f = TTFont(os.path.join(ROOT, 'src/font/PlaypenSansHebrew.ttf'))
    s = subset.Subsetter(subset.Options(layout_features=['*']))
    s.populate(unicodes=[*range(0x20, 0x7F), *range(0x591, 0x5F5), 0x2013, 0x201C, 0x201D, 0xFB1D, *range(0xFB2A, 0xFB4F)])
    s.subset(f)
    f.flavor = 'woff2'
    out = io.BytesIO()
    f.save(out)
    return data('font/woff2', out.getvalue())


def image(m):
    """{{img:name}} or {{img:name|x1,y1,x2,y2}} with the crop as fractions."""
    im = Image.open(os.path.join(ROOT, 'images', m[1] + '.jpg'))
    if m[2]:
        x1, y1, x2, y2 = map(float, m[2].split(','))
        im = im.crop((round(x1 * im.width), round(y1 * im.height), round(x2 * im.width), round(y2 * im.height)))
    im.thumbnail((1300, 1300), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, 'JPEG', quality=84)
    return data('image/jpeg', out.getvalue())


def names():
    """Read the three name tables from docs/context.md."""
    text = open(os.path.join(ROOT, 'docs/context.md'), encoding='utf-8').read()
    rows = re.findall(r'^\| ([א-ת]) \| (.+?) \| (.+?) \| (.+?) \|$', text, re.M)
    assert len({r[0] for r in rows}) == len(rows) == 22, len(rows)
    return json.dumps({r[0]: r[1:] for r in rows}, ensure_ascii=False)


html = open(os.path.join(ROOT, 'src/deck.html'), encoding='utf-8').read()
html = re.sub(r'\{\{img:([\w-]+)(?:\|([\d.,]+))?\}\}', image, html).replace('{{font}}', font()).replace('{{names}}', names())
assert '{{' not in html
with open(os.path.join(ROOT, 'מצגת.html'), 'w', encoding='utf-8', newline='') as f:
    f.write(html.rstrip('\n').replace('\n', '\r\n') + '\r\n\r\n')
print(f'{len(html) / 1e6:.1f} MB')

