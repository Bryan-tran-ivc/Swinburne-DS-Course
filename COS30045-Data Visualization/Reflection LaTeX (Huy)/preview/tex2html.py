"""Approximate HTML preview of the reflection's main.tex (only the LaTeX this file uses)."""
import re, sys, pathlib

src = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2])
fig = (src.parent / 'figures').resolve().as_uri()
s = src.read_text()
s = re.sub(r'(?<!\\)%.*', '', s)
s = s[s.index(r'\begin{document}') + len(r'\begin{document}'):s.index(r'\end{document}')]

labels, counters = {}, {'sec': 0, 'fig': 0, 'tab': 0}
# number figures/sections in order to resolve \ref
insub = False
for m in re.finditer(r'\\section\{|\\appendix|\\begin\{figure\}|\\begin\{table\}|\\label\{([^}]+)\}|\\begin\{subfigure\}|\\end\{subfigure\}', s):
    t = m.group(0)
    if t == r'\section{': counters['sec'] += 1; cur = str(counters['sec'])
    elif t == r'\appendix': counters['sec'] = 0; counters['app'] = True
    elif 'figure}' in t and 'sub' not in t: counters['fig'] += 1; counters['sub'] = 0; cur = str(counters['fig'])
    elif t == r'\end{subfigure}': insub = False; cur = str(counters['fig'])
    elif 'subfigure' in t: insub = True; counters['sub'] += 1; cur = f"{counters['fig']}{'abcd'[counters['sub']-1]}"
    elif 'table' in t: counters['tab'] += 1; cur = str(counters['tab'])
    else:
        lab = m.group(1)
        if lab.startswith('app:'): cur = 'A'
        labels[lab] = cur

def inline(t):
    t = re.sub(r'\\url\{([^}]+)\}', r'<a href="\1">\1</a>', t)
    t = re.sub(r'Figures~\\ref\{([^}]+)\}([a-z]?)\s+and~\\ref\{([^}]+)\}([a-z]?)',
               lambda m: f"Figures {labels.get(m[1],'?')}{m[2]} and {labels.get(m[3],'?')}{m[4]}", t)
    t = re.sub(r'\\ref\{([^}]+)\}', lambda m: labels.get(m[1], '?'), t)
    for _ in range(3):
        t = re.sub(r'\\emph\{([^{}]*)\}', r'<em>\1</em>', t)
        t = re.sub(r'\\textbf\{([^{}]*)\}', r'<strong>\1</strong>', t)
    t = t.replace('``', '“').replace("''", '”').replace("'", '’').replace('---', '—').replace('--', '–')
    t = t.replace(r'\quad', '&emsp;').replace(r'\%', '%').replace(r'\&', '&amp;').replace('~', '&nbsp;').replace(r'\ ', ' ').replace(r'\\', '<br>')
    t = re.sub(r'\\label\{[^}]+\}', '', t)
    t = re.sub(r'\\(small|normalsize|centering|hfill)\b', '', t)
    return t.replace('{', '').replace('}', '')

def annotated(width, name, body):
    name = name if '.' in name else name + '.png'
    marks = ''.join(f'<span class="mk" style="left:{float(x)*100}%;bottom:{float(y)*100}%">{n}</span>'
                    for x, y, n in re.findall(r'\\mk\{([\d.]+)\}\{([\d.]+)\}\{(\d+)\}', body))
    for x1, y1, x2, y2 in re.findall(r'\\draw\[[^\]]*\]\(([\d.]+),([\d.]+)\)--\(([\d.]+),([\d.]+)\)', body):
        marks += (f'<svg class="arr" viewBox="0 0 100 100" preserveAspectRatio="none"><defs><marker id="h" '
                  f'markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M0,0L6,3L0,6z" fill="#1F3A5F"/>'
                  f'</marker></defs><line x1="{float(x1)*100}" y1="{100-float(y1)*100}" x2="{float(x2)*100}" '
                  f'y2="{100-float(y2)*100}" stroke="#1F3A5F" stroke-width="0.6" vector-effect="non-scaling-stroke" '
                  f'marker-end="url(#h)"/></svg>')
    w = re.match(r'([\d.]*)\\linewidth', width or r'\linewidth'); pct = float(w[1] or 1) * 100
    return f'<div class="ann" style="width:{pct}%"><img src="{fig}/{name}">{marks}</div>'

def figure(body):
    subs = re.findall(r'\\begin\{subfigure\}(?:\[\w\])?\{([\d.]*)\\linewidth\}(.*?)\\end\{subfigure\}', body, re.S)
    html = '<figure>' + ('<div class="row">' if subs else '')
    for i, (w, sb) in enumerate(subs):
        a = re.search(r'\\begin\{annotated\}(?:\[([^\]]*)\])?\{([^}]+)\}(.*?)\\end\{annotated\}', sb, re.S)
        cap = re.search(r'\\caption\{(.*?)\}(?:\\label|\s*$)', sb.strip() + '\n', re.S)
        html += (f'<div class="sub" style="width:{float(w or 1)*100 - (1 if float(w or 1)<1 else 0)}%">'
                 f'{annotated(a[1], a[2], a[3])}<div class="subcap">({"abcd"[i]}) {inline(cap[1]) if cap else ""}</div></div>')
    rest = re.sub(r'\\begin\{subfigure\}.*?\\end\{subfigure\}', '', body, flags=re.S)
    if not subs:
        a = re.search(r'\\begin\{annotated\}(?:\[([^\]]*)\])?\{([^}]+)\}(.*?)\\end\{annotated\}', body, re.S)
        if a: html += annotated(a[1], a[2], a[3]); rest = rest.replace(a[0], '')
    cap = re.search(r'\\caption\{(.*?)\}\s*(?:\\label\{[^}]*\})?\s*$', rest.strip(), re.S)
    counters['f'] = counters.get('f', 0) + 1
    return html + ('</div>' if subs else '') + f'<figcaption><strong>Figure {counters["f"]}.</strong> {inline(cap[1])}</figcaption></figure>'

def table(body):
    cap = re.search(r'\\caption\{([^}]*)\}', body)[1]
    rows = re.search(r'\\midrule(.*?)\\bottomrule', body, re.S)[1].strip().split(r'\\')
    head = re.search(r'\\toprule(.*?)\\\\', body, re.S)[1]
    tr = lambda cells, tag: '<tr>' + ''.join(f'<{tag}>{inline(c.strip())}</{tag}>' for c in cells.split('&')) + '</tr>'
    return (f'<table><caption><strong>Table 1.</strong> {inline(cap)}</caption>{tr(head,"th")}'
            + ''.join(tr(r, 'td') for r in rows if r.strip()) + '</table>')

s = re.sub(r'\\begin\{figure\}\[\w+\](.*?)\\end\{figure\}', lambda m: '\n\n' + figure(m[1]) + '\n\n', s, flags=re.S)
s = re.sub(r'\\begin\{table\}\[H\](.*?)\\end\{table\}', lambda m: '\n\n' + table(m[1]) + '\n\n', s, flags=re.S)

def titlepage(m):
    t = m[1]
    rows = re.findall(r'\\textbf\{([^}]*)\}\s*&\s*(.*?)\\\\', t)
    lines = [re.sub(r'\\\w+(\s|\{)?', '', x).strip() for x in re.findall(r'\{\\(?:large|Large|LARGE)(?:\\bfseries)? ([^}]*)\}', t)]
    tbl = ''.join(f'<tr><th>{inline(a)}</th><td>{inline(b)}</td></tr>' for a, b in rows)
    return (f'<section class="title"><img src="{fig}/swinburne-logo.png" class="logo">'
            f'<p class="t1">{inline(lines[0])}</p><p class="t1">{inline(lines[1])}</p>'
            f'<h1>{inline(lines[2])}</h1><p class="t2">{inline(lines[3])}</p><p class="t1">{inline(lines[4])}</p>'
            f'<p class="sd">{inline(lines[5])}</p><table class="details">{tbl}</table>'
            '<p class="foot">Swinburne University of Technology<br>Ho Chi Minh City campus</p></section>')
s = re.sub(r'\\begin\{titlepage\}(.*?)\\end\{titlepage\}', lambda m: '\n\n' + titlepage(m) + '\n\n', s, flags=re.S)
s = s.replace(r'\setcounter{page}{1}', '').replace(r'\textbar{}', '|')
s = s.replace(r'{\small\setlength{\parskip}{3pt}\raggedright', '').replace(r'Waltham, MA.\par}', 'Waltham, MA.').replace(r'1168162}.\par}', '1168162}.')
s = s.replace(r'\hangindent=1.5em ', 'REFPARA ')
sec = {'n': 0, 'app': False}
def heading(kind, star, title):
    if kind == 'subsection': return f'\n\n<h3>{inline(title)}</h3>\n\n'
    if star: return f'\n\n<h2>{inline(title)}</h2>\n\n'
    sec['n'] += 1
    return f'\n\n<h2>{"A" if sec["app"] else sec["n"]}&emsp;{inline(title)}</h2>\n\n'
parts = re.split(r'(\\(section|subsection)(\*?)\{([^}]*)\})', s.replace('\\appendix', 'APPENDIXMARK'))
html, i = '', 0
while i < len(parts):
    p = parts[i]
    if p.startswith('\\section') or p.startswith('\\subsection'):
        html += heading(parts[i+1], parts[i+2], parts[i+3]); i += 4; continue
    if 'APPENDIXMARK' in p: sec['app'] = True; p = p.replace('APPENDIXMARK', '')
    for para in re.split(r'\n\s*\n', p):
        para = para.strip()
        if not para: continue
        html += para if para.startswith('<') else f'<p>{inline(para)}</p>'
    i += 1
html = html.replace('<p>REFPARA ', '<p class="ref">').replace('<strong>Figure ', '<strong class="lab">Figure ')
html = re.sub(r'<strong>Table 1\.</strong>', '<strong class="lab">Table 1:</strong>', html)
html = re.sub(r'(<strong class="lab">Figure \d+)\.', r'\1:', html)

css = """
@font-face { font-family: CM; src: url('file:///opt/anaconda3/pkgs/matplotlib-base-3.11.0-py314haeb1505_0/lib/python3.14/site-packages/matplotlib/mpl-data/fonts/ttf/cmr10.ttf'); unicode-range: U+0000-0021, U+0023-003B, U+003D, U+003F-005B, U+005D-005E, U+0060-007A, U+007E-FFFF; }
@font-face { font-family: CM; src: url('file:///opt/anaconda3/pkgs/matplotlib-base-3.11.0-py314haeb1505_0/lib/python3.14/site-packages/matplotlib/mpl-data/fonts/ttf/cmb10.ttf'); font-weight: bold; unicode-range: U+0000-0021, U+0023-003B, U+003D, U+003F-005B, U+005D-005E, U+0060-007A, U+007E-FFFF; }
@font-face { font-family: CM; src: url('file:///opt/anaconda3/pkgs/matplotlib-base-3.11.0-py314haeb1505_0/lib/python3.14/site-packages/matplotlib/mpl-data/fonts/ttf/cmti10.ttf'); font-style: italic; unicode-range: U+0000-0021, U+0023-003B, U+003D, U+003F-005B, U+005D-005E, U+0060-007A, U+007E-FFFF; }
@page { size: A4; margin: 22mm 20mm;
  @top-left { content: "COS30045 | Project Reflection"; font: 10pt CM; border-bottom: 0.4pt solid #000; vertical-align: bottom; padding-bottom: 3pt; }
  @top-right { content: "Tran Quang Huy | 106212636"; font: 10pt CM; border-bottom: 0.4pt solid #000; vertical-align: bottom; padding-bottom: 3pt; }
  @bottom-center { content: counter(page); font: 10pt CM; } }
@page :first { @top-left { content: none; border: 0; } @top-right { content: none; border: 0; } @bottom-center { content: none; } }
body { font-family: CM, serif; font-size: 11pt; line-height: 1.3; color: #000; }
.title { text-align: center; break-after: page; padding-top: 8mm; } .logo { width: 42mm; margin-bottom: 14mm; }
.title .t1 { text-align: center; font-size: 12.5pt; margin: 0 0 8pt; } .title h1 { font-size: 21pt; margin: 18mm 0 10pt; }
.title .t2 { text-align: center; font-size: 15pt; margin: 0 0 8pt; } .title .sd { text-align: center; font-weight: bold; font-size: 12.5pt; margin: 18mm 0 8pt; }
.details { width: 125mm; margin: 0 auto; font-size: 11pt; } .details th { width: 37mm; border: 0; padding: 3pt 0; } .details td { padding: 3pt 0; text-align: left; white-space: normal !important; }
.title .foot { text-align: center; margin-top: 30mm; line-height: 2; }
h2 { font-size: 15pt; margin: 18pt 0 6pt; break-after: avoid; } h3 { font-size: 12pt; margin: 12pt 0 4pt; break-after: avoid; }
p { margin: 0 0 6pt; text-align: justify; hyphens: auto; } a { color: #2A7A9B; text-decoration: none; }
p.ref { text-align: left; font-size: 9.5pt; padding-left: 1.5em; text-indent: -1.5em; margin-bottom: 3pt; }
.lab { color: #1F3A5F; }
figure { margin: 8pt 0 12pt; break-inside: avoid; } .row { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 6pt 0; }
.sub { text-align: center; } .ann { position: relative; margin: 0 auto; } .ann img { width: 100%; display: block; }
.mk { position: absolute; transform: translate(-50%, 50%); width: 3.6mm; height: 3.6mm; border-radius: 50%; background: rgba(255,255,255,0.92);
  color: #1F3A5F; font: 6.5pt/3.6mm Helvetica, sans-serif; text-align: center; border: 0.45pt solid #1F3A5F; box-sizing: border-box; }
.arr { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.subcap { font-size: 9.5pt; margin-top: 3pt; } figcaption { font-size: 9.5pt; margin-top: 5pt; text-align: justify; }
table { width: 100%; border-collapse: collapse; font-size: 9.5pt; border-top: 1pt solid #000; border-bottom: 1pt solid #000; }
td:first-child { white-space: nowrap; }
caption { text-align: left; margin-bottom: 4pt; } th { text-align: left; border-bottom: 0.5pt solid #000; } th, td { padding: 2pt 8pt 2pt 0; vertical-align: top; }
"""

out.write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Reflection preview</title><style>{css}</style><body>{html}</body></html>')
print('ok', len(html))
