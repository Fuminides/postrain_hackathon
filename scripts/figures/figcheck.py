#!/usr/bin/env python3
"""
figcheck: review a figure off-screen, before anybody sees it.

    import figcheck
    problems = figcheck.check(fig, venue='icml', debug='check.png')
    figcheck.wording(fig, '../paper')
    figcheck.page_preview(fig, 'preview.png', venue='icml')

check() measures what can be measured: texts that collide with each other,
texts that sit on top of the data, texts cut by the edge of the figure, type
that is too small, lines that are too thin, and a size the venue cannot hold.
wording() compares the words of the figure with the text of the paper.
page_preview() pastes the figure at its real size into a mock page, next to
body text and a caption, so its legibility can be judged by eye.
kind() names the sort of figure (lines, points, bars, heatmap).

Nothing here opens a window: everything is drawn in memory (Agg).
"""

import io
import re
from pathlib import Path

import matplotlib.font_manager
import matplotlib.image
import matplotlib.lines
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import PathCollection, QuadMesh
from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle

try:                                    # same folder, inside the skill or in a project
    from figstyle import VENUES
except ImportError:                     # used on its own: no venue checks
    VENUES = {}


# ---------------------------------------------------------------------------
# Geometry: every text is a rectangle, possibly rotated, in pixel coordinates
# ---------------------------------------------------------------------------
def _box(text, renderer):
    """Corners (4x2, pixels) of the rectangle a text occupies, following its rotation."""
    aligned = text.get_window_extent(renderer)
    angle = text.get_rotation()
    if angle % 180 == 0:
        w, h = aligned.width, aligned.height
    elif angle % 180 == 90:
        w, h = aligned.height, aligned.width
    else:
        # Width and height of the text itself: measure it unrotated
        text.set_rotation(0)
        flat = text.get_window_extent(renderer)
        text.set_rotation(angle)
        w, h = flat.width, flat.height
    cx, cy = (aligned.x0 + aligned.x1) / 2, (aligned.y0 + aligned.y1) / 2
    # Shrink a little: the box includes empty space above and below the glyphs,
    # and texts that merely touch are not a collision
    w, h = max(w - 2, 1), h * 0.8
    a = np.deg2rad(angle)
    rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    corners = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    return corners @ rot.T + [cx, cy]


def _overlap(p, q):
    """True if two convex quadrilaterals overlap (separating-axis test)."""
    for poly in (p, q):
        edges = np.roll(poly, -1, axis=0) - poly
        for normal in np.column_stack([-edges[:, 1], edges[:, 0]]):
            a, b = p @ normal, q @ normal
            if a.max() <= b.min() or b.max() <= a.min():
                return False            # a line separates them
    return True


def _inside(points, poly):
    """Which points (Nx2) fall inside a convex quadrilateral given by its corners."""
    edges = np.roll(poly, -1, axis=0) - poly
    rel = points[:, None, :] - poly[None, :, :]
    cross = edges[None, :, 0] * rel[:, :, 1] - edges[None, :, 1] * rel[:, :, 0]
    return (cross >= 0).all(axis=1) | (cross <= 0).all(axis=1)


def _rect(bbox):
    """Corners of an axis-aligned bounding box."""
    return np.array([[bbox.x0, bbox.y0], [bbox.x1, bbox.y0], [bbox.x1, bbox.y1], [bbox.x0, bbox.y1]])


# ---------------------------------------------------------------------------
# What is drawn: texts and data marks
# ---------------------------------------------------------------------------
def _tick_labels(axis):
    """Tick labels that are actually drawn: visible and inside the axis limits."""
    lo, hi = sorted(axis.get_view_interval())
    slack = 1e-9 * max(abs(lo), abs(hi), 1)
    out = []
    for tick in axis.get_major_ticks() + axis.get_minor_ticks():
        if tick.get_visible() and lo - slack <= tick.get_loc() <= hi + slack:
            out += [tick.label1, tick.label2]
    return out


def _texts(fig):
    """Every text the reader will see, as (kind, Text, axes or None)."""
    found = [('figure text', t, None) for t in fig.texts]
    for sub in getattr(fig, 'subfigs', []):
        found += [('figure text', t, None) for t in sub.texts]
    for legend in fig.legends:
        found += [('legend entry', t, None) for t in legend.get_texts()] + [('legend title', legend.get_title(), None)]
    for ax in fig.get_axes():
        if not ax.get_visible():
            continue
        found += [('title', t, ax) for t in (ax.title, ax._left_title, ax._right_title)]
        for name, axis in (('x', ax.xaxis), ('y', ax.yaxis)):
            if not axis.get_visible():
                continue                # e.g. the hidden x axis of a twin axes
            found += [(f'{name} label', axis.label, ax), (f'{name} offset', axis.offsetText, ax)]
            found += [(f'{name} tick label', t, ax) for t in _tick_labels(axis)]
        found += [('text in plot', t, ax) for t in ax.texts]
        legend = ax.get_legend()
        if legend is not None and legend.get_visible():
            found += [('legend entry', t, ax) for t in legend.get_texts()] + [('legend title', legend.get_title(), ax)]
    return [(kind, t, ax) for kind, t, ax in found if t.get_visible() and t.get_text().strip()]


def _data_points(ax):
    """Pixels covered by the lines and scatter points of an axes (Nx2)."""
    clouds = []
    for line in ax.get_lines():
        if not line.get_visible():
            continue
        px = line.get_transform().transform(np.asarray(line.get_xydata(), dtype=float))
        px = px[np.isfinite(px).all(axis=1)]
        if len(px) > 1 and line.get_linestyle() not in ('None', '', ' '):
            # One point every 2 pixels along the line, so no text can hide between vertices
            dist = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(px, axis=0).T))])
            steps = np.arange(0, dist[-1], 2.0)
            px = np.column_stack([np.interp(steps, dist, px[:, 0]), np.interp(steps, dist, px[:, 1])])
        clouds.append(px)
    for coll in ax.collections:
        if isinstance(coll, PathCollection) and coll.get_visible():      # scatter
            clouds.append(coll.get_offset_transform().transform(np.asarray(coll.get_offsets(), dtype=float)))
    if not clouds:
        return np.empty((0, 2))
    pts = np.vstack(clouds)
    box = ax.bbox                        # what falls outside the axes is clipped, not drawn
    return pts[(pts[:, 0] >= box.x0) & (pts[:, 0] <= box.x1) & (pts[:, 1] >= box.y0) & (pts[:, 1] <= box.y1)]


def _quote(text):
    s = ' '.join(text.get_text().split())
    return f'"{s[:32]}…"' if len(s) > 33 else f'"{s}"'


# ---------------------------------------------------------------------------
# The check
# ---------------------------------------------------------------------------
def check(fig, venue=None, min_font=6.0, min_line=0.5, debug=None, verbose=True):
    """
    Look for layout problems in a figure. Returns a list of problem descriptions
    (empty if none) and prints a report.

    venue    : a key of figstyle.VENUES; checks the figure fits its page
    min_font : smallest acceptable type, in points at the figure's own size
    min_line : thinnest acceptable data line, in points (ICML asks for 0.5)
    debug    : path of a PNG where the offending texts are boxed in red

    The figure must have been created at its final size: the sizes are read as
    they are, without any scaling.
    """
    if not hasattr(fig.canvas, 'get_renderer'):
        FigureCanvasAgg(fig)             # a backend that cannot measure text: draw on Agg
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    texts = _texts(fig)
    boxes = [_box(t, renderer) for _, t, _ in texts]
    problems, notes, marked = [], [], []

    # 1. Texts that collide with each other
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            if texts[i][1] is texts[j][1] or not _overlap(boxes[i], boxes[j]):
                continue
            if texts[i][1].get_text() == texts[j][1].get_text() and np.allclose(boxes[i], boxes[j], atol=1):
                continue                # the same label drawn twice by overlaid axes
            problems.append(f'texts overlap: {texts[i][0]} {_quote(texts[i][1])} and '
                            f'{texts[j][0]} {_quote(texts[j][1])}')
            marked += [boxes[i], boxes[j]]

    # 2. Texts cut by the edge of the figure
    width, height = fig.bbox.width, fig.bbox.height
    for (kind, t, _), box in zip(texts, boxes):
        if box[:, 0].min() < -1 or box[:, 1].min() < -1 or box[:, 0].max() > width + 1 or box[:, 1].max() > height + 1:
            problems.append(f'cut off at the edge of the figure: {kind} {_quote(t)}')
            marked.append(box)

    # 3. Texts and legends lying on top of the data
    for ax in fig.get_axes():
        if not ax.get_visible():
            continue
        pts = _data_points(ax)
        for (kind, t, owner), box in zip(texts, boxes):
            if owner is ax and kind == 'text in plot' and _inside(pts, box).any():
                problems.append(f'text lies on top of a line or points: {_quote(t)}')
                marked.append(box)
        legend = ax.get_legend()
        if legend is not None and legend.get_visible():
            box = _rect(legend.get_window_extent(renderer))
            bars = [p for p in ax.patches if isinstance(p, Rectangle) and p.get_visible()
                    and _overlap(box, _rect(p.get_window_extent(renderer)))]
            if _inside(pts, box).any() or bars:
                problems.append('the legend covers data: move it, or label the lines directly')
                marked.append(box)
        for legend in fig.legends:          # a legend shared by the whole figure
            box = _rect(legend.get_window_extent(renderer))
            if legend.get_visible() and _inside(pts, box).any():
                problems.append('the figure legend covers data: place it outside the panels')
                marked.append(box)

    # 4. Axis labels longer than the axis they describe
    for (kind, t, ax), box in zip(texts, boxes):
        if kind == 'x label' and np.ptp(box[:, 0]) > ax.bbox.width + 2:
            problems.append(f'x label is wider than its axis: {_quote(t)}. Break it over two lines')
            marked.append(box)
        if kind == 'y label' and np.ptp(box[:, 1]) > ax.bbox.height + 2:
            problems.append(f'y label is taller than its axis: {_quote(t)}. Break it over two lines')
            marked.append(box)

    # 5. Type that is too small, lines that are too thin
    small = [(t.get_fontsize(), _quote(t)) for _, t, _ in texts if t.get_fontsize() < min_font - 1e-6]
    if small:
        problems.append(f'{len(small)} text(s) smaller than {min_font:g} pt (smallest {min(small)[0]:g} pt), '
                        f'e.g. {min(small)[1]}')
    thin = [l for ax in fig.get_axes() for l in ax.get_lines()
            if l.get_visible() and l.get_linestyle() not in ('None', '', ' ') and 0 < l.get_linewidth() < min_line - 1e-6]
    if thin:
        problems.append(f'{len(thin)} line(s) thinner than {min_line:g} pt')
    sizes = sorted({round(float(t.get_fontsize()), 1) for _, t, _ in texts})

    # 6. Size against the venue's page
    w_in, h_in = fig.get_size_inches()
    if venue is not None:
        if venue not in VENUES:
            raise ValueError(f"Unknown venue '{venue}'. Known: {', '.join(VENUES)}")
        spec = VENUES[venue]
        match = [name for name, w in spec['widths'].items() if abs(w - w_in) < 0.02]
        if w_in > max(spec['widths'].values()) + 0.02:
            problems.append(f"{w_in:.2f} in wide: wider than the {venue} text block "
                            f"({max(spec['widths'].values()):.2f} in)")
        elif match:
            notes.append(f'width {w_in:.2f} in = {venue} {match[0]}')
        else:
            notes.append(f"width {w_in:.2f} in is none of {venue}'s widths "
                         f"({', '.join(f'{k} {v:.2f}' for k, v in spec['widths'].items())}): "
                         f'fine for side-by-side figures, include it at this width')
        if spec['height'] and h_in > spec['height']:
            problems.append(f"{h_in:.2f} in tall: taller than the {venue} text block ({spec['height']:.2f} in)")
    legends = list(fig.legends) + [ax.get_legend() for ax in fig.get_axes() if ax.get_legend() is not None]
    if any(getattr(legend, '_loc', None) == 0 for legend in legends):
        notes.append("a legend is placed with loc='best': it can land elsewhere in the saved file "
                     'than in this check. Give it an explicit loc')
    if getattr(fig, '_suptitle', None) is not None and fig._suptitle.get_text().strip():
        notes.append('the figure has a title: in a paper the caption does that job')

    if debug is not None:
        _debug_image(fig, marked, debug)
    if verbose:
        print(f'figcheck: {w_in:.2f} x {h_in:.2f} in, {len(texts)} texts, type sizes {sizes} pt')
        for note in notes:
            print(f'  · {note}')
        for problem in problems[:8]:
            print(f'  ✗ {problem}')
        if len(problems) > 8:
            print(f'  ✗ ... and {len(problems) - 8} more')
        print(f"  {'✓ no problems found' if not problems else f'{len(problems)} problem(s)'}"
              + (f' (boxed in red in {debug})' if debug is not None and problems else ''))
    return problems


def _debug_image(fig, boxes, path):
    """Save the figure with a red outline around each offending text."""
    to_fig = fig.transFigure.inverted()
    outlines = [fig.add_artist(Polygon(to_fig.transform(b), closed=True, fill=False, edgecolor='red',
                                       linewidth=0.8, transform=fig.transFigure)) for b in boxes]
    for o in outlines:
        o.set_in_layout(False)           # the outlines must not move the layout
    # Same resolution as the check: a legend placed with loc='best' can move at another one
    fig.savefig(path, format='png', dpi=fig.dpi, bbox_inches=None)
    for o in outlines:
        o.remove()


# ---------------------------------------------------------------------------
# The words of the figure against the text of the paper
# ---------------------------------------------------------------------------
_NUMERIC = re.compile(r'^[\s\d.,:;%+\-−–×·eE^{}$\\()/<>=≤≥]*$')      # tick numbers, cell values
_PANEL = re.compile(r'^\(?[a-zA-Z]\)?$')                              # (a), b, C


def _plain(tex):
    """LaTeX source reduced to the words a reader sees."""
    tex = re.sub(r'(?<!\\)%.*', '', tex)                             # comments
    for mark, char in ((r'\%', '%'), (r'\&', '&'), (r'\_', '_'), (r'\#', '#'), ('~', ' '), (r'\\', ' ')):
        tex = tex.replace(mark, char)
    tex = re.sub(r'\\[a-zA-Z]+\*?', ' ', tex)                        # commands go, their arguments stay
    return ' '.join(re.sub(r'[{}$]', '', tex).split())


def _names_in(ax):
    """Labels of the plotted series of an axes: what legends and end labels show."""
    artists = list(ax.get_lines()) + list(ax.collections) + list(ax.patches) + list(ax.containers)
    return {' '.join(str(a.get_label()).split()) for a in artists
            if a.get_label() and not str(a.get_label()).startswith('_')}


def wording(fig, text, verbose=True):
    """
    Compare the words of a figure with the text of the paper.

    text : a .tex file, or a folder searched for .tex files (with subfolders)

    Names (legend entries, names on the lines, category tick labels) must appear
    in the text exactly as written: a missing one, or one that differs in
    capitals, is a problem. Axis labels and headings are plain-word phrases that
    seldom appear verbatim, so for those only the words absent from the text are
    listed, as notes to look at.

    Returns the list of problems (empty if none) and prints a report.
    """
    text = Path(text)
    files = [text] if text.is_file() else sorted(text.rglob('*.tex'))
    if not files:
        if verbose:
            print(f'wording: no .tex files in {text}; nothing compared')
        return []
    source = _plain(' '.join(f.read_text(errors='replace') for f in files))
    lowered = source.lower()

    fig.canvas.draw()
    problems, notes, seen = [], [], set()
    for kind, t, ax in _texts(fig):
        phrase = ' '.join(t.get_text().replace('$', '').split())
        # Numbers drawn through mathtext (log axes, the Computer Modern face) arrive
        # as \mathdefault{10^{2}}: without the command they are plain numbers
        if phrase in seen or _NUMERIC.match(re.sub(r'\\[a-zA-Z]+', '', phrase)) or _PANEL.match(phrase):
            continue
        seen.add(phrase)
        is_name = (kind == 'legend entry' or kind.endswith('tick label')
                   or (ax is not None and phrase in _names_in(ax)))
        bare = re.sub(r'\s*\([^)]*\)\s*$', '', phrase)               # without a trailing "(unit)"
        if phrase in source or bare in source:
            continue
        if is_name and (phrase.lower() in lowered or bare.lower() in lowered):
            at = lowered.index(bare.lower())
            problems.append(f'name written differently in the text: "{phrase}" (the text has '
                            f'"{source[at:at + len(bare)]}")')
        elif is_name:
            problems.append(f'name not in the text: "{phrase}"')
        elif bare.lower() not in lowered:
            words = dict.fromkeys(w for w in re.findall(r'[^\W\d_]{4,}', bare.lower())
                                  if not re.search(rf'\b{re.escape(w)}', lowered))
            if words:
                notes.append(f'{kind} "{phrase}": not in the text: {", ".join(words)}')

    if verbose:
        print(f'wording: {len(seen)} texts of the figure against {len(files)} .tex file(s) in {text}')
        for note in notes:
            print(f'  · {note}')
        for problem in problems:
            print(f'  ✗ {problem}')
        print(f"  {'✓ every name appears in the text' if not problems else f'{len(problems)} problem(s)'}")
    return problems


def kind(fig):
    """The sort of figure, in a few words: 'lines, one panel', 'bars + points, several panels'."""
    marks, panels = set(), 0
    for ax in fig.get_axes():
        if not ax.get_visible() or ax.get_label() == '<colorbar>':
            continue
        panels += 1
        lines = [l for l in ax.get_lines() if l.get_visible()]
        if ax.images or any(isinstance(c, QuadMesh) for c in ax.collections):
            marks.add('heatmap')
        # A line of two points with no name is a reference line (axhline), not data
        if any(l.get_linestyle() not in ('None', '', ' ')
               and (len(l.get_xdata()) > 2 or not str(l.get_label()).startswith('_')) for l in lines):
            marks.add('lines')
        if any(isinstance(c, PathCollection) for c in ax.collections) or any(
                l.get_linestyle() in ('None', '', ' ') and l.get_marker() not in ('None', None, '', ' ') for l in lines):
            marks.add('points')
        if any(isinstance(p, Rectangle) for p in ax.patches):
            marks.add('bars')
    return f"{' + '.join(sorted(marks)) or 'other'}, {'one panel' if panels == 1 else 'several panels'}"


# ---------------------------------------------------------------------------
# The figure as it will look on the page
# ---------------------------------------------------------------------------
_FILLER = ('Body text of the paper at its real size, ten point serif, set here only to give the '
           'eye a ruler. If the words inside the figure look much smaller than these lines, they are '
           'too small; if they look bigger, the figure was made larger than it needs to be. ')


def page_preview(fig, path, venue=None, caption='Figure 1. The caption, at the size the venue sets it in.'):
    """
    Paste the figure, at its real size, into a mock piece of page: body text
    above, caption below, in the column (or text block) that will hold it.

    Read the PNG and compare the type inside the figure with the body text.
    """
    w_in, h_in = fig.get_size_inches()
    # The container is the narrowest width of the venue that holds the figure
    widths = sorted(VENUES[venue]['widths'].values()) if venue in VENUES else [w_in]
    container = next((w for w in widths if w >= w_in - 0.02), w_in)
    margin, above, below, dpi = 0.2, 0.75, 0.35, 200

    buffer = io.BytesIO()
    fig.savefig(buffer, format='png', dpi=dpi, bbox_inches=None)
    buffer.seek(0)
    image = matplotlib.image.imread(buffer)

    page_w, page_h = container + 2 * margin, h_in + above + below + 2 * margin
    page = Figure(figsize=(page_w, page_h), dpi=dpi, facecolor='white', layout='none')
    FigureCanvasAgg(page)
    # The first Times-like face this machine has (both venues set their text in Times)
    installed = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
    face = next((n for n in ('Times New Roman', 'Nimbus Roman', 'Liberation Serif') if n in installed), 'DejaVu Serif')
    serif = dict(family=face, color='0.35')
    # Body text: wrapped by hand to the container width (about 16 characters per inch at 10 pt)
    per_line = int(container * 16.5)
    words, lines, current = (_FILLER * 3).split(), [], ''
    for word in words:
        if len(current) + len(word) + 1 > per_line:
            lines.append(current)
            current = word
        else:
            current = f'{current} {word}'.strip()
    for k, line in enumerate(lines[:4]):
        page.text(margin / page_w, 1 - (margin + 0.02 + k * 0.167) / page_h, line, fontsize=10, va='top', **serif)
    # The figure, centred in its container, pixel for pixel
    left = (margin + (container - w_in) / 2) / page_w
    bottom = (margin + below) / page_h
    ax = page.add_axes([left, bottom, w_in / page_w, h_in / page_h])
    ax.imshow(image, interpolation='none', aspect='auto')
    ax.axis('off')
    caption_size = VENUES.get(venue, {}).get('caption', 9)
    page.text(0.5, (margin + below - 0.12) / page_h, caption, fontsize=caption_size, ha='center', va='top', **serif)
    # The limits of the column, as two faint vertical rules
    for x in (margin, margin + container):
        page.add_artist(matplotlib.lines.Line2D([x / page_w] * 2, [0, 1], color='0.85', linewidth=0.5))
    page.savefig(path, format='png', dpi=dpi)
    return path
