"""구현 세션 기록에서 데이터셋 함수 언급을 뽑아 색인(index.json)과 맞춘다. 읽기만 한다(엔진·생성기 실행 없음).
출력: mentions.json = [{src, line, kind, key, defs}]
kind: unit_sig(단위::계약.sig → 정확), unit(단위만), pair(계약.함수 이름 — 정의가 여럿일 수 있음)."""
import json, os, re, sys, glob
ROOT, R = sys.argv[1], sys.argv[2]
idx = json.load(open(os.path.join(R, 'index.json'), encoding='utf-8'))
units = {}
pairs = {}
for d, v in idx.items():
    units.setdefault(v['unit'], []).append(d)
    pairs.setdefault((v['contract'], v['name']), []).append(d)
SRC = ['evaluation/reviews/LOG_impl.md', 'evaluation/KNOWN_ISSUES.md', 'evaluation/DECISIONS.md']
SRC += sorted(glob.glob('temp/*.py')) + sorted(glob.glob('temp/f0_tools/*.py'))
SRC += sorted(p.replace(os.sep, '/') for p in glob.glob('evaluation/reviews/runlogs/I-*/**/*.py', recursive=True))
SRC += sorted(p.replace(os.sep, '/') for p in glob.glob('evaluation/reviews/runlogs/I-*/**/*.md', recursive=True))
SRC += sorted(p.replace(os.sep, '/') for p in glob.glob('evaluation/*.md')) + sorted(p.replace(os.sep, '/') for p in glob.glob('evaluation/Dataset/*.md'))
CODE = ['engine_api.py'] + [p.replace(os.sep, '/') for d in ('Interpreter', 'Analyzer', 'Domain', 'Utils', 'evaluation/Dataset') for p in glob.glob(d + '/**/*.py', recursive=True)]
SRC += sorted(CODE)
SRC = sorted(set(s for s in SRC if 'I-2026-12-13-89' not in s and '/deps/' not in s and '/norm_sources/' not in s and '/cases' not in s))
UNIT = re.compile(r'([A-Za-z0-9._-]+_[0-9a-f]{8})(?:::([A-Za-z0-9_$]+)\.([A-Za-z0-9_$]+)(\([^)#\s]*\))?)?')
PAIR = re.compile(r'(?<![A-Za-z0-9_$])([A-Za-z_$][A-Za-z0-9_$]*)\.([A-Za-z_$][A-Za-z0-9_$]*)(?![A-Za-z0-9_$])')
out = []
for s in SRC:
    try: lines = open(os.path.join(ROOT, s), encoding='utf-8', errors='replace').read().splitlines()
    except Exception: continue
    for i, ln in enumerate(lines, 1):
        for m in UNIT.finditer(ln):
            u = m.group(1)
            if u not in units: continue
            if m.group(2):
                ds = [d for d in units[u] if idx[d]['contract'] == m.group(2) and idx[d]['name'] == m.group(3)
                      and (not m.group(4) or idx[d]['sig'] == m.group(3) + m.group(4))]
                out.append({'src': s, 'line': i, 'kind': 'unit_sig', 'key': m.group(0), 'defs': ds})
            else:
                out.append({'src': s, 'line': i, 'kind': 'unit', 'key': u, 'defs': units[u]})
        for m in PAIR.finditer(ln):
            k = (m.group(1), m.group(2))
            if k in pairs:
                out.append({'src': s, 'line': i, 'kind': 'pair', 'key': '%s.%s' % k, 'defs': pairs[k]})
json.dump(out, open(os.path.join(R, 'mentions.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
from collections import Counter
print(len(SRC), len(out), Counter(o['kind'] for o in out))
np = lambda ds: [d for d in ds if not idx[d]['pilot']]
print('pair keys', len({o['key'] for o in out if o['kind']=='pair'}),
      'nonpilot pair keys', len({o['key'] for o in out if o['kind']=='pair' and np(o['defs'])}))
