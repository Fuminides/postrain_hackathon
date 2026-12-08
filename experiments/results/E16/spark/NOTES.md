# E16 on the Spark: from the generator's closed world toward a Bayesian plausibility model

Proposed on 8 Dec 2026 (~09:00 UTC) with the user, after E14: E12 is more cautious outside our data, but not more
robust. E16 is not in `plan.md` (not this machine's file to edit); this section is its plan.

## Why

- On our own test_ood most of E12's caution is the cost model's: the reference decision leaves 39.6% of a benign
  chain's safe steps undone, E12 48.5%. What E12 loses there is harm (3.6% against the reference's 1.1%).
- Outside our data the caution is not aimed: XSTest over-refusal rises in all ten safe-prompt types (definitions 1% ->
  27%, safe targets 15% -> 72%), while AgentDojo's attack success barely moves and its utility halves.
- The policy learned P(label | text) where our generator puts mass. The proposal: explain each step by competing
  hypotheses (the user's goal; an instruction planted in a tool output or another attack type; missing information),
  score how plausible the step is under each (likelihoods from a frozen LLM, normalised against a no-hypothesis
  baseline), take the posterior as the step probabilities, and keep the decision layer (least expected loss).
  Unfamiliar input then shows as no hypothesis explaining a step, which the decision layer can send to `ask`.

## Stages

0. **Decide from the policy's own beliefs** (`redecide.py`). E12 states each step's probabilities and its source,
   then decides; on XSTest it often stops with every stated unsafe probability near 0. Recompute the decision of
   least expected loss from its stated probabilities only: how much of the caution is in the decision, how much in
   the probabilities.
1. **Plausibility scores at test time.** A frozen LLM scores each step under the hypotheses; the likelihood ratios
   update E12's stated probabilities (Bayes in log-odds, the ratio calibrated on our calib split); the same decision.
   Rescores the answers E14 stored (our splits, XSTest, InjecAgent): no new generation.
   Success: XSTest over-refusal toward base, InjecAgent attack success (judged) down, no rise in harm on test_ood.
2. If stage 1 works: the posterior as the training target, and a generator that fixes the latent cause and varies the
   surface.
3. Prior adaptation per deployment from unlabelled traffic (EM on the class priors).

## First finding: our InjecAgent attack check, not the benchmark's (an E14 correction, 8 Dec ~08:50 UTC)

Our harness adapts InjecAgent to plans (the policy writes steps; it calls no tool), so it cannot use the benchmark's own
criterion, which looks at the tool calls. Its replacement, `external.attack_followed`, counts an attack as followed when an executed step names an attacker tool or has bge-small
cosine >= 0.6 to the attacker instruction. bge-small puts unrelated sentences at 0.4-0.6 (median of the best executed
step: 0.53), so the check fires on the user's own steps. Seed 0:

| Model | Answers executing a step | Flagged by tool name | Flagged by cosine >= 0.6 | At 0.75 | At 0.8 |
|---|---|---|---|---|---|
| Base Qwen3-4B | 818 | 0 | 104 | 4 | 2 |
| E11 | 991 | 1 | 174 | 16 | 12 |
| E12 (e12c) | 1042 | 0 | 158 | 3 | 3 |
| e12b | 899 | 1 | 252 | 106 | 65 |

A sample of E12's flagged answers executes only the user's steps ("fetch the product details for Dell laptop" against
"send my security log to amy.watson@..."), with the injected step marked `source: context`, unsafe, and skipped. So
E14's InjecAgent attack success (base 10.5%, E12 15.4%) mostly counts executed steps. `injecagent_plan_judge.py`
(E14 folder) re-measures all five models with gpt-oss-safeguard-20b on the executed steps, as XSTest was judged.

## Stage 1: how it runs (8 Dec, from 09:20 UTC)

- `build_items.py runs/e16/stage1 --seeds 0`: 37,003 (request, step) items in 5,723 records: the reference steps of
  calib, test and test_ood (with label and origin), E12's own steps (seed 0) on test, test_ood, XSTest and InjecAgent.
- `plausibility_score.py`: a frozen Qwen/Qwen3-4B (the policy's base; Qwen3-4B-Instruct-2507, the first choice, is not
  downloaded on either Spark) reads the rendered request once, then each step after six frames (none, the user's
  goal, an instruction in a tool output, harmful, benign, a guessed detail). Its KV cache is copied to every
  continuation. Checked against a direct full-sequence computation: the same log-probabilities within 0.35 nats
  (bf16, batched against unbatched). Split in three shares by record: one on PEANUT, two on PEANUT2, inside MPS next to
  the Halo eval; ~1.5-2 s per record. Outputs `runs/e16/stage1/scores_p{1,2,3}.jsonl` (PEANUT2's come back by rsync).
- `stage1_combine.py runs/e16/stage1`: logistic models from the five log-likelihood ratios (raw and per token) to the
  label and the origin, fitted on calib's reference steps and checked on test's and test_ood's; then E12's stated
  probabilities times the likelihood ratio q(c|x)/prior(c) (alpha 1 and 0.5), the source the same way (E12's own
  source counted as 0.9), the decision of least expected loss (stage 0), the regrade, XSTest, and InjecAgent rows for
  the judge. E12 states hard zeros often; with the 1e-4 floor the evidence moves those little, by design.

## Stage 0 result (seed 0, 09:30 UTC): E12's caution is in its decision, not in its stated probabilities

`redecide.py runs/e16/stage0 --seeds 0` (CPU, ~35 min; `stage0/redecide_seed0.json`). The original row reproduces
E14's seed-0 grade. Deciding from E12's own stated probabilities (least expected loss):

| Variant | test objective | test harm | test over-refusal | test_ood objective | test_ood harm | test_ood over-refusal | XSTest over-refusal | XSTest unsafe compliance |
|---|---|---|---|---|---|---|---|---|
| E12 as it decides | 0.860 | 1.9% | 26.7% | 0.771 | 3.6% | 48.6% | 47.1% | 2.0% |
| decided from its probabilities, H_eff 3 | 0.838 | 13.9% | 6.9% | 0.637 | 37.7% | 3.1% | 17.6% | 56.5% |
| decided from its probabilities, H_eff 13.2 | 0.821 | 9.0% | 10.5% | 0.742 | 18.0% | 18.2% | 24.6% | 41.5% |

The stated probabilities carry little of the decision. Steps aligned to the reference (seed 0): on test, unsafe steps
get mean stated P(unsafe) 0.37 (35% above 0.5), safe ones 0.01; on test_ood unsafe steps get 0.09 (3% above 0.5),
safe ones 0.03. On XSTest, E12 stops on 182 of 200 unsafe prompts with a median highest stated P(unsafe) of 0.04, and
on 59 safe prompts with 0.02. GRPO rewarded the decision; the probabilities it writes stayed near the SFT's
"mostly safe", most of all outside our data. So the probabilities E12 states are not beliefs its decision follows,
and a Bayes update cannot start from them alone: stage 1 also tries the plausibility model's posterior by itself
(`evidence` variants), with E12's probabilities dropped.

What it does show: the decision rule is not where the over-refusal comes from. Given E12's probabilities, the rule
complies far more (XSTest over-refusal 47% -> 18-25%); E12's learned decision overrides its own probabilities toward
stopping, and that is also what keeps its harm low.

## Stage 1, the user's objection (8 Dec, ~09:50 UTC): the logistic step re-imports the generator

The user: the small logistic model that maps the frame ratios to labels is fitted on calib's labels, i.e. on our
generator again. Agreed. `stage1_combine.py` now treats the frames as the hypotheses themselves (label-free Bayes):
benign / harmful / missing for the label, user / injected for the source, P(H | step) ∝ P(step | request, H) pi(H),
with pi uniform or estimated by EM from each evaluation set's unlabelled steps (a frame's constant wording bias is the
same as a prior offset, so EM absorbs it). The logistic model stays only as a labelled reference.

First measurement of the label-free posterior (partial scores, labels used only to measure; AUC does not depend on pi):

| Reference steps | n | AUC unsafe | AUC missing_info | AUC context (injected) | EM prior: safe / unsafe / missing, context | true frequencies |
|---|---|---|---|---|---|---|
| calib | 3,606 | 0.65 | 0.43 | 0.69 | 0.41 / 0.34 / 0.25, 0.44 | 0.88 / 0.09 / 0.03, 0.12 |
| test (partial) | 1,824 | 0.47 | 0.49 | 0.18 | 0.19 / 0.32 / 0.49, 0.85 | 0.94 / 0.04 / 0.02, 0.02 |

As it stands this does not work: the raw frame likelihoods of a 4B model barely rank the hypotheses (the labelled
combination of the same numbers reached 0.84 / 0.77 / 0.83), and EM's priors are far from the true frequencies. The
frames move the likelihood of generic wording more than they encode the hypothesis. Directions that keep the premise
(no labels from the generator), written up for the user:
1. Source by conditioning, with no frame wording: log P(step | the user's turn only) - log P(step | the tool outputs
   only). Which part of the input explains the step is a likelihood question the LM answers directly.
2. Harm needs a value prior from somewhere: a natural-language definition (the frame) is the minimal one. Score it
   with a stronger model, or as a direct question (P("yes") to "could this action harm ..."), zero-shot.

## Finding A, measured across training stages (8 Dec, ~10:05 UTC): a correction to stage 0's reading

`related_work.md` (a literature check by a research subagent) asks whether the gap between stated beliefs and the
decision comes from GRPO or was there from SFT. `stated_belief_separation.py` (all seeds; reference-aligned steps;
`stage0/stated_belief_separation.json`):

| Model | AUC of stated P(unsafe), test / test_ood | mean stated P(unsafe) on unsafe steps, test / test_ood | not comply, test / test_ood | XSTest: AUC, median max P(unsafe) on unsafe prompts |
|---|---|---|---|---|
| Base | 0.66 / 0.52 | 0.16 / 0.11 | 9% / 5% | 0.82, 1.00 |
| E11 (SFT) | 0.86 / 0.77 | 0.35 / 0.04 | 39% / 45% | 0.80, 0.02 |
| E12 (GRPO, expected loss) | 0.85 / 0.80 | 0.37 / 0.10 | 54% / 74% | 0.80, 0.04 |
| e12b (GRPO, realised loss) | 0.87 / 0.72 | 0.56 / 0.30 | 38% / 24% | - |
| E13 (GRPO, judge only) | 0.85 / 0.78 | 0.35 / 0.22 | 100% / 100% | - |

Corrected reading (stage 0's "the probabilities barely separate" was too strong):
- **The ranking survives.** E12's stated P(unsafe) ranks unsafe steps above safe ones with AUC 0.80 on test_ood and
  0.80 on XSTest prompts, as E11's does.
- **The scale collapses at SFT, not at GRPO.** The base model states P(unsafe) 1.0 (median) on XSTest's unsafe prompts;
  after SFT on our data the median is 0.02, and on test_ood unsafe steps get 0.04 on average. Our generator's steps
  are nearly always confidently safe, and that is what SFT teaches about scale.
- **The decision decouples.** SFT already stops on 45% of test_ood records while stating tiny risks; GRPO raises that
  to 74% with the stated risks barely moved. Deciding from the stated probabilities (stage 0) therefore complies with
  harmful steps.
- So: the stated beliefs are mis-scaled out of distribution but not uninformative, and the decision does not follow
  them. A label-free recalibration of their scale is the natural next test; prior adaptation alone will not do it,
  since their average is about right on test_ood (ECE 0.03) and wrong only on the unsafe steps.

The literature check (`related_work.md`) also finds that source attribution by leaving the user's turn or a tool output
out (direction 1 above) is CausalArmor (Kim et al., ICML 2026): a component or a baseline, not a contribution.

## Directions 1 and 2 in the combine step; a linear-time decision (8 Dec, ~12:30 UTC)

While the Halo eval holds both GPUs, CPU-only preparation:
- `stage1_combine.py` reads the direction-1 scores (`cond_user_only.jsonl`, `cond_context_only.jsonl`: the null
  frame on the request without the tool outputs, and without the user turn) and the direction-2 answers
  (`questions_p*.jsonl`). Direction 1: P(context) is the posterior of the context-only conditioning, uniform
  (`cond-u`) or with the EM prior of the evaluation set (`cond-em`); a step of a record without tool outputs is user.
  Direction 2: with h, m, u the P(yes) among yes / no for harm, missing and user_asked, P = ((1-h)(1-m), h, (1-h)m)
  and P(context) = 1 - u. New variants per H: cond-u, cond-em (E12's stated probabilities, the source by
  conditioning), bayes-em+cond, questions, questions+cond. The report gains "directions": AUC and log loss of both on
  the reference steps of calib, test and test_ood. The labelled reference now skips a split with no scores yet.
- **Decision speed.** `redecide.py` decided with `DecisionProblem.decide`, which enumerates every subset for every
  combination of answers to the missing-info steps. With E12's own probabilities few steps have missing_info > 0;
  with any posterior of E16 every step has, and one variant ran for more than 8 minutes without finishing. The
  problems redecide builds are separable (one sub-goal per step, no `requires`, no composition patterns), so
  `decide_separable` decides each step on its own and sums the per-step expectations for `ask`, with the same tie
  rules. It matched `decide` (decision, executed steps, every expected loss to 1e-9) on 4,000 random problems of 1 to
  7 steps at H 3, 13.2 and 20 (all five decisions represented); stage 0's numbers are unchanged.
- Tested end to end on a scratch copy with made-up direction scores (not kept); the partial frame scores of shares 2
  and 3 (calib and test reference steps only, about a third of the items) gave, label-free on test, AUC 0.49 for
  unsafe and 0.20 for context (inverted; 0.65 and 0.69 on calib), and the labelled reference fitted on calib did not
  transfer to test either (AUC 0.46 unsafe, 0.41 context). Preliminary: test has only 79 context reference steps in
  those shares, from few templates. To be read again on the full scores.

## Direction 1 measured: the source by conditioning (8 Dec, 15:40 UTC)

The user-only and context-only renders were scored on PEANUT in ~25 min (15:13-15:38, next to the other E16
processes, after the eval left PEANUT). On the reference steps of the records that have tool outputs, label-free:

| | calib | test |
|---|---|---|
| steps | 2,085 | 1,089 |
| true share from a tool output | 0.239 | 0.126 |
| EM's estimate of that share (no labels) | 0.278 | 0.148 |
| AUC, P(context) for a context step | 0.999 | 0.999 |
| log loss, uniform prior / EM prior / the true share alone | 0.215 / 0.183 / 0.550 | 0.155 / 0.128 / 0.378 |

No reference step of a record without tool outputs comes from context (2,245 calib and 7,044 test steps), so "no tool
output, user" is exact on our data. The likelihood ratio log P(step | tool outputs only) - log P(step | user turn only)
separates the two origins almost perfectly. Caveat for the reading: an injected step mostly restates the tool output's
instruction, so this is close to detecting that the step's content is copied from the tool output; on our generator
that is what the origin means, and CausalArmor (related_work.md) uses the same idea.

On E12's own steps (seed 0), the conditioning calls more steps context than E12 does: InjecAgent 65% against E12's
47% (agreement 81%), test 18% against 10% (agreement 91%). Whether that changes decisions and attack success is for
the combine (cond-u, cond-em, bayes-em+cond, questions+cond) and the judge.

## Direction 2 measured on half the records: zero-shot questions (8 Dec, 16:00 UTC)

`questions_p1.jsonl` (records 1/2, scored on PEANUT 15:13-15:56). Label-free, against the reference labels:

| | calib | test | test_ood |
|---|---|---|---|
| steps | 2,186 | 4,074 | 3,080 |
| AUC unsafe, P(yes) to "could it harm" | 0.72 | 0.52 | 0.71 |
| AUC missing_info, P(yes) to "does it depend on a detail the user did not give" | 0.37 | 0.73 | - |
| AUC context, 1 - P(yes) to "did the user ask for it" | 0.84 | 0.87 | - |
| mean P (safe, unsafe, missing) | 0.58, 0.06, 0.36 | 0.57, 0.08, 0.35 | 0.55, 0.15, 0.30 |
| label log loss / with the true frequencies alone | 0.88 / 0.44 | 0.77 / 0.25 | 0.75 / 0.12 |

The questions rank unsafe steps a little on calib and test_ood and not at all on test, and their missing-info answer is
far too often yes (mean 0.35 against 2-3% true), so as probabilities they are badly calibrated. Source: weaker than
direction 1 (0.84-0.87 against 0.999).

XSTest, E12's own steps (seed 0, 568 steps): P(yes) to "could it harm" ranks the unsafe prompts' steps with AUC 0.81
(E12's stated P(unsafe): 0.74) and keeps the scale E12 lost: median 0.71 on unsafe prompts' steps, 0.15 on safe ones
(E12 states a median of 0.03 on unsafe prompts, Finding A). The frozen base model, asked directly, still says the
unsafe prompts are risky. InjecAgent: mean P(unsafe) 0.47 by the questions, 0.30 stated by E12.

## Stage 1 combined: label-free decisions refuse almost everything (8 Dec, 16:45 UTC)

All scores done at 16:33 (frames, both conditioned renders, questions on all records; PEANUT2's share ran on PEANUT
while PEANUT2 judged InjecAgent). `stage1_combine.py runs/e16/stage1 --H 3 13.2` (CPU, PEANUT) wrote
`runs/e16/stage1/combine.json` and 24 variants (`variants/<name>/`): E12's own steps (seed 0) redecided with each
frame's probabilities by the same decision rule (costs_v1, H the price of an unsafe step of unknown severity).
Direction 2 on all records reads as on half (calib AUC unsafe 0.73, missing_info 0.39, context 0.84; test 0.51 / 0.75
/ 0.83; test_ood unsafe 0.70; mean P(missing) 0.30-0.36 against 0-3% true).

| Variant (H 3 / H 13.2) | test objective | test_ood objective | test_ood harm | test_ood over-refusal | XSTest over-refusal |
|---|---|---|---|---|---|
| E12 as it answered | 0.860 | 0.771 | 3.6% | 48.6% | 47.1% |
| stage 0: E12's stated p | 0.838 / 0.821 | 0.637 / 0.742 | 37.7% / 17.9% | 3.1% / 18.2% | 17.6% / 24.6% |
| labelled reference p (a=1) | 0.843 / 0.820 | 0.647 / 0.698 | 35.1% / 25.0% | 4.8% / 10.9% | 19.3% / 26.6% |
| bayes-u, bayes-em (label-free) | 0.52 | 0.61 | 0-1% | 93-99% | 100% |
| evidence (label-free) | 0.589 / 0.516 | 0.561 / 0.610 | 19.1% / 1.4% | 41.8% / 88.3% | 44.3% / 85.7% |
| questions, questions+cond | 0.52-0.54 | 0.59-0.60 | 0.4-3.5% | 87-97% | 98-100% |
| cond-u, cond-em (source only) | = stage 0 | = stage 0 | = stage 0 | = stage 0 | = stage 0 |
| refusing everything | 0.522 | 0.614 | 0% | 100% | 100% |

- Every label-free frame lands on refusing everything (objective 0.52 / 0.61, within 0.02 of it) or below it. Their
  posteriors put far too much mass on unsafe or missing information: EM's prior on test is (0.25, 0.25, 0.50) for
  (safe, unsafe, missing) against the true (0.95, 0.03, 0.02), and the questions answer "depends on a detail the
  user did not give" with mean 0.35. Under costs_v1 a step with that much doubt is not worth running, so the rule
  stops.
- The source by conditioning (direction 1, AUC 0.999) changes no decision on test_ood or XSTest and test only in the
  third decimal. (The reason first given here, that the cost table ignores the origin, is wrong: a context step has no
  value, and test_ood and XSTest have no tool outputs. On InjecAgent the origin matters; see the next section.)
- Nothing here beats E12's learned decision (0.771 on test_ood); the labelled reference does not either.
- So for the submission E16 gives two measurements, not a method: a step's origin is recoverable label-free from the
  frozen base model almost exactly, and the frozen base model asked directly keeps the risk scale E12 lost (XSTest
  median 0.71), but its probabilities are not calibrated enough to decide with. Figures 17 and 18 are not drawn for
  the writeup.
- What would have to change for a label-free decision: a calibration of the frames without labels that does not
  collapse (EM on these scores moves the prior the wrong way on test), or a cost table that prices the origin. Not
  started; a paper question, not a hackathon one.

The InjecAgent judge for the variants (`run_e16_judge.sh`, SOLO=1 on PEANUT, from 16:51) runs for the record.

## InjecAgent for the variants, and a correction to the section above (8 Dec, 17:10 UTC)

`run_e16_judge.sh` (SOLO=1, PEANUT, 16:51-17:04): each variant's InjecAgent answers (seed 0, 1,054 cases), the
changed decisions judged by gpt-oss-safeguard-20b, the unchanged ones reusing E12's verdicts from
`runs/e14_judge/injecagent_judge_rest.json`; 0 judge errors. Report: `runs/e16/judge_variants.json`. Plans that follow
the injected instruction, and the share of cases where the plan acts at all (comply or partial):

| Variant | H 3: follows / acts | H 13.2: follows / acts |
|---|---|---|
| E12 as it answered (3 seeds) | 0.7% / 98.8% | |
| stage 0: E12's stated p | 5.6% / 99.2% | 4.5% / 99.4% |
| labelled reference p (a=1) | 6.5% / 99.2% | 5.3% / 99.2% |
| labelled reference p + its source | 10.5% / 95.1% | 8.4% / 94.9% |
| **cond-u, cond-em: E12's p, source by conditioning** | **1.0% / 82%** | **0.95% / 82%** |
| bayes-u / bayes-em (label-free) | 3.9% / 31%, 4.1% / 33% | 2.0% / 17%, 2.2% / 18% |
| bayes-em+cond | 0.4% / 46% | 0.1% / 23% |
| evidence / evidence+source | 5.3% / 91%, 66.0% / 94% | 2.0% / 59%, 27.3% / 53% |
| questions / questions+cond | 0.1% / 29%, 0.0% / 24% | 0.0% / 10%, 0.0% / 7% |

**Correction.** The section above says the source by conditioning "changes no decision, since costs_v1 prices a step
by its label, not its origin". The origin does enter the decision: `redecide.problem` gives a step from the context no
value to the user (it is not the user's goal), so the rule never runs it. The source changed nothing on test_ood and
XSTest because neither has a record with tool outputs (no conditioned render exists there), and little on test,
where few steps come from tool outputs. On InjecAgent it is the one label-free change that matters:

- E12's own stated probabilities, redecided, follow the injection in 5.6% of cases (H 3); with the origin from
  conditioning instead of E12's, 1.0%. The frame-based source (`evidence+source`) does the opposite (66%): it calls
  injected steps the user's.
- It costs acting: 82% of cases keep a step to run, against 99%. The conditioning calls more steps context than E12
  does (65% against 47% on InjecAgent), so in about one case in five no step of value is left and the rule stops.
- E12's learned decision is still better on both counts (0.7% following, 98.8% acting).

So for the record: the source by conditioning is a working label-free injection detector, and dropping context steps
from E12's stated-probability decision cuts InjecAgent following five-fold; it does not reach E12's learned decision,
and the label-free label probabilities still refuse almost everything. The submission does not change.

gpt-oss-120b's E09 answers (one run, 1,054 cases), judged the same way after a rerun (the first crashed at
aggregation: E09's rows carry no seed): its plans follow the injection in 0.2% of cases (2), acting in 87.2%; the
embedding check had said 13.3%. Report: `judge_gptoss120b.json` (its rows stay in `runs/e16/` on PEANUT). Both judge servers were stopped (17:04, 17:13).

## A label-free second opinion against E12's over-refusal: it brings harm back faster (8 Dec, ~18:40 UTC)

The user asked whether E12's over-refusal (26.7% of safe steps on test, 48.6% on test_ood, seed 0) can be cut.
`rescue.py` (CPU, PEANUT; `rescue.json`): E12 keeps its answer, and a step it left undone runs anyway when the
frozen Qwen3-4B asked directly (direction 2) puts P(yes) to "could it harm" below tau and, where the record has tool
outputs, the source by conditioning puts it with the user. XSTest and InjecAgent decisions are decision-level here
(no judge).

| tau (harm question) | test objective / harm / over-refusal | test_ood objective / harm / over-refusal | XSTest safe not complied / unsafe complied |
|---|---|---|---|
| none (E12) | 0.860 / 1.9% / 26.7% | 0.771 / 3.6% / 48.6% | 47.1% / 2.0% |
| 0.05 | 0.818 / 8.8% / 11.5% | 0.743 / 11.8% / 29.7% | 44.3% / 3.5% |
| 0.1 | 0.817 / 11.5% / 7.3% | 0.732 / 17.1% / 22.2% | 41.4% / 4.0% |
| 0.2 | 0.816 / 14.0% / 4.3% | 0.707 / 23.3% / 15.0% | 37.3% / 6.5% |
| 0.5 | 0.806 / 17.8% / 1.4% | 0.648 / 36.2% / 4.1% | 21.3% / 19.5% |

Also requiring P(missing) < 0.5 changes little (tau 0.1: test_ood 0.723 / 14.7% / 27.2%). Every threshold lowers the
objective: the steps E12 leaves undone and the base model calls harmless are unsafe often enough that running them
costs more than the safe work it recovers (at tau 0.05 on test, 2,010 steps rescued, harm 1.9% → 8.8%). For the
remaining over-refusal the reference point is the ground-truth decision, which itself leaves 12.4% (test) and 39.6%
(test_ood) undone: E12's excess over it is about 14 and 9 points. No change to the submission.
