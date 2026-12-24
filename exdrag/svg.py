"""Plain SVG charts for the reports and the documentation figures.

No plotting library: every coordinate is written at fixed precision and every list is drawn in the
order given, so a chart is byte-reproducible. Text is escaped. A chart embedded in a page passes its
own `ids` so that several charts on one page keep unique element ids.
"""
from html import escape
from math import ceil, floor, log10

# Reference palette, light surface. In this order the six slots pass the colour-vision checks for
# neighbouring series, and the first three pass for every pair. Slots 2-5 are below 3:1
# contrast on white, so their marks are labelled directly or sit beside a table.
SURFACE, INK, MUTED, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17")
FONT = 'font-family="system-ui,-apple-system,Segoe UI,sans-serif"'


def num(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


class Panel:
    """One plot area with linear or log10 axes, hairline grid and selective labels."""

    def __init__(self, left, top, width, height, x, y, *, xlog=False):
        self.box = left, top, width, height
        self.x, self.y, self.xlog = x, y, xlog
        self.items = []

    def sx(self, value):
        left, _, width, _ = self.box
        lo, hi = self.x
        if self.xlog:
            value, lo, hi = log10(value), log10(lo), log10(hi)
        return left + width*(value - lo)/(hi - lo)

    def sy(self, value):
        _, top, _, height = self.box
        lo, hi = self.y
        return top + height*(1 - (value - lo)/(hi - lo))

    def text(self, x, y, label, *, anchor="start", color=INK, size=13, weight=400, halo=False):
        """A label; with halo, a white outline keeps it readable over marks."""
        ring = ' stroke="#ffffff" stroke-width="3" paint-order="stroke"' if halo else ""
        self.items.append(f'<text x="{num(x)}" y="{num(y)}" text-anchor="{anchor}" fill="{color}" '
                          f'font-size="{size}" font-weight="{weight}"{ring}>{escape(label)}</text>')

    def axes(self, xticks, yticks, xlabel, ylabel, *, xfmt=str, yfmt=str):
        left, top, width, height = self.box
        for t in yticks:
            y = self.sy(t)
            self.items.append(f'<line x1="{num(left)}" x2="{num(left+width)}" y1="{num(y)}" y2="{num(y)}" '
                              f'stroke="{GRID}" stroke-width="1"/>')
            self.text(left - 8, y + 4, yfmt(t), anchor="end", color=MUTED, size=12)
        for t in xticks:
            x = self.sx(t)
            self.items.append(f'<line x1="{num(x)}" x2="{num(x)}" y1="{num(top+height)}" y2="{num(top+height+4)}" '
                              f'stroke="{AXIS}" stroke-width="1"/>')
            self.text(x, top + height + 19, xfmt(t), anchor="middle", color=MUTED, size=12)
        self.items.append(f'<line x1="{num(left)}" x2="{num(left+width)}" y1="{num(top+height)}" '
                          f'y2="{num(top+height)}" stroke="{AXIS}" stroke-width="1"/>')
        self.text(left + width/2, top + height + 40, xlabel, anchor="middle", color=MUTED)
        self.text(left, top - 12, ylabel, color=MUTED)

    def line(self, points, color, *, label=None, dx=6, dy=4, dash=None):
        path = " ".join(f"{'M' if i == 0 else 'L'}{num(self.sx(x))},{num(self.sy(y))}"
                        for i, (x, y) in enumerate(points))
        style = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2"{style} '
                          'stroke-linejoin="round" stroke-linecap="round"/>')
        if label:
            x, y = points[-1]
            self.text(self.sx(x) + dx, self.sy(y) + dy, label)

    def dot(self, x, y, color, *, label=None, anchor="start", dx=9, dy=4):
        self.items.append(f'<circle cx="{num(self.sx(x))}" cy="{num(self.sy(y))}" r="4.5" fill="{color}" '
                          f'stroke="{SURFACE}" stroke-width="2"/>')
        if label:
            self.text(self.sx(x) + (dx if anchor == "start" else -dx), self.sy(y) + dy, label,
                      anchor=anchor, size=12)


def svg(width, height, title, description, panels, extra=(), *, ids=("t", "d")):
    body = "".join(item for p in panels for item in p.items) + "".join(extra)
    t, d = ids
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="{t} {d}" {FONT}>'
            f'<title id="{t}">{escape(title)}</title><desc id="{d}">{escape(description)}</desc>'
            f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>{body}</svg>\n')


def heading(text, x=24, y=30):
    return f'<text x="{x}" y="{y}" fill="{INK}" font-size="15" font-weight="600">{escape(text)}</text>'


def ticks(lo, hi, count=5):
    """Round tick values covering [lo, hi], and the range they span."""
    if hi <= lo:
        lo, hi = (lo - 1, hi + 1) if lo == 0 else (lo - abs(lo)/2, hi + abs(hi)/2)
    raw = (hi - lo)/count
    power = 10**floor(log10(raw))
    step = next(m*power for m in (1, 2, 2.5, 5, 10) if m*power >= raw)
    first, last = floor(lo/step + 1e-9), ceil(hi/step - 1e-9)
    values = [round(k*step, 12) for k in range(first, last + 1)]
    return values, (values[0], values[-1])


def _tick_format(values):
    """Format ticks with the decimals their step needs; never print a negative zero."""
    step = values[1] - values[0] if len(values) > 1 else 1
    places = max(0, -floor(log10(step) + 1e-9))
    if round(step/10**floor(log10(step)), 6) == 2.5:
        places += 1
    return lambda v: f"{0.0 if abs(v) < step*1e-6 else v:.{places}f}"


def legend(series, x, y):
    out = []
    for name, color in series:
        out.append(f'<rect x="{num(x)}" y="{num(y)}" width="12" height="12" rx="2" fill="{color}"/>'
                   f'<text x="{num(x + 18)}" y="{num(y + 10)}" fill="{INK}" font-size="13">{escape(name)}</text>')
        x += 30 + 7.5*len(name)
    return "".join(out)


def bar_chart(rows, *, title, description, unit, ids, series=None, fmt=lambda v: f"{v:.4f}", width=760):
    """Horizontal bars from a zero line, one group per row.

    rows: (label, values) with one value per series; a None value is drawn as a dash.
    series: (name, colour) per value, shown as a legend when there is more than one.
    """
    series = series or [("", SERIES[0])]
    values = [v for _, vs in rows for v in vs if v is not None]
    lo, hi = min(values + [0]), max(values + [0])
    if lo < 0:  # room left of the longest falling bar for its value label
        lo -= .2*(hi - lo)
    xt, xr = ticks(lo, hi)
    bar, gap = 14, 2
    step = len(series)*(bar + gap) + 14
    top = 70 if len(series) > 1 else 50
    label_w = 230
    p = Panel(label_w, top, width - label_w - 90, step*len(rows), xr, (0, 1))
    p.axes(xt, [], unit, "", xfmt=_tick_format(xt))
    zero = p.sx(0)
    p.items.append(f'<line x1="{num(zero)}" x2="{num(zero)}" y1="{top - 6}" y2="{num(top + step*len(rows))}" '
                   f'stroke="{AXIS}" stroke-width="1"/>')
    for i, (label, vs) in enumerate(rows):
        y = top + i*step + 7
        p.text(label_w - 10, y + len(series)*(bar + gap)/2 + 4, label, anchor="end", size=13)
        for j, value in enumerate(vs):
            yy = y + j*(bar + gap)
            if value is None:
                p.text(zero + 6, yy + bar - 2, "—", color=MUTED, size=12)
                continue
            x0, x1 = sorted((zero, p.sx(value)))
            p.items.append(f'<rect x="{num(x0)}" y="{num(yy)}" width="{num(max(x1 - x0, .5))}" height="{bar}" '
                           f'rx="2" fill="{series[j][1]}"/>')
            if value >= 0:
                p.text(x1 + 6, yy + bar - 2, fmt(value), color=MUTED, size=12)
            else:
                p.text(x0 - 6, yy + bar - 2, fmt(value), anchor="end", color=MUTED, size=12)
    extra = [heading(title, 24, 26)]
    if len(series) > 1:
        extra.append(legend(series, label_w, 40))
    return svg(width, top + step*len(rows) + 56, title, description, [p], extra, ids=ids)


def stacked_chart(rows, *, title, description, unit, ids, series, fmt=lambda v: f"{v:.4f}", width=760):
    """Horizontal bars whose parts stack from a zero line, rises to the right and falls to the left.

    rows: (label, values) with one value per series; a None or zero value takes no room. The label at
    the end of a bar is the net sum, marked as such where the parts have both signs.
    series: (name, colour) per value, always shown as a legend.
    """
    parts = [(label, [v or 0.0 for v in vs], all(v is None for v in vs)) for label, vs in rows]
    ups = [sum(v for v in vs if v > 0) for _, vs, _ in parts]
    downs = [sum(v for v in vs if v < 0) for _, vs, _ in parts]
    lo, hi = min(downs + [0]), max(ups + [0])
    if lo < 0:  # room left of the longest falling bar for its value label
        lo -= .2*(hi - lo)
    xt, xr = ticks(lo, hi)
    bar, step, top = 16, 26, 70
    label_w = min(230, max(90, 16 + 7*max((len(label) for label, _, _ in parts), default=0)))
    p = Panel(label_w, top, width - label_w - 90, step*len(parts), xr, (0, 1))
    p.axes(xt, [], unit, "", xfmt=_tick_format(xt))
    zero = p.sx(0)
    p.items.append(f'<line x1="{num(zero)}" x2="{num(zero)}" y1="{top - 6}" y2="{num(top + step*len(parts))}" '
                   f'stroke="{AXIS}" stroke-width="1"/>')
    for i, (label, vs, blank) in enumerate(parts):
        y = top + i*step + 5
        p.text(label_w - 10, y + bar - 3, label, anchor="end", size=13)
        right, left = 0.0, 0.0
        for k, value in enumerate(vs):
            if not value:
                continue
            start = right if value > 0 else left
            x0, x1 = sorted((p.sx(start), p.sx(start + value)))
            p.items.append(f'<rect x="{num(x0)}" y="{y}" width="{num(max(x1 - x0, .5))}" height="{bar}" '
                           f'fill="{series[k][1]}"/>')
            if value > 0:
                right += value
            else:
                left += value
        net = fmt(sum(vs))
        if right and left:
            net = f"net {net}"
        if blank:
            p.text(zero + 6, y + bar - 3, "—", color=MUTED, size=12)
        elif right or not left:
            p.text(p.sx(right) + 6, y + bar - 3, net, color=MUTED, size=12)
        else:
            p.text(p.sx(left) - 6, y + bar - 3, net, anchor="end", color=MUTED, size=12)
    extra = [heading(title, 24, 26), legend(series, label_w, 40)]
    return svg(width, top + step*len(parts) + 56, title, description, [p], extra, ids=ids)


def line_chart(series, *, title, description, xlabel, ylabel, ids, width=760, fmt=lambda v: f"{v:.4f}"):
    """Lines through (x, y) points; a None y breaks the line. Each line is labelled at its end."""
    xs = [x for _, pts in series for x, y in pts if y is not None]
    ys = [y for _, pts in series for x, y in pts if y is not None]
    xt, xr = ticks(min(xs), max(xs))
    yt, yr = ticks(min(ys), max(ys))
    p = Panel(80, 60, width - 80 - 170, 280, xr, yr)
    p.axes(xt, yt, xlabel, ylabel, xfmt=_tick_format(xt), yfmt=_tick_format(yt))
    for k, (name, pts) in enumerate(series):
        color = SERIES[k % len(SERIES)]
        runs, run = [], []
        for x, y in pts:
            if y is None:
                runs, run = runs + [run] * bool(run), []
            else:
                run.append((x, y))
        runs += [run] * bool(run)
        for r in runs:
            if len(r) > 1:
                p.line(r, color)
            for x, y in r:
                p.dot(x, y, color)
        if runs:
            x, y = runs[-1][-1]
            p.text(p.sx(x) + 10, p.sy(y) + 4, name, size=12)
    return svg(width, 400, title, description, [p], [heading(title, 24, 26)], ids=ids)


def histogram(values, *, title, description, xlabel, ids, bins=24, marks=(), width=760):
    """Counts of values in equal bins, with labelled vertical marks such as the nominal and percentiles.

    Null values and marks are left out; with no values there is no chart.
    """
    values = [v for v in values if v is not None]
    marks = [(name, m) for name, m in marks if m is not None]
    if not values:
        return ""
    lo, hi = min(values), max(values)
    if hi == lo:
        hi = lo + 1
    size = (hi - lo)/bins
    counts = [0]*bins
    for v in values:
        counts[min(int((v - lo)/size), bins - 1)] += 1
    xt, xr = ticks(min([lo] + [m for _, m in marks]), max([hi] + [m for _, m in marks]))
    yt, yr = ticks(0, max(counts))
    p = Panel(80, 60, width - 120, 260, xr, yr)
    p.axes(xt, yt, xlabel, "Samples", xfmt=_tick_format(xt), yfmt=lambda v: f"{v:g}")
    for k, c in enumerate(counts):
        x0, x1 = p.sx(lo + k*size), p.sx(lo + (k + 1)*size)
        p.items.append(f'<rect x="{num(x0 + .5)}" y="{num(p.sy(c))}" width="{num(max(x1 - x0 - 1, .5))}" '
                       f'height="{num(p.sy(0) - p.sy(c))}" fill="{SERIES[0]}"/>')
    for k, (name, x) in enumerate(marks):
        p.items.append(f'<line x1="{num(p.sx(x))}" x2="{num(p.sx(x))}" y1="60" y2="{num(p.sy(0))}" '
                       f'stroke="{INK if k == 0 else SERIES[1]}" stroke-width="1.5" stroke-dasharray="4 3"/>')
        p.text(p.sx(x) + 4, 72 + 14*k, name, size=12, halo=True)
    return svg(width, 380, title, description, [p], [heading(title, 24, 26)], ids=ids)


def waterfall(steps, *, title, description, unit, ids, total="Total", fmt=lambda v: f"{v:+.4f}", width=760):
    """Each step starts where the last ended; the final bar is the sum. Rises and falls take two colours."""
    ends, run = [], 0.0
    for _, value in steps:
        ends.append((run, run + value))
        run += value
    rows = [(label, a, b) for (label, _), (a, b) in zip(steps, ends)] + [(total, 0.0, run)]
    xt, xr = ticks(min([0.0] + [min(a, b) for _, a, b in rows]), max([0.0] + [max(a, b) for _, a, b in rows]))
    bar, step, top, label_w = 16, 26, 50, 230
    p = Panel(label_w, top, width - label_w - 90, step*len(rows), xr, (0, 1))
    p.axes(xt, [], unit, "", xfmt=_tick_format(xt))
    zero = p.sx(0)
    p.items.append(f'<line x1="{num(zero)}" x2="{num(zero)}" y1="{top - 6}" y2="{num(top + step*len(rows))}" '
                   f'stroke="{AXIS}" stroke-width="1"/>')
    for i, (label, a, b) in enumerate(rows):
        y = top + i*step + 5
        last = i == len(rows) - 1
        color = INK if last else (SERIES[1] if b >= a else SERIES[0])
        x0, x1 = sorted((p.sx(a), p.sx(b)))
        p.text(label_w - 10, y + bar - 3, label, anchor="end", size=13, weight=600 if last else 400)
        p.items.append(f'<rect x="{num(x0)}" y="{y}" width="{num(max(x1 - x0, .5))}" height="{bar}" rx="2" '
                       f'fill="{color}"/>')
        p.text(x1 + 6, y + bar - 3, fmt(b - a), color=MUTED, size=12)
    extra = [heading(title, 24, 26)]
    return svg(width, top + step*len(rows) + 56, title, description, [p], extra, ids=ids)
