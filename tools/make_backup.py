"""Print the built deck to a PDF: one page per slide, every step revealed."""
import os
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
CSS = """<style>
@page{size:1600px 900px;margin:0}
*,*::before{animation:none!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
html,body{height:auto;overflow:visible}
#stage{position:static;width:1600px;height:auto;transform:none!important;overflow:visible}
.slide{position:relative;inset:auto;width:1600px;height:900px;visibility:visible;break-after:page;break-inside:avoid}
.slide:last-of-type{break-after:auto}
[data-step]{visibility:visible}
#bar,#mute,#home{display:none}
</style>"""
# The machine cannot run on paper, so its page shows the example from the book.
EXAMPLE = """<script>
$('first').value = 'בני'; $('last').value = 'פיפיש';
const ex = sillyName('בני', 'פיפיש');
reels.forEach((r, i) => { r.className = 'reel stop'; r.firstElementChild.textContent = ex[i]; });
result(`${ex[0]} ${ex[1]}־${ex[2]}!`, 'win');
</script>"""

html = (ROOT / 'מצגת.html').read_text(encoding='utf-8')
assert html.count('</head>') == html.count('</body>') == 1
html = html.replace('</head>', CSS + '</head>').replace('</body>', EXAMPLE + '</body>')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    page = pathlib.Path(tmp, 'deck.html')
    page.write_text(html, encoding='utf-8')
    subprocess.run([CHROME, '--headless', '--disable-gpu', f'--user-data-dir={tmp}/profile', '--no-pdf-header-footer',
                    f'--print-to-pdf={ROOT / "גיבוי.pdf"}', page.as_uri()], check=True, capture_output=True, timeout=110)
print(f'{os.path.getsize(ROOT / "גיבוי.pdf") / 1e6:.1f} MB')

