"""B-2026-12-13-117: (나) 세 실행(b5_inj25·25b·25c)의 W1·W2 행 전체 필드 대조, 25 표본의 케이스 context 키, opcodes 없는 기준 행.
사용(evaluation/baselines/harness 에서): ../../../.venv/Scripts/python.exe ../../reviews/runlogs/B-2026-12-13-117/cross_runs.py"""
import json, os, collections
def load(n): return {(r['case_id'], r['tool']): r for r in map(json.loads, open(f'results/inject/{n}.jsonl', encoding='utf-8'))}
A, B, Cc = load('b5_inj25'), load('b5_inj25b'), load('b5_inj25c')
def flat(d, p=''):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from flat(v, f'{p}.{k}' if p else k)
    else:
        yield p, json.dumps(d, ensure_ascii=False, sort_keys=True)
SKIP = ('harness_version', 'sec')          # 판 표지와 시간은 실행마다 다르다
for x, y, nx, ny in ((A, B, '25', '25b'), (B, Cc, '25b', '25c')):
    c = collections.Counter()
    for k in x:
        if k[1] == 'W3b':
            continue
        fx, fy = dict(flat(x[k])), dict(flat(y[k]))
        for p in set(fx) | set(fy):
            if p.split('.')[0] in SKIP:
                continue
            if fx.get(p) != fy.get(p):
                c[(k[1], p)] += 1
    print(nx, 'vs', ny, 'W1/W2 필드 차이(harness_version·sec 제외):', dict(c))
recs = {r['case_id']: r for r in map(json.loads, open('results/exec/b5_ga100c.jsonl', encoding='utf-8'))}
meta = json.load(open('results/inject/b5_inj25c.meta.json', encoding='utf-8'))
no_ops = [c for c, r in recs.items() if 'opcodes' not in r]
print('opcodes 없는 기준 행:', no_ops, '표본 안:', [c for c in no_ops if c in meta['chosen']])
ctx = collections.Counter()
for cid in meta['chosen']:
    tid = cid.split('::')[0]
    found = None
    for root, _, fs in os.walk(os.path.join('../../Dataset/cases_b', tid)):
        for f in fs:
            if f.endswith('.json'):
                d = json.load(open(os.path.join(root, f), encoding='utf-8'))
                for c in (d if isinstance(d, list) else d.get('cases', [d])):
                    if isinstance(c, dict) and c.get('case_id') == cid:
                        found = c
    assert found is not None, cid
    ctx.update((found.get('context') or {}).keys())
    ops = set().union(*[set(v) for v in recs[cid]['opcodes'].values()])
    if ops & {'PREVRANDAO', 'DIFFICULTY'}:
        print('prevrandao 읽음:', cid)
print('25 표본 케이스 context 키:', dict(ctx), '합', sum(ctx.values()))
