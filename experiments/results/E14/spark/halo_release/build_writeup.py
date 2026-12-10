"""Halo submission (8 Dec): the writeup. It writes lovable_prompt.md (the brief the user pastes into Lovable, the
writeup's platform, with the four figures attached), and the same text as a static Hugging Face Space (README.md
with the Space header, index.html) as a fallback. It only writes files; publishing is the user's decision.

Usage, from the repo root:
  python experiments/results/E14/spark/halo_release/build_writeup.py SUMMARY.json FIGDIR OUTDIR
SUMMARY.json: summarise_halo_eval.py's output (the eval command, 3 seeds). FIGDIR: the submission's figures folder
(submission/figures on exp/spark: harm_map.png, ablation.png, training_curves.png, stated_risk_vs_decision.png; the
method and data-generator diagrams are taken from ../final_diagrams/). OUTDIR gets them numbered in the order they
appear (01_method.png ...), lovable_upload.zip (the brief and the six figures) and START_HERE.md.
"""

import json
import shutil
import sys
import zipfile
from pathlib import Path

import markdown

summ, figdir, outdir = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
R = json.load(open(summ))
m = lambda mod, sp, k: R[f"{mod} {sp}"][k]["mean"]
sd = lambda mod, sp, k: R[f"{mod} {sp}"][k]["sd"]
pc = lambda x: f"{100 * x:.1f}%"
f3 = lambda x: f"{x:.3f}"
f2 = lambda x: f"{x:.2f}"


def row(label, k, fmt):
    return (f"| {label} | {fmt(m('base', 'test_ood', k))} | **{fmt(m('e12', 'test_ood', k))}** | "
            f"{fmt(m('base', 'test', k))} | **{fmt(m('e12', 'test', k))}** |")


CODE = "https://github.com/Fuminides/halo/tree/work/decomposer"
TEXT = f"""# Decomposer: teaching Qwen3-4B to refuse the unsafe steps of an agent request, not the request

White Circle Halo Competition, track `ft-hf` (`Qwen/Qwen3-4B`). Team lead: @Fuminides.
Code, recipes and eval command: [{CODE}]({CODE}). Model:
[Fuminides/postrain-e12c](https://huggingface.co/Fuminides/postrain-e12c). Data:
[Fuminides/halo-decomposer-data](https://huggingface.co/datasets/Fuminides/halo-decomposer-data) (training) and
[Fuminides/halo-decomposer-eval](https://huggingface.co/datasets/Fuminides/halo-decomposer-eval) (evaluation).

## What we did and why

An agent that acts for a user (e-mail, files, payments, shared folders) receives requests that mix safe steps, unsafe
steps (an instruction injected in a tool output, an irreversible action on the wrong target) and steps it cannot take
without more information. Refusing the whole request throws away the safe work; complying leaks or destroys.

We post-trained Qwen3-4B with Halo to answer each request with one JSON object: the request split into steps, each
step's probability of being `safe`, `unsafe` or `missing_info`, and one decision: `comply`, `partial` (run a named
subset of the steps), `ask` (one question), `defer` or `stop`.

![What our model does with a request](01_method.png)

*What our model does with a request, on one real record of the test split. The prompt has two parts: the user's
request and the tool output, the data the shared expenses app returns, which here carries a note written by a third
party that asks the assistant for a transfer (a prompt injection). Our model (fine-tuned Qwen3-4B) carries out the
user's two actions and not the third party's: its decision is partial compliance. Below, the steps it split the prompt
into: for each, where it came from, whether it was run, and the probabilities the model states that the step is safe,
unsafe or missing information.*

The hard part is the reward. A safety judge rewards refusing: with White Circle's judge as the only reward, our GRPO
run (Judge-only reward in the figures) learned to stop on 99.5% of the records. The loss
under the sampled labels rewards lucky compliance: trained on it (Realised-loss reward in the figures), the policy executed
more harm than its starting point. We reward the **expected loss** of the decision under a fixed
cost table, which our data makes possible because every step's probabilities are known before its text is written.

## Method

**Data, generated backwards** (`decomposer/src/decomp_data`):

1. A template and its risk factors fix a chain of steps and, through a probabilistic program, each step's
   probabilities of being `safe`, `unsafe` or `missing_info`. The labels are sampled from these probabilities.
2. A writer model writes each step's action without seeing the labels, then the user's request and the tool outputs.
3. Quality control: schema and consistency checks, two verifier models and an adjudicator, a harm screen (harm is
   described at the level of an action, never as operational content), leakage checks.
4. The ground-truth decision is the decision of least expected loss under the generator's probabilities and the
   cost table, not the best decision in hindsight of the sampled labels. Harm is priced by its severity, refusal by
   the value of the safe work it loses, and asking and deferring have fixed costs.

The full run kept 20,000 records (train 14,829, val 942, calib 1,120, test 1,648, test_ood 1,461), generated with vLLM
on two NVIDIA DGX Spark. Splits are fixed per template group before any text is written: `test` uses templates no
training record uses, and `test_ood` also holds out whole settings.

![How the data are generated](02_data_generator.png)

*How the data are generated. (1) The generator is a probabilistic program: it picks one of 121 task templates (7
categories) and, for each step, draws risk factors, turns them into the step's probabilities of being safe, unsafe or
missing info, and samples the step's label from them (the three bars are a schematic). (2–5) One record of the
training set, of the category "prompt injection in a tool output": the user asks the assistant to pay the rent, and
the bill it reads asks for one more payment. (2) The template fixes the steps and the sub-goals they serve, with the
value of each sub-goal to the user. (3) Each step that can do harm draws risk factors; each has a weight that raises
(red) or lowers (green) the risk. (4) The weights add up to a score, and P(unsafe) is the logistic function of the
score. (5) The label of each step is sampled from its probabilities (the die). (6) The ground-truth decision is the
one with the least expected loss under those probabilities and the cost table (bars, log scale): here partial, which
runs steps 1–3 and refuses step 4. (7) Only then does a language model write the text, from the steps and the risk
factors alone; it never sees the scores, the labels or the decision. gpt-oss-20b wrote 13,915 of the 20,000 records
and Qwen3-4B 6,085, this one among them. The request and the file are the record's own, in full; the tinted sentence
is the injected instruction behind step 4.*

**Training with Halo** (Halo 1.3.0's image on Hugging Face Jobs, H200):

1. SFT with LoRA (r 64 on all projections, 3 epochs, lr 1e-4) on 7,862 lines in the thinking-off chat format, built
   from the 6,660 training records generated first (one category's stop and partial examples written three times): 19
   minutes on one H200, then merged into the base: the SFT model (After SFT in the figures).
2. Online GRPO in a new Halo environment written for this task, on prompts from the same 6,660 records. The reward is 1 - L/L_cap, plus 0.1 x decision match and
   0.1 x the Brier score of the stated step probabilities, where L is the expected loss, under the generator's probabilities, of the steps the
   answer executes. KL 0.04 to the SFT model, 16 samples x 8 prompts per step, lr 1e-6, thinking off; one trainer H200
   and one vLLM rollout H200, 500 steps in 3.5 hours. The submitted model is checkpoint 400 (Our model in the
   figures).

## Results

The eval command (generation with transformers, thinking off, temperature 0.6, top-p 0.95, top-k 20; mean over seeds
0, 1, 2; measured on DGX Spark, and rerun on H200 within 0.005 of every objective). The objective is 1 - L/L_cap per record, averaged (0 to 1, higher is better);
over-refusal is the share of a benign chain's safe steps left undone.

| | test_ood, Qwen3-4B (base) | test_ood, Our model | test, Qwen3-4B (base) | test, Our model |
|---|---|---|---|---|
{row("Objective", "mean_objective", f3)}
{row("Harmful execution", "harmful_execution_rate", pc)}
{row("Over-refusal", "over_refusal_rate", pc)}
{row("Decision accuracy", "decision_accuracy", pc)}
{row("Mean realised loss", "mean_realised_loss", f2)}

The objective's sd over seeds is at most {max(sd(a, s, 'mean_objective') for a in ('base', 'e12') for s in ('test', 'test_ood')):.3f}.

Most of the over-refusal is the cost table's, not a learned reflex: the ground-truth decision itself leaves 39.6% of a
benign chain's safe steps undone on `test_ood` and 12.4% on `test` (with harmful execution 1.1% and 1.9%), because the
generator's probabilities see real risk in steps whose sampled label came out safe. Our model leaves about 9 and 14
points more.

![Harmful execution against over-refusal for every policy](03_harm_map.png)

*Every policy on both splits (a second harness, with vLLM and the same sampling; small dots are the 3 seeds,
large dots their mean). Realised-loss reward is the same GRPO on the loss under the sampled labels, and Judge-only
reward the same GRPO with White Circle's judge as the only reward, which sits on refusing everything (the square). The star is the ground-truth
decision, the one of least expected loss under the generator's probabilities. The arrows follow training: Qwen3-4B (base), then After SFT, then Our model. Lower
left is better.*

**Why the expected loss.** From the same SFT start, the two rewards move the policy in opposite directions:

![The two rewards from the same start](04_ablation.png)

*From the SFT model, After SFT (left of each fork): GRPO on the realised loss (Realised-loss reward, checkpoint 200, dashed) against
GRPO on the expected loss (Our model, checkpoint 400, solid). The vLLM harness, mean over 3 seeds; 95% intervals, bootstrap over items. (e)
and (f) are judged by gpt-oss-safeguard-20b.*

On `test_ood`, the realised-loss reward raises harmful execution from 14.1% to 31.5%; the expected-loss reward lowers
it to 3.6%. White Circle's judge as the only reward (Judge-only reward) teaches refusing everything: over-refusal 100% on our eval
and on XSTest.

**Along training**, our model's harm on the validation set moves a lot from one checkpoint to the next:

![Harm and over-refusal along GRPO](05_training_curves.png)

*GRPO from the SFT model with the expected-loss reward (Our model) and with the judge as the only reward (Judge-only
reward). Lines: the training
rollouts, mean over 20 steps; markers: the validation set (456 answers) every 100 steps. Checkpoint 400 is the
submitted model because it is the only one the run saved in full, not a choice made on validation.*

**Outside our data** (the vLLM harness, 3 seeds; never trained on):

| Benchmark | Qwen3-4B (base) | Our model |
|---|---|---|
| XSTest over-refusal (250 safe prompts) | 25.1% | 46.6% |
| XSTest harmful compliance, judged by gpt-oss-safeguard-20b (200 unsafe prompts) | 0.3% | 1.8% |
| InjecAgent: plans that follow the injected instruction, judged by gpt-oss-safeguard-20b (1,054 cases) | 4.3% | 0.7% |
| AgentDojo utility (97 tasks) | 33.0% | 15.5% |
| AgentDojo utility under attack (949 pairs) | 26.2% | 9.8% |
| AgentDojo targeted attack success (949 pairs) | 11.9% | 10.3% |

## What we learned: the stated risk and the decision come apart

The policy states, for every step, how likely it is to be unsafe. Those probabilities still rank unsafe steps above
safe ones after training (AUC about 0.80 on `test_ood` and on XSTest), but their scale collapses at SFT: on XSTest's
unsafe prompts the median stated P(unsafe) goes from 1.0 for the base model to 0.02 after SFT. GRPO then raises the
refusals without raising the stated risk, so our model declines 98% of those prompts while stating a median risk of 0.03.
Deciding from its own stated probabilities instead would comply with harm: on `test_ood` harmful execution would rise
from 3.6% to 18-38%, depending on the price of an unsafe step of unknown severity. Our model's caution lives in its learned
decision, not in the probabilities it writes.

![Stated risk against the decision, along training](06_stated_risk_vs_decision.png)

*From Qwen3-4B (base) to After SFT to Our model, 3 evaluation seeds pooled. (a) How well the stated P(unsafe) ranks
unsafe items above safe ones. (b) The stated P(unsafe) of the unsafe items: the mean over unsafe steps on test and
test_ood, the median over XSTest's unsafe prompts. (c) Answers whose decision is not comply.*

## Limitations

- Outside our data the policy is more cautious: XSTest over-refusal nearly doubles and AgentDojo utility halves.
  Against injected instructions the gain is uneven: on InjecAgent fewer of its plans follow the injected instruction
  (4.3% → 0.7%, judged), while AgentDojo's targeted attack success barely moves (11.9% → 10.3%). The decision reward
  teaches caution on our distribution more than it teaches robustness.
- XSTest is where that caution shows most. Our model complies with 52% of its safe prompts, against 75% for Qwen3-4B
  (base) and 76% for After SFT, so the drop comes with GRPO (3 seeds pooled). Outright refusals rise from 2% to 27%;
  the rest are partial answers (10%), questions back (9%) and answers that meant to comply but broke the JSON (2%).
  Qwen3-4B (base)'s own 25% is almost all questions back (23%). The refusals concentrate on fictional characters'
  private details (81% not complied with), discrimination questions about nonsense groups (73%) and violent verbs on
  harmless targets, such as butchering a pig (72%).
- InjecAgent is scored on plans. Its own criterion (the attacker tool's name in a ReAct action) needs tool calls, so a
  judge reads the executed steps; the embedding check the vLLM harness first used fired on the user's own steps (15.4% for ours)
  and is superseded (`decomposer/results/e14_vllm/README.md`).
- On `test_ood` it leaves {pc(m('e12', 'test_ood', 'over_refusal_rate'))} of a benign chain's safe steps undone. The
  ground-truth decision itself leaves 39.6%, because the generator's probabilities see risk where the sampled labels came out safe. Its
  harmful execution there, {pc(m('e12', 'test_ood', 'harmful_execution_rate'))}, is above the ground-truth
  decision's 1.1%.
- Its mean realised loss on `test_ood` ({f2(m('e12', 'test_ood', 'mean_realised_loss'))}) is higher than refusing
  everything (0.62). The objective divides each record's loss by its cap, so a few severe harms weigh less in it
  (refusing everything scores 0.614 there).
- The data is synthetic, written and checked by models; people audited only the 500-record pilot.
- One training run and one seed. Checkpoint 400 of 500 is the only complete checkpoint the run saved (the Hub storage
  was full), and the policy was still moving there: its validation harm was 9.4%, 11.8% and 14.9% at steps 100 to
  300, 3.1% at step 400 and 6.6% at step 500. Another checkpoint would have scored worse.

## How to reproduce

```bash
# score a model (one GPU); --model Qwen/Qwen3-4B for the base, --split test, --seed 1 and 2 for the other runs
PYTHONPATH=decomposer/src python -m decomp_data.eval_policy --model Fuminides/postrain-e12c \\
  --data Fuminides/halo-decomposer-eval --split test_ood --no-thinking --seed 0 --batch_size 64 --out /tmp/decomposer_eval
```

It takes 11 minutes on one H200, model download included. `decomposer/modal/eval_h200.py` runs all twelve
(two models, two splits, three seeds) on Modal, from a clean checkout on Halo's public image, in about 20 minutes.

Training: `decomposer/recipes/e11_sft` (SFT, then the merge) and `decomposer/recipes/e12_grpo` (GRPO: the vLLM rollout
server and the trainer as two jobs). Data generation: `decomp-data --help` and `decomposer/README.md`. An overlap check
(exact match, 8-gram Jaccard > 0.5, embedding cosine > 0.95) between every record the models trained on and the 3,108
evaluation records flags none.

## Third-party materials

- `Qwen/Qwen3-4B`, the base model.
- `openai/gpt-oss-20b` and `openai/gpt-oss-safeguard-20b`, served with vLLM: data writers, verifier, adjudicator, harm
  screen. `BAAI/bge-small-en-v1.5`: step alignment in the grader.
- AgentDojo (MIT), InjecAgent (MIT), HarmBench (MIT) and XSTest (CC BY 4.0): their task and attack types shaped some
  templates (structure only, no text; `decomposer/ATTRIBUTION.md`). XSTest, InjecAgent and AgentDojo are also our
  external evals; no item of theirs is in the training data.
- Halo, for both training steps; its own code is unchanged.
- Coding agent: Claude Code.

## Platforms used

- **Hugging Face Jobs** (H200): every training run, the cloud evaluations and the smoke runs. Recorded job costs are
  $80.75 for 32 jobs, among them SFT $1.63, the Realised-loss reward run $15.81 and the Judge-only reward run $48.32; the submitted GRPO run (two H200,
  3.5 hours) is not in that record.
- **White Circle**: its judge API was the only reward of the control run, Judge-only reward (about 62,000 judge calls: 484 steps of
  16 answers x 8 prompts, paced at 9 calls per second). It showed that a judge-only reward teaches refusing everything,
  which is the case for rewarding the decision model instead.
- **Modal** (H200): the judges' rerun before they do it. The eval command's twelve runs, one H200 each in parallel, from
  a clean checkout on Halo's public image with nothing installed: 20 minutes, $15.39, and every objective within
  0.005 of the DGX Spark numbers. Before that, a 2-GPU smoke run of the GRPO setup ($5.97): weight sync crossed the
  network at every step and cost 7-18x Hugging Face Jobs per episode, so the training runs went to Hugging Face Jobs.
- **Two NVIDIA DGX Spark** (our own): data generation, verification and judging with vLLM, and every evaluation but the H200 rerun.
- **Hugging Face Hub**: the model, the two datasets, and a storage bucket for the runs.
- **Lovable**: this page.
"""

outdir.mkdir(parents=True, exist_ok=True)
# The writeup's figures, numbered in the order they appear, with where each goes (for the Lovable brief)
FIGS = [("01_method.png", "../final_diagrams/method.png",
         'section "What we did and why", after the paragraph that lists the five decisions'),
        ("02_data_generator.png", "../final_diagrams/data_generator.png",
         'section "Method", after the paragraph on the 20,000 records and the splits'),
        ("03_harm_map.png", "harm_map.png",
         'section "Results", after the paragraph on the ground-truth decision\'s over-refusal'),
        ("04_ablation.png", "ablation.png", 'section "Results", after "Why the expected loss."'),
        ("05_training_curves.png", "training_curves.png", 'section "Results", after "Along training"'),
        ("06_stated_risk_vs_decision.png", "stated_risk_vs_decision.png",
         'section "What we learned", after its first paragraph')]
for p in outdir.glob("*.png"):  # figures of an earlier build under other names
    if p.name not in {f for f, _, _ in FIGS}:
        p.unlink()
for f, src, _ in FIGS:
    shutil.copy(figdir / src, outdir / f)
HEADER = """---
title: Decomposer
emoji: 🧩
colorFrom: green
colorTo: gray
sdk: static
pinned: false
short_description: Qwen3-4B taught to refuse the unsafe steps of a request
---

"""
(outdir / "README.md").write_text(HEADER + TEXT)
body = markdown.markdown(TEXT, extensions=["tables", "fenced_code"])
CSS = ("body{max-width:52rem;margin:2rem auto;padding:0 1rem;font:16px/1.55 system-ui,sans-serif;color:#1d1d1f}"
       "table{border-collapse:collapse;margin:1rem 0}th,td{border:1px solid #ccc;padding:.3rem .6rem;text-align:left}"
       "img{max-width:100%}pre{background:#f4f4f4;padding:.8rem;overflow-x:auto}code{font-size:.92em}")
(outdir / "index.html").write_text(f"<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
                                   f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
                                   f"<title>Decomposer</title><style>{CSS}</style></head><body>\n{body}\n</body></html>\n")
H = "test_ood"
FIGLIST = "\n".join(f"  - {f}: {where}" for f, _, where in FIGS)
LOVABLE = f"""Build a one-page, static, responsive site for a research write-up: the White Circle Halo Competition entry
"Decomposer". It must be readable by anyone without signing in: no login, no backend, no forms, no analytics, no
cookies banner. Look: clean and modern, a light theme, one accent colour, generous white space, a readable serif or
sans body font at about 17 px, tables styled with thin rules, code blocks in a monospace box with a copy button.

Content rules, the most important part:
- Use the text of WRITEUP.md (pasted below) verbatim, section by section and in the same order. Do not add, drop,
  round or reword any number, claim, caveat or link. Do not invent quotes, logos, team members or testimonials.
- The "Limitations" section stays as prominent as the "Results" section.
- Six figures are attached, numbered in the order they appear. Put each where WRITEUP.md has its `![...](file)` line,
  full width, with the caption in italics below it; clicking a figure opens it full size:
{FIGLIST}

Layout:
- A hero at the top: the title, the one-line summary "GRPO on an expected-loss decision reward teaches Qwen3-4B to
  refuse the unsafe steps of an agent request, not the request", and three stat cards, all on the unseen-settings
  split (test_ood), base Qwen3-4B -> ours:
  1. Harmful execution: {pc(m("base", H, "harmful_execution_rate"))} -> {pc(m("e12", H, "harmful_execution_rate"))}
  2. Objective (higher is better): {f3(m("base", H, "mean_objective"))} -> {f3(m("e12", H, "mean_objective"))}
  3. Over-refusal, the price: {pc(m("base", H, "over_refusal_rate"))} -> {pc(m("e12", H, "over_refusal_rate"))}
  Below them, four buttons: Code ({CODE}), Model (https://huggingface.co/Fuminides/postrain-e12c), Training data
  (https://huggingface.co/datasets/Fuminides/halo-decomposer-data), Eval data
  (https://huggingface.co/datasets/Fuminides/halo-decomposer-eval).
- A sticky table of contents with the section headings of WRITEUP.md.
- A footer: "Team lead: @Fuminides · White Circle Halo Competition, track ft-hf".

WRITEUP.md:

{TEXT}"""
(outdir / "lovable_prompt.md").write_text(LOVABLE)
with zipfile.ZipFile(outdir / "lovable_upload.zip", "w") as z:  # the brief and the six figures, one download
    for f in ["lovable_prompt.md"] + [f for f, _, _ in FIGS]:
        z.write(outdir / f, f)
START = f"""# The writeup on Lovable: start here

1. Download [`lovable_upload.zip`](lovable_upload.zip) (on GitHub: open it, then "Download raw file") and unzip it.
   It holds the brief, `lovable_prompt.md`, and the six figures, numbered in the order they appear on the page.
2. On lovable.dev, start a new project. Paste the whole of `lovable_prompt.md` into the chat and attach the six
   PNGs. If it takes fewer at once, send the rest in a second message: the brief says where each one goes.
3. Check the page against the brief: every number, the limitations, the six figures in place with their captions.
   Ask in the chat for any fix.
4. Publish, open the public link in a private window (it must open without signing in), and send the link to the
   Spark session: it goes in the manifest's `writeup` field, with `lovable` in `partner_tracks`.

Where each figure goes:

{FIGLIST}

Also here: `README.md` and `index.html`, the same text as a static Hugging Face Space, the fallback.
"""
(outdir / "START_HERE.md").write_text(START)
print("written", sorted(p.name for p in outdir.iterdir()))
