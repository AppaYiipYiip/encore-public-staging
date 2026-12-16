"""Inline-SVG helpers for the diagrams (shared by architecture.py and area_ins.py): boxes, lines, a sequence diagram, a figure with a plain-words version."""
import html as _html


def esc(t):
    return _html.escape(t, quote=False)


# ---------------------------------------------------------------- SVG helpers
def svg_open(w, h, title, ident):
    return (f'<svg class="dg" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{ident}-t" xmlns="http://www.w3.org/2000/svg">'
            f'<title id="{ident}-t">{esc(title)}</title>'
            f'<defs><marker id="{ident}-a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs>')


def text(x, y, t, cls="", anchor="middle"):
    lines = t.split("|")
    out = []
    for i, l in enumerate(lines):
        out.append(f'<text x="{x}" y="{y + i * 14}" text-anchor="{anchor}" class="{cls}">{esc(l)}</text>')
    return "".join(out)


def box(x, y, w, h, label, sub="", cls="b"):
    lines = label.split("|")
    sl = sub.split("|") if sub else []
    total = len(lines) * 14 + len(sl) * 13
    y0 = y + (h - total) / 2 + 11
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="{cls}"/>']
    for i, l in enumerate(lines):
        out.append(f'<text x="{x + w / 2}" y="{y0 + i * 14}" text-anchor="middle" class="bt">{esc(l)}</text>')
    for i, l in enumerate(sl):
        out.append(f'<text x="{x + w / 2}" y="{y0 + len(lines) * 14 + i * 13}" text-anchor="middle" class="st">{esc(l)}</text>')
    return "".join(out)


def line(x1, y1, x2, y2, ident, dashed=False, arrow=True, both=False):
    c = "ln dash" if dashed else "ln"
    m = f' marker-end="url(#{ident}-a)"' if arrow else ""
    if both:
        m += f' marker-start="url(#{ident}-a)"'
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="{c}"{m}/>'


def seq(ident, title, parts, msgs, width=900):
    """A sequence diagram. parts = names; msgs = (from, to, text, dashed) or ("note", index, text)."""
    n = len(parts)
    margin = 90
    xs = [margin + i * (width - 2 * margin) / (n - 1) for i in range(n)]
    y = 58
    body = []
    rows = []
    for m in msgs:
        t = m[2].split("|")
        h = 14 * len(t) + 14
        rows.append((m, y, h))
        y += h + 4
    height = y + 16
    out = [svg_open(width, height, title, ident)]
    for i, name in enumerate(parts):
        out.append(f'<line x1="{xs[i]}" y1="44" x2="{xs[i]}" y2="{height - 8}" class="ll"/>')
        out.append(box(xs[i] - 70, 8, 140, 34, name, cls="b b-info"))
    for m, y0, h in rows:
        if m[0] == "note":
            wd = max(len(l) for l in m[2].split("|")) * 6.1 + 22
            x = min(max(xs[m[1]], wd / 2 + 6), width - wd / 2 - 6)
            out.append(f'<rect x="{x - wd / 2}" y="{y0}" width="{wd}" height="{h}" rx="4" class="note"/>')
            out.append(text(x, y0 + 14, m[2], "nt"))
        else:
            a, b = xs[m[0]], xs[m[1]]
            ty = y0 + 11
            out.append(text((a + b) / 2, ty, m[2], "mt"))
            ly = y0 + h - 4
            out.append(line(a, ly, b + (-6 if b > a else 6), ly, ident, dashed=m[3] if len(m) > 3 else False))
    out.append("</svg>")
    return "".join(out)


def fig(ident, caption, svg, plain):
    return (f'<figure class="dgfig" id="{ident}">{svg}<figcaption><b>{caption}</b></figcaption></figure>\n'
            f'<p class="small"><b>In words:</b> {plain}</p>\n')
