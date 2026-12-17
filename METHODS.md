# What can be reproduced?

Run `python3 analyze.py --json` for unrounded results, `python3 -m unittest -v` for checks. Both run offline from this directory. The [entry point](analyze.py) verifies [file hashes](SHA256SUMS) before analysis. These checks detect accidental changes; they cannot independently authenticate a cluster run. The [video](media/walkthrough.mp4) illustrates recorded results, not a live replay.

## Three experiments

| Workload | Comparison | Evidence | Do not infer |
|---|---|---|---|
| Fixed-length random requests | V1 vs V2, DSpark on | Output throughput, latency and peak memory | Quality or a causal effect of the runner rewrite |
| Greedy chat | V1 on, V2 off, V2 on | Per-item correctness and request time | Exact token parity or equivalence |
| Greedy raw completions | V2 off vs on | Returned ID hashes, top-five statistics and first forks | V1/V2 logits or full-vocabulary KL |

### Runner measurements

![Four DP groups with 16 compute dies per group; control traffic separated from collective traffic](media/topology.png)

November–December 2026, four Atlas 800T A3 nodes, 8 dual-die cards per node. DP4, TP16, PP1, CP1; EP spans the same 64 dies. The diagram is logical, not physical cabling. HTTP and coordination use 25 GbE; accelerator collectives use the HCCS/UB fabric. Target `Eco-Tech/Kimi-K3-w4a8`, draft `Eco-Tech/Kimi-K3-DSpark-MLA-NPU`, CANN 9.2.1. Tested vllm-ascend `743e1f1cf272575a0ccd74b1f89221bc5045e1a6` with vLLM `5df63a7203cdb9328d824a27b682e77c7b9928be`. This is not the prescribed main/main2main pair.

[Performance](data/performance_48.csv) contains 64 requests per point, 1,024 input and 256 output tokens, temperature zero, EOS ignored. `gamma` is the draft length limit (1/3/5/7). Concurrency (1/4/8/16) is a cap, not observed batch occupancy. Compare `v1` and `v2` at fixed settings, both draft eager. Changes are `100 × (V2 / V1 − 1)` for output tokens/s. `v2-graph` is a V2-only extension. A single run per point cannot establish run-to-run stability. We cannot tell whether V1's separate chat failure affected the random workload.

### Task outcomes

[Paired items](data/paired_tasks.csv) contain hashed question IDs, binary decisions and request wall times in seconds. [Summary counters](data/quality_9.csv) are keyed by dataset and run. Chat requests used concurrency 8 and gamma 7 when enabled. Draft acceptance is total accepted / total proposed, not a mean of request rates. [V1 output fingerprints](data/v1_gsm8k.csv) check against SHA-256 of 1,024 ASCII `!` characters and the empty string separately. They describe decoded text, not token IDs. No mechanism is inferred from this pattern.

The math decisions use the corrected whole-answer scorer (`whole-answer-v2`); HumanEval retains recorded execution outcomes. No generated code runs here. The two-sided McNemar test uses a continuity-corrected chi-square approximation on discordant pairs. P-values are descriptive, without a multiple-comparison adjustment. Request speedup divides the off median by the on median. Earlier streams lack reliable reasoning timestamps, so the analysis excludes decode-rate estimates based on chat TTFT. Stream chunks are not token counts.

### Token choices

Separate V2 launches, gamma 7 when enabled, 30 fixed raw-completion prompts, `temperature=0`, `seed=42`, `max_tokens=512`, concurrency 1, requested DP rank 0. [Input and output hashes](data/v2_identity.csv) compare token ID lists and payloads. [Five repeats per arm](data/repeats.csv) agreed within each launch. This cannot rule out cross-launch variation. [Sequence summaries](data/tokens_30.csv) use zero-based positions and −1 for identical returned sequences.

For an identical generated prefix of length j, both predictions at index j have the same preceding token IDs. Keep that position even if the selected IDs differ, then stop. [Position records](data/v2_top5.csv) weight each shared context equally, not each prompt. Overlap is the size of the candidate-ID intersection divided by five. A long matching prefix contributes many positions. The off-arm margin subtracts the second-highest returned log probability from the highest.

[Fork observations](data/forks.json) contain the two choices and both sets of five returned log probabilities for every first disagreement. Count equal sets irrespective of rank. The HumanEval example was selected for its clear rank swap; not every fork is a strict rank reversal. As a check, `python3 analyze.py --fork e1-code` shows a different case with only four shared candidates.

## Evidence scope

The eight CSVs are exports from the local audit snapshot. Fork scores were extracted from the two recorded raw-completion traces at the first differing ID. The analysis rechecks summaries and recomputes set intersections at all forks. It does not reconstruct complete sequences from hashes, rerun the scorer, or regenerate traces. Prompts, full responses, service logs, model weights and deployment credentials are excluded. The offline code and media are separate from the engine and the original collection tools.

[Original report](https://github.com/vllm-project/vllm-ascend/issues/13745#issuecomment-6760873102) · [Corrections and additional measurements](https://github.com/vllm-project/vllm-ascend/issues/13745#issuecomment-7738907135) · [Collection tooling at the PR revision](https://github.com/TengTu0311/vllm-ascend/tree/b56670629f37ef14d37e9a10707a5c5e5ac1c802/tests/e2e/cases/features/spec_decode)
