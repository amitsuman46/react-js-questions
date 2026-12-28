"""Rebuild the question data from the two NamasteDev PDFs.

usage: python tools/extract.py js.pdf react.pdf data/questions.js   (needs pymupdf)

Code backgrounds, bullets and table rules are vector shapes in the PDFs, so
structure is recovered from geometry and fonts rather than guessed from text.
"""
import fitz, html, json, re, sys

TOK = {0x708090: 'c', 0x999999: 'p', 0x669900: 's', 0xdd4a68: 'f',
       0x0077aa: 'k', 0xa67f59: 'o', 0x990055: 'n'}
LINK = 0x0c93e4
esc = lambda s: html.escape(s, quote=False)


def page_lines(page):
    """Visual lines: spans sharing a baseline, minus the footer."""
    raw = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            spans = [s for s in l['spans'] if s['size'] > 9]
            if spans and l['bbox'][1] < 815:
                raw.append((list(l['bbox']), spans))
    return raw


def merge_row(lines):
    """Join fragments that sit on the same visual line."""
    out = []
    for bb, sp in sorted(lines, key=lambda l: (round((l[0][1] + l[0][3]) / 2 / 3), l[0][0])):
        mid = (bb[1] + bb[3]) / 2
        if out and abs((out[-1][0][1] + out[-1][0][3]) / 2 - mid) < 4 and bb[0] >= out[-1][0][2] - 3:
            o = out[-1][0]
            out[-1] = ([o[0], min(o[1], bb[1]), bb[2], max(o[3], bb[3])], out[-1][1] + sp)
        else:
            out.append((bb, sp))
    return out


def runs(spans, links=()):
    """[(kind, text)] with kind: '', 'b', 'code', ('a', url)."""
    out, after_code = [], False
    for s in spans:
        t = s['text'].replace('\u00a0', ' ')
        code = 'Mono' in s['font']
        if code:
            k, t = 'code', t.strip()
            if not t:
                continue
        else:
            if after_code and t.startswith(' '):
                t = t[1:]                       # padding of the inline-code pill
            k = 'b' if 'Black' in s['font'] else ''
            if s['color'] == LINK:
                c = fitz.Point((s['bbox'][0] + s['bbox'][2]) / 2, (s['bbox'][1] + s['bbox'][3]) / 2)
                uri = next((l['uri'] for l in links if l.get('uri') and c in l['from']), None)
                if uri:
                    k = ('a', uri)
        after_code = code
        if out and out[-1][0] == k and not code:
            out[-1] = (k, out[-1][1] + t)
        elif t:
            out.append((k, t))
    return out


def join(a, b):
    """Append the runs of a wrapped line."""
    if not a or not b:
        return a + b
    (k, t), (k2, t2) = a[-1], b[0]
    if k == k2 == 'code':
        return a[:-1] + [('code', t + ' ' + t2)] + b[1:]
    if k != 'code' and re.search(r'\w-$', t):
        return a + b
    if t.endswith(' ') and k != 'code' or t2.startswith(' '):
        return a + b
    return a + [('', ' ')] + b


def inline(rs, plain=False):
    if plain:
        return re.sub(r'\s+', ' ', ''.join(t for _, t in rs)).strip()
    m = []
    for k, t in rs:
        if m and m[-1][0] == k and k != 'code':
            m[-1][1] += t
        else:
            m.append([k, t])
    o = ''
    for k, t in m:
        t = esc(re.sub(r'\s+', ' ', t))
        if not t.strip():
            o += t
        elif k == 'code':
            o += f'<code>{t}</code>'
        elif k == 'b':
            o += f'<strong>{t}</strong>'
        elif k:
            o += f'<a href="{html.escape(k[1])}" rel="noopener" target="_blank">{t}</a>'
        else:
            o += t
    return o.strip()


def parse(path):
    blocks = []
    for pno, page in enumerate(fitz.open(path)):
        links = page.get_links()
        lines = page_lines(page)
        code, marks, vs, hs = [], [], [], []
        for d in page.get_drawings():
            r, f = d['rect'], d.get('fill')
            if f and abs(f[0] - .8627) < .01:
                (vs if r.height > r.width else hs).append(r)
            elif r.x1 > 527 and r.height >= 20 and r.x0 < 130 and f == (0, 0, 0):
                code.append(r)
            elif 3 < r.width < 6 and 3 < r.height < 6:
                marks.append(r)
        # --- tables: vertical rules chained by y
        tabs = []
        for v in sorted(vs, key=lambda r: r.y0):
            if tabs and v.y0 < tabs[-1][1] + 6:
                tabs[-1][1] = max(tabs[-1][1], v.y1)
                tabs[-1][2].add(round(v.x0))
            else:
                tabs.append([v.y0, v.y1, {round(v.x0)}])
        items = []
        used = set()
        for y0, y1, xs in tabs:
            cols = []
            for x in sorted(xs):
                if not cols or x - cols[-1] > 4:
                    cols.append(x)
            ys = []
            for y in sorted(h.y0 for h in hs if y0 < h.y0 < y1 - 6):
                if not ys or y - ys[-1] > 6:
                    ys.append(y)
            grid = [[[] for _ in range(len(cols) + 1)] for _ in range(len(ys) + 1)]
            for i, (bb, sp) in enumerate(lines):
                m = (bb[1] + bb[3]) / 2
                if y0 - 2 < m < y1 + 2 and not any(r.y0 < m < r.y1 for r in code):
                    used.add(i)
                    for s in sp:                    # a line may span several cells
                        c = sum(s['bbox'][0] + 2 > x for x in cols)
                        cell = grid[sum(m > y for y in ys)][c]
                        if cell and abs((cell[-1][0][1] + cell[-1][0][3]) / 2 - (s['bbox'][1] + s['bbox'][3]) / 2) < 5:
                            cell[-1][1].append(s)
                        else:
                            cell.append((list(s['bbox']), [s]))
            rows = []
            for row in grid:
                r = []
                for cell in row:
                    acc = []
                    for bb, sp in sorted(cell, key=lambda l: l[0][1]):
                        acc = join(acc, runs(sp, links))
                    r.append(acc)
                rows.append(r)
            items.append((y0, 'table', rows))
        # --- code
        for r in code:
            ls = []
            for i, (bb, sp) in enumerate(lines):
                if i not in used and r.y0 - 1 < (bb[1] + bb[3]) / 2 < r.y1 + 1:
                    used.add(i)
                    ls.append((bb, sp))
            ls = merge_row(ls)
            cl, prev = [], None
            for bb, sp in ls:
                m = (bb[1] + bb[3]) / 2
                if prev is not None:
                    cl += [[]] * max(0, round((m - prev) / 17.15) - 1)
                elif r.y0 < 30:
                    cl += [[]] * max(0, round((m - r.y0 - 8) / 17.15))
                cl.append([(TOK.get(s['color'], ''), s['text'].replace('\u00a0', ' ')) for s in sp])
                prev = m
            open_end = r.y1 > 811
            if open_end and prev:
                cl += [[]] * max(0, round((r.y1 - prev - 8) / 17.15))
            items.append((r.y0, 'code', cl, r.y0 < 30, open_end))
        # --- prose
        rest = merge_row([l for i, l in enumerate(lines) if i not in used])
        for bb, sp in rest:
            m = (bb[1] + bb[3]) / 2
            if any(s['size'] > 20 for s in sp):
                continue
            big = any(11.5 < s['size'] < 11.95 and 'Mono' in s['font'] or 13 < s['size'] < 15 for s in sp)
            if big:
                sp = [s for s in sp if not ('Regular' in s['font'] and re.fullmatch(r'\s*\d+\.\s*', s['text']))]
                items.append((bb[1], 'head', runs(sp)))
                continue
            mk = next((d for d in marks if abs((d.y0 + d.y1) / 2 - m) < 5 and d.x1 < bb[0] + 2), None)
            n = re.match(r'\s*(\d+)\.\s+(.*)', sp[0]['text']) if 'Regular' in sp[0]['font'] and bb[0] > 70 else None
            if n and not mk:
                first = dict(sp[0], text=n[2])
                rs = runs(([first] if n[2] else []) + sp[1:], links)
                tx = sp[1]['bbox'][0] if len(sp) > 1 and not n[2] else bb[0] + 13
                items.append((bb[1], 'li', max(1, round((tx - 65) / 30)), int(n[1]), rs, bb))
            elif mk:
                items.append((bb[1], 'li', round((mk.x0 - 52) / 30), 0, runs(sp, links), bb))
            else:
                items.append((bb[1], 'text', runs(sp, links), bb))
        items.sort(key=lambda t: t[0])
        # --- stitch lines (and page breaks) into blocks
        first = True
        for it in items:
            kind, prev = it[1], blocks[-1] if blocks else None
            brk, first = first and pno > 0, False
            if kind == 'head':
                if prev and prev['t'] == 'head' and not brk and it[0] - prev['y'] < 24:
                    prev['r'] = join(prev['r'], it[2]); prev['y'] = it[0]
                else:
                    blocks.append({'t': 'head', 'r': it[2], 'y': it[0]})
            elif kind == 'table':
                rows = it[2]
                if brk and prev and prev['t'] == 'table' and \
                        [inline(c, 1) for c in rows[0]] == [inline(c, 1) for c in prev['rows'][0]]:
                    rows = rows[1:]
                    if rows and not rows[0][0]:         # row split by the page break
                        prev['rows'][-1] = [join(a, b) for a, b in zip(prev['rows'][-1], rows[0])]
                        rows = rows[1:]
                    prev['rows'] += rows
                else:
                    blocks.append({'t': 'table', 'rows': rows})
            elif kind == 'code':
                if brk and it[3] and prev and prev['t'] == 'code' and prev['open']:
                    prev['l'] += it[2]; prev['open'] = it[4]
                else:
                    blocks.append({'t': 'code', 'l': it[2], 'open': it[4]})
            elif kind == 'li':
                blocks.append({'t': 'li', 'lv': it[2], 'n': it[3], 'r': it[4], 'bb': it[5]})
            else:
                rs, bb = it[2], it[3]
                cont = False
                if prev and prev['t'] in ('p', 'li'):
                    pb = prev['bb']
                    if prev['t'] == 'li':
                        cont = bb[0] > 80 and (brk or bb[1] - pb[1] < 25)
                    elif brk:
                        word = len(inline(rs, 1).split(' ')[0]) * 6
                        end = inline(prev['r'], 1)
                        cont = not re.search(r'[.:?!)]$', end) or pb[2] + word > 527
                    else:
                        cont = bb[1] - pb[1] < 25
                if cont:
                    prev['r'] = join(prev['r'], rs); prev['bb'] = bb
                else:
                    blocks.append({'t': 'p', 'r': rs, 'bb': bb})
    return blocks


def code_html(ls):
    while ls and not ''.join(t for _, t in ls[-1]).strip(): ls = ls[:-1]
    while ls and not ''.join(t for _, t in ls[0]).strip(): ls = ls[1:]
    out = []
    for l in ls:
        if not l and out and not out[-1]: continue      # page breaks can double a blank line
        m = []
        for c, t in l:
            if not t.strip(): c = m[-1][0] if m else ''
            if m and m[-1][0] == c: m[-1][1] += t
            else: m.append([c, t])
        out.append(''.join(f'<i class="{c}">{esc(t)}</i>' if c else esc(t) for c, t in m).rstrip())
    return '<pre><code>' + '\n'.join(out) + '</code></pre>'


def render(blocks):
    o, stack = '', []                       # stack of open list tags

    def close(n):
        nonlocal o
        while len(stack) > n:
            o += f'</li></{stack.pop()}>'
    for b in blocks:
        if b['t'] == 'li':
            tag = 'ol' if b['n'] else 'ul'
            lv = min(b['lv'], len(stack) + 1)
            close(lv)
            if len(stack) == lv and stack[-1] != tag: close(lv - 1)
            if len(stack) == lv: o += '</li><li>'
            else:
                stack.append(tag)
                o += f'<ol start="{b["n"]}"><li>' if b['n'] > 1 else f'<{tag}><li>'
            o += inline(b['r'])
            continue
        close(0)
        if b['t'] == 'p':
            real = [(k, t) for k, t in b['r'] if t.strip()]
            bold = any(k == 'b' for k, _ in real) and all(k in ('b', 'code') for k, _ in real)
            o += f'<h3>{inline([("" if k == "b" else k, t) for k, t in b["r"]])}</h3>' if bold else f'<p>{inline(b["r"])}</p>'
        elif b['t'] == 'code':
            o += code_html(b['l'])
        elif b['t'] == 'table':
            h, *rows = b['rows']
            cell = lambda c: inline([('' if k == 'b' else k, t) for k, t in c])
            o += '<div class="tbl"><table><thead><tr>' + ''.join(f'<th>{cell(c)}</th>' for c in h) + '</tr></thead><tbody>' + \
                 ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in rows) + '</tbody></table></div>'
    close(0)
    return o


def questions(path, topics):
    bl = parse(path)
    ti = next(i for i, b in enumerate(bl) if b['t'] == 'table')
    toc = bl[ti]['rows'][1:]
    heads = [i for i, b in enumerate(bl) if b['t'] == 'head' and i > ti]
    key = lambda s: re.sub(r'\W+', '', s).lower()
    qs = []
    assert len(heads) == len(toc), (len(heads), len(toc))
    for n, (row, i, j) in enumerate(zip(toc, heads, heads[1:] + [len(bl)]), 1):
        t = [inline(c, 1) for c in row]
        assert t[0] == str(n), (n, t)
        if key(t[1]) != key(inline(bl[i]['r'], 1)):
            print('title differs', n, '|', t[1], '|', inline(bl[i]['r'], 1))
        lvl = {'Easy': 'Basic', 'Beginner': 'Basic'}.get(t[-1], t[-1])
        assert lvl in ('Basic', 'Intermediate', 'Advanced'), t
        # TOC column widths wrap less than headings; use its text for the title
        title = inline([('' if not isinstance(k, str) or k == 'b' else k, x) for k, x in row[1]])
        qs.append({'n': n, 'q': title, 'l': lvl[0], 'g': topics(n, t), 'a': render(bl[i + 1:j])})
    return qs


JS_TOPICS = [(11, 'Fundamentals'), (16, 'Hoisting'), (26, 'Operators & iteration'), (38, 'Functions'),
             (54, 'Objects & arrays'), (66, 'Async'), (75, 'Prototypes & classes'), (81, 'Closures & scope'),
             (86, 'this'), (102, 'DOM & events'), (123, 'Browser & network'), (130, 'Modules'), (135, 'Errors'),
             (140, 'Currying'), (145, 'Map & Set'), (154, 'Performance'), (164, 'Testing'),
             (174, 'Design patterns'), (185, 'Security'), (193, 'Engineering')]
RE_TOPICS = {}
for name, ns in {
    'Core concepts': [1, 2, 3, 4, 5, 6, 19, 20, 22, 23, 35, 41, 42, 52, 68],
    'Hooks': [9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 45, 50, 55, 62, 63, 69],
    'Forms & refs': [7, 21, 43],
    'State & context': [8, 32, 34, 44],
    'Patterns': [24, 27, 33, 39, 61, 73],
    'Data fetching': [36, 40, 49, 57, 71],
    'Performance': [31, 51, 56, 65, 66, 67],
    'Internals': [46, 47, 48, 53, 54, 70],
    'Server rendering': [26, 37, 38, 58, 60, 64, 75],
    'Testing & tooling': [25, 28, 29, 30, 59, 72, 74]}.items():
    for n in ns: RE_TOPICS[n] = name
assert sorted(RE_TOPICS) == list(range(1, 76))

if __name__ == '__main__':
    js, react, out = sys.argv[1:]
    data = {'js': questions(js, lambda n, t: next(g for m, g in JS_TOPICS if n <= m)),
            'react': questions(react, lambda n, t: RE_TOPICS[n])}
    fix = [('due to po</i>', 'due to pooling</i>'), ('f(a)(b) (c)', 'f(a)(b)(c)'), ('`outerFunction`.```', '`outerFunction`.'),
           # polyfill.io was taken over and served malware in 2024, so never link to it
           ('<a href="http://polyfill.io/" rel="noopener" target="_blank">Polyfill.io</a>', 'Polyfill.io')]
    for a, b in fix:
        assert any(a in q['a'] for s in data.values() for q in s), a
        for s in data.values():
            for q in s: q['a'] = q['a'].replace(a, b)
    with open(out, 'w') as f:
        f.write('window.QUESTIONS=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</script', '<\\/script') + ';\n')
    print({k: len(v) for k, v in data.items()})
