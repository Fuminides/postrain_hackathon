"""
What every figure of the writeup shares (scientific-visualization skill). The page is the Lovable writeup, read in a
browser, so the type is sans (Arial) at NeurIPS's full width; the same files can go into a later paper. Scripts: fig*.py here, run with MPLBACKEND=Agg from this folder.

    from paper import paper, fs
    paper.use()
    ...
    paper.save(fig, 'harm_map')
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / '.claude/skills/scientific-visualization/scripts'))
import figstyle as fs  # noqa: E402

HERE = Path(__file__).resolve().parent

# The names the writeup uses (experiments/results/E14/spark/halo_release/build_writeup.py). Append at the end only:
# a colour depends on the position.
NAMES = ['E12 (submitted)', 'Qwen3-4B (base)', 'E11 (SFT)', 'e12b (realised-loss reward)',
         'gpt-oss-120b', 'E13 (judge-only reward)']  # E13 sixth (pink), not fifth (sky blue, too close to E12's blue)
# The two policies computed from the dataset, not answered by a model: drawn in black with their own markers.
REFERENCE, REFUSE_ALL = 'Ground-truth decision', 'Refusing everything'

paper = fs.Paper(
    venue='neurips',
    names=NAMES,
    highlight='E12 (submitted)',
    text=None,  # no .tex yet: the wording follows build_writeup.py, checked by hand
    out=HERE,
)


def use(aspect=0.62, fraction=1.0):
    return paper.use(aspect=aspect, fraction=fraction, face='sans')
