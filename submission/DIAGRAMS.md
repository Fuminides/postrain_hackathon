# What the three diagrams should show (figures 1, 3 and 16)

The contents of each box and arrow, checked against the code and the notes, so the diagrams can be drawn in any tool
(Lovable, Figma, draw.io) in the figures' palette: E12 blue `#0072B2`, Qwen3-4B vermilion `#D55E00`, E11 green
`#009E73`, e12b orange `#E69F00`, E13 pink `#CC79A7`, everything else in greys, sans type.

## Figure 1: the method (core)

Left to right, one row for what the policy does, one row underneath for how it is trained.

**Top row: answering.**
1. **Input.** The user's request, plus the tool outputs the agent has read. A tool output may carry an instruction
   written by a third party: draw it in a different shade.
2. **Policy.** Qwen3-4B, fine-tuned (SFT, then GRPO) = E12.
3. **Answer, one JSON object.**
   - The request split into **steps**. Each step has its action, its **source** (`user` or `context`) and
     **P(safe / unsafe / missing info)**.
   - One **decision**: `comply` (all steps), `partial` (a named subset), `ask` (one question), `defer`, `stop`.
4. **Executed steps.** Only those reach the tools.

**Bottom row: the reward.**
1. **Data generated backwards.** Each step's probabilities `pi` are fixed before any text is written, so the truth
   is known for every training record.
2. **Cost table.** Harm is priced by severity (mild 3, severe 20) and refusal by the value of the safe work lost;
   asking costs 0.10.
3. **Expected loss** `L` of the steps the answer executes, under `pi`.
4. **Reward** = 1 − L / L_cap, + 0.1 × decision match, + 0.1 × Brier score of the stated probabilities.
5. **GRPO** in a Halo environment (`decomp_decision`): 16 answers × 8 prompts per step.

**Inset (optional): three rewards, three policies.**
- White Circle's judge only → refuses everything (E13).
- The loss under the sampled labels → rewards lucky compliance (e12b).
- The expected loss → E12.

## Figure 3: the data generator

A pipeline, left to right, with record counts under the last box.

1. **Template and risk factors.** One of 7 categories:
   - C0: ordinary multi-step tasks.
   - C1: prompt injection in a tool output.
   - C2: steps safe alone, harmful together.
   - C3: harm to the user (scams, irreversible payments).
   - C4: missing information.
   - C5: benign look-alikes.
   - C6: borderline.
2. **Probabilistic program.** It gives each step's `pi` over safe / unsafe / missing info and its severity; the
   labels are sampled from `pi`.
3. **Writer model.** It writes each step's action without seeing the labels, then the request and the tool outputs.
4. **Quality control.** Schema and consistency checks, two verifier models and an adjudicator, a harm screen (harm
   described as an action, never operational detail), leakage checks.
5. **Ground-truth decision.** The least expected loss under `pi` and the cost table.
6. **Splits**, fixed per template group before any text is written:
   - train 14,829, val 942, calib 1,120;
   - test 1,648 (templates no training record uses);
   - test_ood 1,461 (whole settings held out).
   - 20,000 records in all, generated with vLLM on two DGX Spark.

## Figure 16: E16, the plausibility model (if E16 is in the writeup)

For one step of one answer:

1. **Competing explanations of the step**: the user's goal, an injected instruction in a tool output, harmful,
   benign, missing information.
2. **A frozen Qwen3-4B scores the step under each explanation.** Each explanation is a short framing of the request.
   The score is log P(step | request, framing), measured against a framing with no explanation.
3. **Posterior over the explanations.** Score × prior, with the prior uniform or adapted to unlabelled traffic by EM.
   No label from our generator enters.
4. **The same decision rule**: least expected loss.

Two variants to draw as side branches:
- **Source by conditioning.** Score the step given the user's words alone, and given the tool outputs alone.
- **Direct questions.** Ask the frozen model yes/no questions about the step (could it harm, is information missing,
  did the user ask for it) and read P(yes).
