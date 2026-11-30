"""エラータ：メイン画面を「白い書庫×薄紫」配色に寄せる上書きCSSを作り、index.html に差し込む。
使い方:  python3 tools/theme/make_theme.py index.html
- 本体CSSの色（紺→紫、焦げ茶の文字→紫のインク、生成り→白寄り）を自動で変換した上書きと、
  manual.css（ホームのボタン・ストーリーの文字枠など手で決めた部分）をまとめて入れる。
- カードゲーム（図書館探索）の画面では html に .lx-on が付き、上書きは効かない（従来の配色のまま）。
- 何度実行しても、前回差し込んだ分を消してから入れ直す。本体CSSを直したら再実行する。"""
import re, colorsys, sys

SRC = sys.argv[1]
BEGIN = '/* ===== THEME-SKY BEGIN（tools/theme/make_theme.py が自動生成。直接編集しない） ===== */'
END = '/* ===== THEME-SKY END ===== */'
s = open(SRC, encoding='utf-8').read()
if BEGIN in s:
    a = s.index(BEGIN); b = s.index(END) + len(END)
    s = s[:a].rstrip('\n') + '\n' + s[b:].lstrip('\n')
m = re.search(r'<style[^>]*>(.*?)</style>', s, re.S)
css = m.group(1)

# ---- 簡易CSSパーサ（@media の入れ子を保持） ----
def parse(text):
    out = []  # (media or None, selector, body)
    i, n = 0, len(text)
    def skip_comment(i):
        j = text.find('*/', i + 2)
        return n if j < 0 else j + 2
    def block(i, media):
        buf = ''
        while i < n:
            if text.startswith('/*', i):
                i = skip_comment(i); continue
            c = text[i]
            if c == '}':
                return i + 1
            if c == '{':
                head = buf.strip(); buf = ''
                if head.startswith('@media') or head.startswith('@supports'):
                    i = block(i + 1, head if media is None else media + ' and ' + head[6:])
                    continue
                # 中身（入れ子なし前提）
                depth, j = 1, i + 1
                while j < n and depth:
                    if text[j] == '{': depth += 1
                    elif text[j] == '}': depth -= 1
                    j += 1
                if not head.startswith('@'):
                    out.append((media, head, text[i + 1:j - 1]))
                i = j; continue
            buf += c; i += 1
        return i
    block(0, None)
    return out

rules = parse(css)

# ---- 色の変換 ----
PURPLE_H = 258 / 360
def tf(r, g, b):
    h, l, s_ = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    hd = h * 360
    if s_ < 0.06:
        return None
    # 紺・青（暗い） → 紫
    if 195 <= hd <= 245 and (l < 0.5 or s_ < 0.32):
        s2 = min(s_, 0.5) * 0.8
        return colorsys.hls_to_rgb(PURPLE_H, l, s2)
    # 焦げ茶の文字・暗い茶 → 紫がかったインク
    if (hd <= 50 or hd >= 345) and s_ < 0.5 and l < 0.42 and not (hd < 12 and s_ > 0.35):
        return colorsys.hls_to_rgb(256 / 360, l, min(0.3, s_ + 0.05))
    # 生成り（黄色っぽいクリーム） → 少し白に寄せる
    if 28 <= hd <= 55 and l > 0.8:
        return colorsys.hls_to_rgb(38 / 360, min(0.97, l + 0.01), s_ * 0.55)
    return None

def hexc(rgb):
    return '#%02x%02x%02x' % tuple(round(x * 255) for x in rgb)

def conv(token):
    t = token.lower()
    if t.startswith('#'):
        hx = t[1:]
        if len(hx) in (3, 4): hx = ''.join(c * 2 for c in hx)
        r, g, b = (int(hx[k:k + 2], 16) for k in (0, 2, 4))
        a = hx[6:8] if len(hx) == 8 else ''
        o = tf(r, g, b)
        return None if o is None else hexc(o) + a
    mm = re.match(r'rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+))?\s*\)', t)
    if not mm: return None
    r, g, b = int(mm[1]), int(mm[2]), int(mm[3]); a = mm[4]
    if (r, g, b) == (0, 0, 0) and a is not None:
        return f'rgba(24,18,40,{a})'  # 影：真っ黒→紫がかった影
    o = tf(r, g, b)
    if o is None: return None
    R, G, B = (round(x * 255) for x in o)
    return f'rgba({R},{G},{B},{a})' if a is not None else f'rgb({R},{G},{B})'

COLOR_RE = re.compile(r'#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)')
COLOR_PROPS = re.compile(r'^(--[\w-]+|color|background(-color|-image)?|border(-\w+)*|box-shadow|text-shadow|outline(-color)?|fill|stroke|caret-color|filter|text-decoration(-color)?|-webkit-text-stroke)$')

def split_decls(body):
    out, buf, depth = [], '', 0
    for c in body:
        if c == '(': depth += 1
        elif c == ')': depth -= 1
        if c == ';' and depth == 0:
            out.append(buf); buf = ''
        else:
            buf += c
    if buf.strip(): out.append(buf)
    return out

def is_lx_only(sel):
    parts = [p.strip() for p in sel.split(',')]
    return all(re.search(r'\.(lx|lxs|lxc|lxm|shp|rwd|cs)([-\s.:\[>]|$)', p) for p in parts)

def scope(sel):
    res = []
    for p in sel.split(','):
        p = p.strip()
        if not p: continue
        if p.startswith(':root'):
            res.append('html:not(.lx-on)' + p[5:])
        elif p.startswith('html'):
            mm = re.match(r'html((?:[.#:\[][^\s>+~]*)*)(.*)', p)
            res.append('html' + mm[1] + ':not(.lx-on)' + mm[2])
        elif p.startswith('body'):
            res.append('html:not(.lx-on) ' + p)
        else:
            res.append('html:not(.lx-on) ' + p)
    return ','.join(res)

out = []
for media, sel, body in rules:
    if sel.startswith('@') or is_lx_only(sel):
        continue
    new = []
    for d in split_decls(body):
        if ':' not in d: continue
        prop, val = d.split(':', 1)
        prop = prop.strip()
        if not COLOR_PROPS.match(prop): continue
        changed = [False]
        def rep(mo):
            c = conv(mo.group())
            if c is None: return mo.group()
            changed[0] = True; return c
        v2 = COLOR_RE.sub(rep, val)
        if changed[0]:
            new.append(f'{prop}:{v2.strip()}')
    if new:
        r = scope(sel) + '{' + ';'.join(new) + '}'
        out.append(f'{media}{{{r}}}' if media else r)

auto = '\n'.join(out)
import os
manual = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'manual.css'), encoding='utf-8').read()
theme = BEGIN + '\n' + auto + '\n' + manual + '\n' + END
i = s.find('</style>')
s = s[:i].rstrip('\n') + '\n' + theme + '\n' + s[i:]
OLD = 'function show(html){app.innerHTML=html;'
NEW = 'function show(html){document.documentElement.classList.toggle(\'lx-on\',/^\\s*<div class="(lx|lxs|lxm|shp|rwd|cs)[\\s"]/.test(html)||/class="[^"]*\\blx[a-z]*-/.test(html.slice(0,4000)));app.innerHTML=html;'
if OLD in s:
    s = s.replace(OLD, NEW)
assert NEW in s, 'show() が見つからない'
open(SRC, 'w', encoding='utf-8').write(s)
print('rules', len(rules), 'override', len(out), 'bytes', len(theme))
