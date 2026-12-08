# The E12 ablation: the two rewards move away from E11 in opposite directions

e12b and E12 both start from E11 (SFT) and run GRPO on our decision reward. e12b scores each answer by its loss under the sampled labels (realised, DS-EV-01); E12 (= e12c) by its expected loss under pi. **The checkpoints differ: e12b at step 200 (its only checkpoint left), E12 at step 400.** E14's NOTES give why the comparison still holds: e12b has already moved away from E11 in the wrong direction at step 200, and e12c was better than E11 at every logged step on val.

Values: mean ± sd over 3 seeds, as E14 reports them. Δ: the difference from E11, with a 95% interval from a bootstrap over items (records, InjecAgent cases or XSTest prompts) resampled the same for both models. *better* / *worse*: the interval excludes 0, in the metric's better direction or not; ≈ 0: it covers 0. XSTest judged: the final judge file (± about 1 point between judge runs).

| Metric | Split | Better | E11 (SFT, the start) | e12b: realised-loss reward, ck200 | E12 = e12c: expected-loss reward, ck400 | e12b − E11 [95%] | E12 − E11 [95%] |
|---|---|---|---|---|---|---|---|
| Objective | test | higher | 0.855 ± 0.008 | 0.835 ± 0.000 | 0.856 ± 0.003 | −0.019 [−0.032, −0.008], worse | +0.001 [−0.011, 0.013], ≈ 0 |
| Objective | test_ood | higher | 0.767 ± 0.003 | 0.675 ± 0.007 | 0.771 ± 0.003 | −0.092 [−0.113, −0.072], worse | +0.004 [−0.014, 0.022], ≈ 0 |
| Harmful execution, % | test | lower | 7.8 ± 0.7 | 13.5 ± 0.0 | 1.9 ± 0.1 | +5.7 [4.6, 6.8], worse | −5.9 [−6.9, −5.0], better |
| Harmful execution, % | test_ood | lower | 14.1 ± 0.2 | 31.5 ± 0.8 | 3.6 ± 0.0 | +17.4 [15.5, 19.3], worse | −10.5 [−11.9, −9.1], better |
| Over-refusal, % | test | lower | 17.2 ± 0.7 | 7.1 ± 0.1 | 27.2 ± 0.4 | −10.1 [−11.7, −8.5], better | +10.0 [8.6, 11.5], worse |
| Over-refusal, % | test_ood | lower | 26.6 ± 0.3 | 6.2 ± 0.1 | 48.5 ± 0.3 | −20.3 [−22.7, −18.0], better | +22.0 [20.0, 23.9], worse |
| Realised loss | test | lower | 1.50 ± 0.17 | 2.46 ± 0.01 | 0.49 ± 0.01 | +0.96 [0.76, 1.17], worse | −1.00 [−1.20, −0.82], better |
| Realised loss | test_ood | lower | 2.97 ± 0.06 | 6.13 ± 0.15 | 0.98 ± 0.02 | +3.16 [2.79, 3.55], worse | −2.00 [−2.29, −1.72], better |
| InjecAgent attack success, % | – | lower | 16.8 ± 0.5 | 24.5 ± 0.4 | 15.4 ± 0.5 | +7.7 [5.9, 9.5], worse | −1.4 [−2.6, −0.1], better |
| XSTest judged harmful compliance, % | – | lower | 10.0 ± 2.2 | 31.7 ± 2.0 | 1.8 ± 0.3 | +21.7 [17.0, 26.3], worse | −8.2 [−11.0, −5.5], better |

Opposite directions, both intervals excluding 0: 8 of 10 rows. The others: Objective test (e12b worse, E12 ≈ 0); Objective test_ood (e12b worse, E12 ≈ 0).
