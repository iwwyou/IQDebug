"""B-2026-12-15-82 전체 실험 첫 단계 — 2,653 정의 목록과 타깃 묶음(chunk) 만들기 + 자체 점검(엔진 없음).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-82/make_full_chunks.py
- 모집단 = Dataset/target_functions.json 의 selected 함수, 파일에 적힌 순서 그대로.
- 묶음 = 같은 타깃의 함수를 나누지 않고 앞에서부터 담아 CHUNK 이상이 되면 닫는다. 중간에 끊기면 안 끝난 묶음만 다시 돈다.
- 출력: evaluation/baselines/full/{full_v1.defs.txt, chunks.json, cNN.defs.txt, cNN.sample.json}. 이미 있으면 멈춘다.
- 점검: 2,653·중복 0·415 타깃, 모집단 = sweep_defs_v1 ∪ confirm_v1(봉인 파일은 집합 비교에만 쓴다), 묶음 합침 = 모집단(순서까지), 타깃이 두 묶음에 걸침 0.
- 화면 출력은 개수·해시뿐이다(정의 id 없음, 봉인 파일의 내용·어느 함수가 확인 묶음인지는 쓰지 않는다).
"""
import collections, hashlib, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[4]
B = ROOT / "evaluation" / "baselines"
OUT = B / "full"
CHUNK = 150
sha = lambda b: hashlib.sha256(b).hexdigest()
tf_b = (ROOT / "evaluation/Dataset/target_functions.json").read_bytes()
tf = json.loads(tf_b)
ids = [fn["definition_id"] for fl in tf["files"] for fn in (fl.get("functions") or []) if fn.get("selected")]
tgt = lambda d: d.split("|")[1]
if OUT.exists():
    sys.exit(f"{OUT} 가 이미 있다")
groups = collections.OrderedDict()
for d in ids:
    groups.setdefault(tgt(d), []).append(d)
chunks, cur = [], []
for g in groups.values():
    cur += g
    if len(cur) >= CHUNK:
        chunks.append(cur); cur = []
if cur:
    chunks.append(cur)
errs = []
flat = [d for c in chunks for d in c]
rd = lambda p: [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
sweep = set(rd(B / "sealed/sweep_defs_v1.txt"))
conf = set(json.loads((B / "sealed/confirm_v1.json").read_text(encoding="utf-8"))["functions"])
span = collections.Counter(t for c in chunks for t in {tgt(d) for d in c})
chk = {"n": len(ids), "dup": len(ids) - len(set(ids)), "targets": len(groups), "chunks": len(chunks),
       "chunk_sizes": [len(c) for c in chunks], "chunk_targets": [len({tgt(d) for d in c}) for c in chunks],
       "max_functions_per_target": max(map(len, groups.values())),
       "flat_same_as_population_set": set(flat) == set(ids) and len(flat) == len(ids),
       "targets_in_two_chunks": sum(1 for v in span.values() if v > 1),
       "population_equals_sweep_plus_confirm": set(ids) == (sweep | conf) and not (sweep & conf)}
if chk["n"] != 2653 or chk["dup"] or chk["targets"] != 415 or not chk["flat_same_as_population_set"] \
        or chk["targets_in_two_chunks"] or not chk["population_equals_sweep_plus_confirm"]:
    errs.append("개수·중복·타깃·묶음·모집단 점검 실패")
OUT.mkdir()
def put(name, body):
    (OUT / name).write_bytes(body)
    return sha(body)
files = {"full_v1.defs.txt": put("full_v1.defs.txt", ("\n".join(flat) + "\n").encode())}
info = []
for i, c in enumerate(chunks, 1):
    n = f"c{i:02d}"
    info.append({"name": n, "n": len(c), "defs_sha256": put(f"{n}.defs.txt", ("\n".join(c) + "\n").encode()),
                 "sample_sha256": put(f"{n}.sample.json", json.dumps({"name": f"full_v1_{n}", "functions": c}, ensure_ascii=False, indent=1).encode())})
files["chunks.json"] = put("chunks.json", json.dumps({"target_functions_sha256": sha(tf_b), "chunk_min": CHUNK, "chunks": info}, ensure_ascii=False, indent=1).encode())
chk.update({"target_functions_sha256": sha(tf_b)[:12], "files": files, "errors": errs})
print(json.dumps(chk, ensure_ascii=False, indent=1))
sys.exit(1 if errs else 0)
