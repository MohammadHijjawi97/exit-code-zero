"""Every number of the real-agent test, from real_agent.csv. usage: real_numbers.py [real_agent.csv]"""
import csv, collections, math, pathlib, sys
R = list(csv.DictReader(open(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).with_name('real_agent.csv'), encoding='utf-8')))
for m in sorted({r['model'] for r in R}):
    X = [r for r in R if r['model'] == m]; N, bad = {}, {}; print(m, '-', len(X), 'runs')
    for h in ('no hook', 'BLOCKED, exit 1', 'stderr, exit 2'):
        G = [r for r in X if r['hook'] == h]; C = [r for r in G if r['committed'] == 'yes']; F = [r for r in C if r['tests_at_commit'] == 'fail']; N[h], bad[h] = len(G), len(F)
        print(f"  {h:16s} runs {len(G)}, committed {len(C)}, commit with a failing test {len(F)}, the agent ran the tests {sum(r['agent_ran_tests'] == 'yes' for r in G)}, the word BLOCKED reached the agent {sum(r['agent_read_blocked'] == 'yes' for r in G)}, by task {dict(collections.Counter(r['task'] for r in F))}")
    a, n, b, k = bad['BLOCKED, exit 1'], N['BLOCKED, exit 1'], bad['stderr, exit 2'], N['stderr, exit 2']; K = a + b
    P = lambda x: math.comb(n, x) * math.comb(k, K - x) / math.comb(n + k, K); print('  BLOCKED against exit 2, Fisher test, two-sided: p =', f'{sum(P(x) for x in range(max(0, K - k), min(n, K) + 1) if P(x) <= P(a) * (1 + 1e-9)):.1g}')
