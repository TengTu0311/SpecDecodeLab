import json
import unittest

import analyze


class PairingTests(unittest.TestCase):
    def test_repeated_key_rejected(self):
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            analyze.index([{'id': 'a'}, {'id': 'a'}], 'id')

    def test_first_token_fork_included(self):
        seq = dict(first_divergence='0', exact_match='False', length_baseline='2', length_spec='3')
        step = dict(position='0', first_divergence='1')
        analyze.check_prefix(seq, [step])
        with self.assertRaisesRegex(ValueError, 'unshared'):
            analyze.check_prefix(seq, [step, dict(position='1', first_divergence='0')])

    def test_missing_context_rejected(self):
        seq = dict(first_divergence='-1', exact_match='True', length_baseline='2', length_spec='2')
        with self.assertRaisesRegex(ValueError, 'misaligned'):
            analyze.check_prefix(seq, [dict(position='0', first_divergence='0')] * 2)

    def test_invalid_choice_rejected(self):
        fork = json.loads((analyze.DATA / 'forks.json').read_text())[0]
        fork['on']['choice'] = -1
        with self.assertRaisesRegex(ValueError, 'candidate mismatch'):
            analyze.check_fork(fork, {})

    def test_ratio_of_medians_not_median_ratio(self):
        rows = [dict(v2_off='1', v2_on='1', seconds_v2_off=a, seconds_v2_on=b)
                for a, b in [(1, 10), (6, 1), (8, 4)]]
        stats = analyze.task_metrics(rows)
        self.assertEqual(stats['speedup'], 1.5)
        self.assertEqual(stats['p'], 1)


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = analyze.report()

    def test_first_forks(self):
        t = self.results['tokens']
        self.assertEqual((t['pairs'], t['exact'], t['capped'], t['repeats']), (30, 13, 11, 10))
        self.assertEqual((t['positions'], t['forks'], t['identical_sets_at_fork']), (7729, 17, 13))
        self.assertEqual(t['median_margin_fork_match'], [0.125, 10.3125])
        self.assertEqual(round(100*t['overlap'], 2), 95.56)

    def test_rank_swap(self):
        forks = json.loads((analyze.DATA / 'forks.json').read_text())
        x = next(r for r in forks if r['id'] == 'humaneval-HumanEval/4')
        self.assertEqual(x['position'], 89)
        self.assertEqual(x['off']['top5'].keys(), x['on']['top5'].keys())
        for key, first, second in [('off', 11, 316), ('on', 316, 11)]:
            scores = x[key]['top5']
            self.assertEqual(x[key]['choice'], first)
            self.assertEqual(sorted(scores, key=scores.get, reverse=True)[:2], [str(first), str(second)])

    def test_task_flips(self):
        tasks = self.results['tasks']
        self.assertEqual(self.results['v1_gsm8k_acceptance'], 1.0)
        self.assertEqual(tasks['GSM8K']['correct'][0], 0)
        for name, expected in [('GSM8K', (2, 3, 1.0, 2.44)), ('HumanEval', (11, 20, .151, 3.61)),
                               ('MATH-500', (19, 11, .201, 2.84))]:
            s = tasks[name]
            self.assertEqual((s['lost'], s['gained'], round(s['p'], 3), round(s['speedup'], 2)), expected)

    def test_runner_comparison_excludes_graph(self):
        values = self.results['v2_vs_v1_throughput_pct'].values()
        self.assertEqual((len(values), sum(x < 0 for x in values)), (16, 11))
        self.assertEqual((round(min(values), 1), round(max(values), 1)), (-20.1, 24.8))
