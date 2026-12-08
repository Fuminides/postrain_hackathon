# Halo Competition submission: working folder

Everything for the submission in one place, for reading on GitHub. Claude on PEANUT keeps it current. Cutoff:
**14 Dec 2026, 07:59 UTC** (Dec 13, 11:59 PM PT); only what is on the public fork's `work` branch by then counts.
The organizers moved it from 10 Dec on 6 Dec (Halo's competition branch, README "Changes since Dec 1"); judging runs
Dec 14-20 and the winners are announced on Dec 21.

| File | What it is |
|---|---|
| [`TODO.md`](TODO.md) | What is left before the cutoff, who does it, and what waits on you |
| [`FIGURES.md`](FIGURES.md) | The 20 candidate figures, with a box ticked when all their data exists |
| [`WRITING_POINTS.md`](WRITING_POINTS.md) | The claims the writeup should make, with every number and its source |
| [`WORKED_EXAMPLES.md`](WORKED_EXAMPLES.md) | Two real test records with E12's answers, for figure 2 and the Finding A section |
| [`DIAGRAMS.md`](DIAGRAMS.md) | Box-by-box contents of the three diagrams (figures 1, 3, 16), with the palette |
| [`figures/`](figures/) | Figures drawn so far (PNG to look at, PDF for a paper) and their scripts and data |
| [`final_diagrams/`](final_diagrams/) | Diagrams you have approved (figure 1, the method) |
| [`diagrams/`](diagrams/) | The diagrams session's drafts and scripts (branch `exp/spark-diagrams`, merged here) |
| [`figures/from_mac/`](figures/from_mac/) | The Mac's E15 and E08 figures, copied here to be seen (old style; one has wrong numbers, see FIGURES.md) |

Where the submission itself lives:
- The code, recipes and result block: branch `work` of the public fork `Fuminides/halo` (pushed once the result block
  is filled; until then on the private copy `Fuminides/halo-private`).
- The model: Hugging Face `Fuminides/postrain-e12c`. Data and eval rows: `Fuminides/halo-decomposer-data` and
  `Fuminides/halo-decomposer-eval`.
- The writeup: built by you on Lovable, from the brief that `build_writeup.py` writes once the eval ends.
