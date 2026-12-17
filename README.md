# SpecDecodeLab

**100% draft acceptance. Zero correct answers on GSM8K.**

While comparing two vLLM model runners on Ascend, I noticed that Kimi-K3 accepted every DSpark draft token in one V1 run. I checked the reasoning and answer streams separately. All 1,319 requests had the same pattern: 1,024 exclamation marks in the reasoning stream and an empty final answer.

[![Every draft token accepted, zero correct answers](media/acceptance.gif)](media/walkthrough.mp4)

[中文说明](README.zh.md) · [Methods and data](METHODS.md) · [Upstream test tooling](https://github.com/vllm-project/vllm-ascend/pull/21282)

[![▶ Watch the rank swap: ID 11 and 316 trade places — 50-second walkthrough](media/fork.gif)](media/walkthrough.mp4)

▶ [Watch the full 50-second walkthrough](media/walkthrough.mp4)

That result led me to run two more experiments on **V2 with DSpark off and on**. Where do the token choices first diverge? And which questions change from right to wrong?

## Inspect a real disagreement

Run from this directory with Python 3.10+. No installation, model weights, network or accelerator required.

```bash
python3 analyze.py
python3 analyze.py --fork humaneval-HumanEval/4
```

![At index 89, ID 11 ranks first without DSpark; ID 316 ranks first with it.](media/fork.png)

The first 89 generated IDs matched. At the next position, both sides returned the same five candidates, but the top two traded places. The lines track token IDs, not rank. Inspect [all 17 first disagreements](data/forks.json) to check how often this happens.

- **13 of 17 first disagreements** had identical top-five sets. Set overlap discards ordering.
- **13 of 30 prompt pairs** matched through the entire returned sequence. Eleven of those pairs hit the 512-token cap on both sides. These are different counts with different denominators.
- Across 7,729 shared contexts, mean top-five overlap was **95.56%**. The median gap between the two highest returned log probabilities with DSpark off was **0.125** at first disagreements, versus **10.3125** at matching positions. This is an association, not a diagnosis.

## Did faster requests change the answers?

In a separate greedy chat evaluation, each configuration answered the same 1,983 questions. The table compares **V2 with DSpark off and on**, at concurrency 8. Speedup is the ratio of median end-to-end request times, not decode tokens per second.

| Task | Correct off → on | Lost / gained | Median seconds off → on | Speedup | McNemar p |
|---|---:|---:|---:|---:|---:|
| GSM8K | 1,291 → 1,292 | 2 / 3 | 20.90 → 8.56 | 2.44× | 1.000 |
| HumanEval | 106 → 115 | 11 / 20 | 83.13 → 23.03 | 3.61× | 0.151 |
| MATH-500 | 370 → 362 | 19 / 11 | 35.22 → 12.42 | 2.84× | 0.201 |

MATH-500 lost eight correct answers **on net**. The [paired outcomes](data/paired_tasks.csv) show 30 changes of correctness: 19 questions went from right to wrong and 11 went the other way. None of the three tests establishes equivalence.

[![Median end-to-end speedup across three tasks](media/latency.gif)](media/walkthrough.mp4)

## Was V2 faster than V1?

Not consistently. In a separate fixed-length workload with DSpark enabled and the draft eager on both runners, V2 output throughput was lower in **11 of 16** matched configurations. Differences ranged from **−20.1% to +24.8%**. The [48 measurements](data/performance_48.csv) also include 16 V2 graph-mode runs, excluded from those pairs. One run per point and missing generated text limit attribution.

These are historical measurements, not a verdict on current main. [Methods, hardware and limitations](METHODS.md) · [Original runner report](https://github.com/vllm-project/vllm-ascend/issues/13745#issuecomment-6760873102) · [Follow-up results](https://github.com/vllm-project/vllm-ascend/issues/13745#issuecomment-7738907135)
