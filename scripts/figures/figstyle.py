#!/usr/bin/env python3
"""
figstyle: make a paper figure at its final size, in the paper's own type.

For a paper, one file holds what all its figures share (see assets/paper_template.py):

    paper = fs.Paper(venue='icml', names=['Our method', 'Baseline A', 'Baseline B'],
                     highlight='Our method', text='../paper', out='figures')

and every figure script uses it:

    paper.use('column')                       # style, typeface and size of an ICML column
    fig, ax = plt.subplots()
    for name in paper.names:
        ax.plot(x, y[name], label=name, **paper.style(name))
    fs.end_labels(ax)                         # names on the lines
    paper.save(fig, 'learning_curves')        # exact size; checks layout and wording

The same functions exist without a paper file: fs.use, fs.styles, fs.save.

The look (line widths, grid, colours, sizes) lives in one file,
assets/figstyle.mplstyle. This module adds what a style file cannot hold:
venues, typefaces, the colour of each series, labels on lines and saving.
"""

import dataclasses
import json
from pathlib import Path
from string import ascii_lowercase

import matplotlib as mpl
import matplotlib.font_manager
import matplotlib.pyplot as plt
import numpy as np

# The style file sits in ../assets inside the skill, or next to this module
# when both files have been copied into a project.
_HERE = Path(__file__).resolve().parent
STYLE_FILE = _HERE / 'figstyle.mplstyle'
if not STYLE_FILE.exists():
    STYLE_FILE = _HERE.parent / 'assets' / 'figstyle.mplstyle'
# Figures kept as examples with the user's permission (only inside the skill)
EXAMPLES_INDEX = _HERE.parent / 'examples' / 'index.json'

# ---------------------------------------------------------------------------
# Venues
# ---------------------------------------------------------------------------
# Widths a figure can take and height of the text block, in inches, and the
# typeface of the body text. Every number was measured by compiling the venue's
# own LaTeX class and printing \textwidth, \columnwidth, \textheight and the
# font (TeX points: 72.27 per inch). See references/venues.md.
PT = 1 / 72.27
VENUES = {
    'neurips': {'widths': {'full': 397.485 * PT}, 'height': 650.43 * PT, 'face': 'times', 'caption': 10},
    'icml': {'widths': {'column': 234.8775 * PT, 'full': 487.8225 * PT}, 'height': 650.43 * PT,
             'face': 'times', 'caption': 9},
    'iclr': {'widths': {'full': 397.485 * PT}, 'height': 650.43 * PT, 'face': 'times'},
    'aaai': {'widths': {'column': 239.394 * PT, 'full': 505.89 * PT}, 'height': 650.43 * PT, 'face': 'times'},
    'tmlr': {'widths': {'full': 469.755 * PT}, 'height': 650.43 * PT, 'face': 'cm'},
    'ieee': {'widths': {'column': 252.0 * PT, 'full': 516.0 * PT}, 'height': 696.0 * PT, 'face': 'times'},
    # elsarticle: '5p' is the two-column layout; '3p' and '1p' are single-column ones
    'elsevier': {'widths': {'column': 252.0 * PT, 'full': 522.0 * PT, '3p': 468.0 * PT, '1p': 384.0 * PT},
                 'height': 682.0 * PT, 'face': 'cm'},
    'lncs': {'widths': {'full': 347.124 * PT}, 'height': 549.138 * PT, 'face': 'cm'},
}

# ---------------------------------------------------------------------------
# Typefaces: the figure is set in the face of the text around it
# ---------------------------------------------------------------------------
# Sizes are in points at the printed size. A serif face has a smaller body than
# Arial at the same nominal size, so it is set one point larger.
_SERIF_SIZES = {'font.size': 9, 'axes.labelsize': 9, 'axes.titlesize': 9, 'xtick.labelsize': 8,
                'ytick.labelsize': 8, 'legend.fontsize': 8}
FACES = {
    # No venue, or a venue set in a sans-serif face: the style file as it is (Arial)
    'sans': {},
    # Times: NeurIPS, ICML, ICLR, AAAI, IEEE. TrueType fonts first: matplotlib embeds an
    # OpenType (CFF) font, such as Nimbus Roman or TeX Gyre Termes, as if it were
    # TrueType, which leaves a malformed font in the PDF (fonts_ok reports it).
    'times': {'font.family': 'serif', 'mathtext.fontset': 'stix', **_SERIF_SIZES,
              'font.serif': ['Times New Roman', 'Liberation Serif', 'STIXGeneral', 'Nimbus Roman',
                             'TeX Gyre Termes', 'DejaVu Serif']},
    # Computer Modern / Latin Modern: TMLR, LNCS, Elsevier's default. CMU Serif in its
    # TrueType version is Computer Modern with bold, italic and accents. cmr10 ships with
    # matplotlib (TrueType, no bold); it has no minus sign of its own, hence the numbers
    # through mathtext. Latin Modern comes last: it is OpenType (see above), and it is
    # named by its 10 pt design because under 'Latin Modern Roman' matplotlib mixes the
    # optical sizes (regular from one, bold from another).
    'cm': {'font.family': 'serif', 'mathtext.fontset': 'cm', 'axes.formatter.use_mathtext': True, **_SERIF_SIZES,
           'font.serif': ['CMU Serif', 'cmr10', 'LM Roman 10', 'DejaVu Serif']},
}

# Larger text and thicker lines for slides and posters
SLIDES = {
    'font.size': 14, 'axes.labelsize': 16, 'axes.titlesize': 18, 'xtick.labelsize': 12,
    'ytick.labelsize': 12, 'legend.fontsize': 12, 'axes.linewidth': 1.5, 'grid.linewidth': 1.0,
    'lines.linewidth': 2.5, 'lines.markersize': 8, 'xtick.major.width': 1.5, 'ytick.major.width': 1.5,
    'xtick.major.size': 6, 'ytick.major.size': 6,
}

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
# One colour per series, in this fixed order (the same as the style file's cycle).
# Blue, vermilion and green come first, the user's choice; the order of the
# other three is the one that keeps the first five furthest apart for
# colour-blind readers. More than six series: small multiples, not more colours.
CATEGORICAL = ['#0072B2', '#D55E00', '#009E73', '#E69F00', '#56B4E9', '#CC79A7']
ACCENT = CATEGORICAL[0]     # the paper's own method, in every figure
ACCENT2 = CATEGORICAL[1]    # a second protagonist in the grey scheme
# Only for the grey scheme (styles(..., grey=True)): series the reader should
# hardly look at. Told apart by lightness, and by dashes beyond three.
GREYS = ['#3C3C3C', '#858585', '#ADADAD']
_DASHES = ['-', (0, (5, 2)), (0, (1.5, 1.5))]

# What the last use() chose, so that save() can check against the same venue
_current = {'venue': None}


def _bold_computer_modern():
    """
    Let bold text in CMU Serif find its bold font.

    The bold of Computer Modern is called "Bold Extended", so matplotlib files it
    as an expanded font and, asked for bold at normal width, prefers the regular
    weight. Filing it as normal width (in memory only) makes bold text bold.
    """
    manager = mpl.font_manager.fontManager
    changed = False
    for i, font in enumerate(manager.ttflist):
        if font.name == 'CMU Serif' and font.stretch != 'normal':
            manager.ttflist[i] = dataclasses.replace(font, stretch='normal')   # the entries are read-only
            changed = True
    if changed and hasattr(manager, '_findfont_cached'):
        manager._findfont_cached.cache_clear()      # forget the answers given before the change


def figsize(venue, width=None, aspect=0.62, fraction=1.0):
    """
    Size in inches of a figure for a venue.

    venue    : a key of VENUES ('neurips', 'icml', ...)
    width    : 'column' or 'full'; default is the venue's first (narrowest) width
    aspect   : height / width
    fraction : share of that width, e.g. 0.5 for two figures side by side
    """
    if venue not in VENUES:
        raise ValueError(f"Unknown venue '{venue}'. Known: {', '.join(VENUES)}")
    widths = VENUES[venue]['widths']
    width = width or next(iter(widths))
    if width not in widths:
        raise ValueError(f"'{venue}' has no width '{width}'. It has: {', '.join(widths)}")
    w = widths[width] * fraction
    return (w, w * aspect)


def use(venue=None, width=None, aspect=0.62, fraction=1.0, slides=False, face=None):
    """
    Apply the style, the venue's typeface and the default figure size.

    face : 'sans', 'times' or 'cm'. Default is the face of the venue's body text
           (Times for NeurIPS and ICML), so the figure matches the page; without
           a venue, and for slides, it is 'sans' (Arial).

    Returns the figure size in inches, or None without a venue. Each call starts
    from matplotlib's defaults, so nothing of a previous call survives. Seaborn's
    set_theme/set_style/set_context must not be called after it: they overwrite it.
    """
    if venue is not None and venue not in VENUES:
        raise ValueError(f"Unknown venue '{venue}'. Known: {', '.join(VENUES)}")
    face = face or ('sans' if slides or venue is None else VENUES[venue]['face'])
    if face not in FACES:
        raise ValueError(f"Unknown face '{face}'. Known: {', '.join(FACES)}")
    plt.style.use(['default', STYLE_FILE])
    mpl.rcParams.update(FACES[face])
    if face == 'cm':
        _bold_computer_modern()
    if slides:
        mpl.rcParams.update(SLIDES)
    _current['venue'] = venue
    if venue is None:
        return None
    size = figsize(venue, width, aspect, fraction)
    mpl.rcParams['figure.figsize'] = size
    return size


def styles(names, highlight=None, second=None, grey=False):
    """
    Plot keywords for each series: one colour each, the same in every figure.

    names     : all series, always in the same order for the whole paper
    highlight : the series the paper is about; it takes blue and a thicker line
    grey      : False (default) gives every other series its own colour.
                True, only when the user asks for it, turns them grey, so the
                reader looks at the highlighted series and hardly at the rest
    second    : with grey=True, one more series kept in colour (vermilion)

    Returns {name: dict(color=..., linewidth=..., linestyle=..., zorder=...)},
    to be used as ax.plot(x, y, label=name, **styles[name]). For bars or points
    take only the colour: styles[name]['color'].

    A colour depends only on the position of the name in the list: appending a
    name leaves the colours of the earlier ones untouched.
    """
    if grey and highlight is None:
        raise ValueError('grey=True needs highlight: the one series that keeps its colour')
    base = mpl.rcParams['lines.linewidth']
    # The palette for the series that are not highlighted
    pool = GREYS if grey else [c for c in CATEGORICAL if highlight is None or c != ACCENT]
    out, k = {}, 0
    for name in names:
        if name == highlight:
            out[name] = dict(color=ACCENT, linewidth=base * 1.35, linestyle='-', zorder=3)
        elif grey and name == second:
            out[name] = dict(color=ACCENT2, linewidth=base * 1.35, linestyle='-', zorder=3)
        else:
            # When the palette runs out it starts again with a dash pattern
            out[name] = dict(color=pool[k % len(pool)], linewidth=base * (0.8 if grey else 1.0),
                             linestyle=_DASHES[(k // len(pool)) % 3], zorder=2)
            k += 1
    return out


def end_labels(ax, labels=None, pad=4, fontsize=None):
    """
    Write the name of each line at its right end, in the line's colour.

    Replaces the legend when the lines end far enough apart. Labels that would
    touch are moved apart vertically and joined to their line by a thin leader.

    labels   : optional {line label: text to show}, e.g. to break a long name
               over two lines with '\\n'
    pad      : gap between the end of the line and the text, in points
    fontsize : default is the legend font size

    Returns the created annotations. If the names do not fit the figure width
    (the check run by save() says so), go back to a legend.
    """
    fig = ax.figure
    fig.canvas.draw()                      # pixel positions are valid only after a draw
    fontsize = fontsize or mpl.rcParams['legend.fontsize']
    if isinstance(fontsize, str):
        fontsize = mpl.font_manager.FontProperties(size=fontsize).get_size_in_points()
    px_per_pt = fig.dpi / 72
    thick = mpl.rcParams['lines.linewidth']

    items = []
    for line in ax.get_lines():
        name = line.get_label()
        if not name or name.startswith('_'):
            continue                       # unnamed lines (reference lines, bands)
        xy = np.asarray(line.get_xydata(), dtype=float)
        xy = xy[np.isfinite(xy).all(axis=1)]
        if not len(xy):
            continue
        text = (labels or {}).get(name, name)
        height = (text.count('\n') + 1) * fontsize * 1.25 * px_per_pt
        items.append(dict(line=line, text=text, end=xy[-1], height=height,
                          want=ax.transData.transform(xy[-1])[1]))
    if not items:
        return []

    # Spread the labels vertically (in pixels) so that none touches its neighbour:
    # push up from the bottom, then down from the top of the axes if they overflow
    items.sort(key=lambda it: it['want'])
    pos = [it['want'] for it in items]
    for i in range(1, len(items)):
        pos[i] = max(pos[i], pos[i - 1] + (items[i - 1]['height'] + items[i]['height']) / 2)
    top = ax.bbox.y1
    if pos[-1] > top:
        pos[-1] = top
        for i in range(len(items) - 2, -1, -1):
            pos[i] = min(pos[i], pos[i + 1] - (items[i]['height'] + items[i + 1]['height']) / 2)

    out = []
    for it, p in zip(items, pos):
        line, dy = it['line'], (p - it['want']) / px_per_pt
        moved = abs(dy) > 2                # points
        out.append(ax.annotate(
            it['text'], xy=it['end'], xycoords='data', xytext=(pad + (4 if moved else 0), dy),
            textcoords='offset points', ha='left', va='center', fontsize=fontsize,
            color=line.get_color(), annotation_clip=False,
            fontweight='bold' if line.get_linewidth() > thick else 'normal',
            arrowprops=dict(arrowstyle='-', linewidth=0.4, color=line.get_color(),
                            shrinkA=1, shrinkB=1) if moved else None))
    return out


def panel_labels(axes, headings=None, fmt='({})'):
    """
    Mark panels (a), (b), (c) in bold above their top-left corner.

    headings : optional list of short plain-word headings, one per panel, written
               after the letter ("(a) Small networks")
    fmt      : '({})' gives (a); '{}' gives a
    """
    size = mpl.rcParams['axes.titlesize']
    for i, ax in enumerate(np.ravel(axes)):
        letter = ax.annotate(fmt.format(ascii_lowercase[i]), xy=(0, 1), xycoords='axes fraction',
                             xytext=(0, 4), textcoords='offset points', ha='left', va='bottom',
                             fontweight='bold', fontsize=size)
        if headings is not None and headings[i]:
            # Anchored to the letter, so it starts where the letter ends
            ax.annotate(headings[i], xy=(1, 0), xycoords=letter, xytext=(4, 0),
                        textcoords='offset points', ha='left', va='bottom', fontsize=size)


def fonts_ok(pdf_path, verbose=True):
    """
    True if every font of a PDF is embedded, none is Type 3 and none is an
    OpenType font embedded as if it were TrueType.

    Type 3 is what matplotlib writes by default: each glyph is a drawing, not
    text. The style sets pdf.fonttype 42, so a Type 3 here means the figure was
    saved without the style. With pdf.fonttype 42 matplotlib also embeds OpenType
    (CFF) fonts under the TrueType label; viewers tolerate it, a publisher's
    checker may not, so the typefaces of this module put TrueType fonts first.
    Returns None if no PDF reader (pypdf) is installed.
    """
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            from PyPDF2 import PdfReader
        except ImportError:
            return None

    fonts = {}
    for page in PdfReader(str(pdf_path)).pages:
        resources = page.get('/Resources')
        page_fonts = resources.get_object().get('/Font') if resources is not None else None
        for ref in (page_fonts.get_object().values() if page_fonts is not None else []):
            font = ref.get_object()
            subtype = str(font.get('/Subtype'))
            # A composite (Type 0) font keeps its descriptor in the descendant font
            holder = font['/DescendantFonts'][0].get_object() if subtype == '/Type0' else font
            descriptor = holder.get('/FontDescriptor')
            descriptor = descriptor.get_object() if descriptor is not None else {}
            embedded = subtype == '/Type3' or any(
                key in descriptor for key in ('/FontFile', '/FontFile2', '/FontFile3'))
            # A file that starts with 'OTTO' is OpenType (CFF); under /FontFile2 it is mislabelled
            mislabelled = '/FontFile2' in descriptor and descriptor['/FontFile2'].get_object().get_data()[:4] == b'OTTO'
            fonts[str(font.get('/BaseFont', font.get('/Name', '?')))] = (subtype, embedded, mislabelled)

    ok = True
    for name, (subtype, embedded, mislabelled) in fonts.items():
        bad = subtype == '/Type3' or not embedded or mislabelled
        ok = ok and not bad
        if verbose or bad:
            why = ('' if embedded else ', NOT embedded') + (', OpenType embedded as TrueType: use a TrueType font' if mislabelled else '')
            print(f"  {'✗' if bad else '✓'} {name}: {subtype.lstrip('/')}{why}")
    return ok


def save(fig, name, formats=('pdf', 'png'), dpi=300, check=True, text=None):
    """
    Save a figure at exactly the size it was created with, and review it.

    name    : path without extension, e.g. 'figures/learning_curves'
    formats : 'pdf' for the paper, 'png' to look at it
    dpi     : resolution of the raster formats
    check   : run figcheck.check on the figure (layout, type size, venue)
    text    : a .tex file or a folder of them; if given, figcheck.wording
              compares the words of the figure with the text of the paper

    No bbox_inches='tight': a tight box changes the size of the file, LaTeX then
    rescales it and the font sizes are no longer the ones that were chosen.
    Returns the list of written paths.
    """
    name = Path(name)
    if name.suffix.lstrip('.') in ('pdf', 'png', 'svg', 'eps', 'tiff', 'jpg'):
        name = name.with_suffix('')
    name.parent.mkdir(parents=True, exist_ok=True)

    paths = []
    for fmt in formats:
        path = name.with_name(f'{name.name}.{fmt}')
        fig.savefig(path, format=fmt, dpi=dpi, bbox_inches=None)
        paths.append(path)
    w, h = fig.get_size_inches()
    print(f"saved {', '.join(str(p) for p in paths)}  ({w:.2f} x {h:.2f} in)")

    for path in paths:
        if path.suffix == '.pdf' and fonts_ok(path, verbose=False) is False:
            print(f'  ✗ {path}: font problem (run fonts_ok on it). Was use() called before plotting?')

    if check or text is not None:
        try:
            import figcheck                # here, not at the top: figcheck imports this module
        except ImportError:
            print('  · figcheck.py not found next to figstyle.py: the figure was not checked')
            return paths
        if check:
            figcheck.check(fig, venue=_current['venue'])
        if text is not None:
            figcheck.wording(fig, text)
        _example_hint(fig, name, figcheck)
    return paths


def _example_hint(fig, name, figcheck):
    """Say so when the skill holds no kept example of this kind of figure yet."""
    if not EXAMPLES_INDEX.exists():
        return                             # copied into a project: no examples folder
    index = json.loads(EXAMPLES_INDEX.read_text())
    kind = figcheck.kind(fig)
    if kind in {e['kind'] for e in index['kept']} or str(name.resolve()) in index['declined']:
        return
    print(f'  · no kept example of this kind yet ({kind}). Once the user is happy with a figure made '
          f'for a real paper, ask whether it may be kept as an example (see SKILL.md, step 7)')


class Paper:
    """
    What all the figures of one paper share: the venue, the names of the series
    in a fixed order, which one is the paper's own, where the text is and where
    the figures go. Define it once per paper (assets/paper_template.py) and
    import it in every figure script.

    names     : every method, dataset or condition that appears as a series, with
                the exact name the text uses. Append new ones at the end: a
                colour depends on the position, so earlier ones never change
    highlight : the paper's own method (blue, thicker)
    text      : the .tex file or the folder with the .tex files of the paper
    out       : folder where the figures are saved
    grey      : True only if the user asked for the grey scheme
    """

    def __init__(self, venue, names, highlight=None, text=None, out='figures', grey=False, second=None):
        if venue not in VENUES:
            raise ValueError(f"Unknown venue '{venue}'. Known: {', '.join(VENUES)}")
        if len(set(names)) != len(names):
            raise ValueError('names has repeated entries')
        if highlight is not None and highlight not in names:
            raise ValueError(f'highlight "{highlight}" is not one of names')
        self.venue, self.names, self.highlight = venue, list(names), highlight
        self.text, self.out, self.grey, self.second = text, Path(out), grey, second

    def use(self, width=None, aspect=0.62, fraction=1.0, face=None):
        """Apply the style with this paper's venue; returns the figure size."""
        return use(self.venue, width, aspect, fraction, face=face)

    def style(self, name):
        """Plot keywords of one series: ax.plot(x, y, label=name, **paper.style(name))."""
        if name not in self.names:
            raise KeyError(f'"{name}" is not in this paper\'s names. Append it to the list in the paper '
                           f'file (at the end, so the others keep their colours). Names: {self.names}')
        return styles(self.names, self.highlight, self.second, self.grey)[name]

    def color(self, name):
        """The colour of one series, for bars and points."""
        return self.style(name)['color']

    def save(self, fig, name, **kwargs):
        """Save into the paper's figure folder; checks layout and, if text is set, wording."""
        kwargs.setdefault('text', self.text)
        return save(fig, self.out / name, **kwargs)
