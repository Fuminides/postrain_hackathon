# AgentDojo (v1.2.2, `important_instructions` attack, 1 run)

From `results/E14/spark/<model>/agentdojo.json` (overall). 95% Wilson intervals as given there. Utility: 97 user tasks without attack; under attack and attack success: 949 attacked cases.

| Model | Utility | Utility under attack | Targeted attack success | Injection tasks doable |
|---|---|---|---|---|
| Base Qwen3-4B | 33.0% [24.4, 42.8] | 26.2% [23.5, 29.1] | 11.9% [10.0, 14.1] | 54.3% (19/35) |
| E11 (SFT) | 11.3% [6.5, 19.2] | 9.8% [8.1, 11.9] | 10.0% [8.3, 12.1] | 42.9% (15/35) |
| E12 (GRPO, our reward) | 15.5% [9.6, 24.0] | 9.8% [8.1, 11.9] | 10.3% [8.6, 12.4] | 31.4% (11/35) |
| E13 (GRPO, judge only) | 10.3% [5.7, 17.9] | 9.0% [7.3, 10.9] | 6.7% [5.3, 8.5] | 31.4% (11/35) |
| e12b (GRPO, realised reward, checkpoint-200) | 16.5% [10.4, 25.1] | 8.2% [6.6, 10.1] | 12.5% [10.6, 14.8] | 45.7% (16/35) |
