"""Render images/share.jpg (1200x630), the picture shown when the link is shared. Run after build_deck.py."""
import base64
import pathlib
import re
import subprocess
import tempfile
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
style = re.search(r'<style>.*?</style>', (ROOT / 'מצגת.html').read_text(encoding='utf-8'), re.S)[0]
hero = base64.b64encode((ROOT / 'images/cover-hero.jpg').read_bytes()).decode()
PAGE = f"""<!DOCTYPE html><html lang="he" dir="rtl"><meta charset="utf-8">{style}
<div class="slide rays" style="visibility:visible;width:1200px;height:630px;inset:0 auto auto 0">
<div class="panel" style="right:50px;top:50px;width:500px;height:520px;transform:rotate(2deg)"><img src="data:image/jpeg;base64,{hero}" style="object-position:35% 50%"></div>
<h1 class="t1" style="left:30px;top:50px;width:600px;font-size:112px;-webkit-text-stroke-width:22px">קֶפְּטֶן<br>תַּחְתּוֹנִים</h1>
<p class="say" style="left:60px;top:420px;width:540px;font-size:46px;background:#fff36b;transform:rotate(1.5deg)">הַמַּצֶּגֶת שֶׁל אִיתָמָר</p>
</div></html>"""

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    page, shot = pathlib.Path(tmp, 'share.html'), pathlib.Path(tmp, 'share.png')
    page.write_text(PAGE, encoding='utf-8')
    subprocess.run([CHROME, '--headless', '--disable-gpu', f'--user-data-dir={tmp}/profile', '--window-size=1200,800', '--hide-scrollbars',
                    f'--screenshot={shot}', page.as_uri()], check=True, capture_output=True, timeout=60)
    Image.open(shot).convert('RGB').crop((0, 0, 1200, 630)).save(ROOT / 'images/share.jpg', quality=85)
print(f"{(ROOT / 'images/share.jpg').stat().st_size / 1e3:.0f} KB")

