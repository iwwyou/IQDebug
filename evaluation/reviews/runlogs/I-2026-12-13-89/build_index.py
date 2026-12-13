"""선정 2,653 함수 색인: definition_id → (단위 id, 계약, 함수 이름, sig, 파일럿 여부). 읽기만 한다."""
import json, glob, os, sys, re, hashlib
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")   # build_deps.tid_of 와 같음
def tid_of(rel):
    stem = _SAFE.sub("_", os.path.splitext(os.path.basename(rel))[0])[:40]
    return "%s_%s" % (stem, hashlib.sha1(rel.encode("utf-8")).hexdigest()[:8])
ROOT = sys.argv[1]
D = os.path.join(ROOT, 'evaluation', 'Dataset')
t = json.load(open(os.path.join(D, 'target_functions.json'), encoding='utf-8'))
sel = {}
for f in t['files']:
    for fn in f.get('functions', []):
        if fn.get('selected'):
            sel[fn['definition_id']] = {'contract': fn['contract'], 'name': fn['name'], 'sig': fn['sig'], 'target': f['target'], 'units': set()}
pilot = {x['definition_id'] for x in json.load(open(os.path.join(D, 'pilot_sample.json'), encoding='utf-8'))['functions']}
for sub in ('cases', 'cases_v2', 'cases_b'):
    for p in glob.glob(os.path.join(D, sub, '*', '*.json')):
        try: c = json.load(open(p, encoding='utf-8'))
        except Exception: continue
        did = c.get('definition_id'); cid = c.get('case_id', '')
        if did in sel and '::' in cid:
            sel[did]['units'].add(cid.split('::')[0])
bad = [k for k, v in sel.items() if v['units'] and v['units'] != {tid_of(v['target'])}]
print('unit mismatch', len(bad))
out = {k: dict(v, units=sorted(v['units']), unit=tid_of(v['target']), pilot=k in pilot) for k, v in sel.items()}
json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(out), sum(v['pilot'] for v in out.values()), sum(1 for v in out.values() if not v['units']))
