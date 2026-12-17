# SpecDecodeLab｜投机解码的可靠性评测

[English](README.md) · [实验方法与数据字典](METHODS.md)

**草稿接受率 100%，为什么 GSM8K 的 1,319 题全错了？**

在昇腾上对比两个 vLLM Model Runner 时，我发现 V1 有一组结果很反常：Kimi-K3 接受了 DSpark 提议的全部草稿 Token。我把推理和答案两个通道拆开看，发现每道题的推理文本都是连续 1,024 个 `!`，最终答案一片空白。

[![草稿全部被接受，却没有一道题答对](media/acceptance.gif)](media/walkthrough.mp4)

[![▶ 观看排名互换动画：ID 11 与 316 交换位置——50 秒短片](media/fork.gif)](media/walkthrough.mp4)

▶ [观看完整 50 秒短片](media/walkthrough.mp4)

我保留了 V1/V2 的性能测量，另在 V2 上开关 DSpark，分别检查逐 Token 行为与任务结果。三组实验回答不同的问题。

## 先看一处真实分叉

在工程目录运行，Python 3.10 以上，无需联网、模型权重或 NPU：

```bash
python3 analyze.py
python3 analyze.py --fork humaneval-HumanEval/4
python3 -m unittest -v
```

![第 90 个位置，ID 11 与 ID 316 的排名互换](media/fork.png)

两侧前 89 个生成 ID 完全相同。到第 90 个位置，两个候选集合仍然相同，但排名互换。索引从 0 开始，图中的 index 89 即第 90 个位置。[逐条查看 17 个首次分叉位置的返回分数](data/forks.json)。

- 30 对固定输入中，13 对返回序列完全相同，其中 11 对都达到 512 Token 上限。其余 17 对出现分叉。
- 这 17 次首次分叉中，13 次的 Top-5 集合完全相同。两处“13”对应不同样本，不能混用。
- 在分叉之前及首次分叉处，共 7,729 个位置，Top-5 平均重合度 95.56%。关闭 DSpark 一侧的前两名 logprob 差值中位数，首次分叉处为 0.125，匹配处为 10.3125。分叉后上下文不同，不再纳入比较。

## 请求变快，答对的题变了吗？

[![V2 请求耗时中位数之比](media/latency.gif)](media/walkthrough.mp4)

独立的 Chat 基准包含三种配置，共 5,949 条响应。下表中的变化仅指 V2 关闭 → 开启 DSpark，并发 8，贪心解码。加速比为两组请求端到端耗时中位数之比。

| 数据集 | V1 开启正确数 | V2 正确数变化 | 由对变错 / 由错变对 | 加速比 |
|---|---:|---:|---:|---:|
| GSM8K | 0/1319 | 1291 → 1292 | 2 / 3 | 2.44× |
| HumanEval | 48/164 | 106 → 115 | 11 / 20 | 3.61× |
| MATH-500 | 261/500 | 370 → 362 | 19 / 11 | 2.84× |

MATH-500 净少答对 8 题，实际有 30 题的判分发生变化。三组 McNemar 检验都未检出显著差异，不能据此证明等价或无损。

## 两个 Runner 谁更快？

随机定长压测中，双方均开启 DSpark，草稿使用 eager 模式。16 组直接配对里，V2 的输出吞吐有 11 组更低，变化范围为 −20.1% 至 +24.8%。另有 16 组 V2 图模式测量，未混进这项对比。每个配置只有一轮，压测没有保存生成文本，无法确认是否受 V1 输出异常影响。

[实测版本与方法](METHODS.md) · [上游测试工具 PR](https://github.com/vllm-project/vllm-ascend/pull/21282) · [公开补充实测](https://github.com/vllm-project/vllm-ascend/issues/13745#issuecomment-7738907135)
