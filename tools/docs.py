"""Build the static reading edition from this repository's Markdown subset."""
from pathlib import Path
import html
import re

base = Path(__file__).resolve().parents[1] / "docs"
def inline(s):
    def repl(m):
        pic, title, url = m.groups()
        if pic:
            return f'<a href="{url}"><img src="{url}" alt="{title}" loading="lazy"></a>'
        if url.endswith(".md") and not url.startswith("https:") and (p.parent/url).resolve().is_relative_to(base):
            url = url[:-3]+".html"
        return f'<a href="{url}">{title}</a>'
    s = re.sub(r'(!?)\[([^\]]*)\]\(([^)]+)\)', repl, html.escape(s))
    s = re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',s)
    return re.sub(r'\x60([^\x60]+)\x60',r'<code>\1</code>',s)

def render(src):
    rows = []
    table = False
    for text in src.splitlines()+['']:
        if text.startswith('|'):
            if text.startswith('|---') or text.startswith('| ---'):
                continue
            tag = 'td' if table else 'th'
            if not table:
                rows.append('<div class="scroll"><table>')
            table = True
            rows.append('<tr>'+''.join(f'<{tag}>{inline(c)}</{tag}>' for c in text.strip('|').split('|'))+'</tr>')
            continue
        if table:
            rows.append('</table></div>')
            table = False
        if not text:
            continue
        tag = 'p'
        h = re.match(r'^(#{1,4}) (.*)', text)
        if h:
            tag = f'h{len(h[1])}'
            text = h[2]
        rows.append(f'<{tag}>{inline(text)}</{tag}>')
    return '\n'.join(rows)

for p in [*base.glob('course/**/*.md'),*base.glob('psg/**/*.md')]:
    src = p.read_text(encoding='utf8')
    title = html.escape(src.splitlines()[0].lstrip('# '))
    root = '../' * (len(p.relative_to(base).parts)-1)
    home = "https://github.com/denjhang/Turing6502/tree/Chiptune"
    nav = f'<a href="{home}">Chiptune</a>'
    if p.is_relative_to(base/'psg'):
        nav = f'<a href="{root}psg/README.html">TTL / 音源</a><a href="{root}psg/实板规模与验收.html">实板与时基</a>'
    result = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><link rel="stylesheet" href="{root}style.css">
<body><header><nav><a href="{root}course/目录.html">TTL / CPU</a>
<a href="{root}course/逐项评估.html">逐项评估</a><a href="{root}course/计算器.html">ZX 48K</a>
{nav}<a href="{p.name}">Markdown</a></nav></header>
<main><article>{render(src)}</article></main></body></html>"""
    p.with_suffix('.html').write_text(result,encoding='utf8')
