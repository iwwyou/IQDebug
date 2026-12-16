"""B-2026-12-15-65 라이브러리 함수 감싸개 길 합치기 — 고친 뒤 오프라인 대조(anvil·forge·solc·엔진 실행 없음, 이미 있는 산출물만 읽는다).
1) 하네스 작업 폴더의 빌드 산출물(work/*/exec_v2/*/out/build-info/*.json) 전부에서, 구현된 모든 함수(인터페이스 제외)에 대해
   harness_for 를 고치기 전(before/case_v2.py)·뒤(harness/case_v2.py)로 돌려 (하네스 소스, storage 참조) 를 비교한다.
   바뀐 함수가 모두 "라이브러리 public/external, storage 참조 없음" 인지 본다.
2) 확인 실행 후보(ConfiguratorLogic 4·FraxBond_NFT_Library.uint2str·MagnitudesAndPowers.magnitude)가 확인 묶음 제외 목록
   (sealed/exclude_confirm.txt)에 들었는지 본다 — confirm_v1.json 은 열지 않는다. 정의 id 는 출력하지 않는다(들었는지만).
사용(저장소 뿌리): .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-65/check_unify.py
"""
import collections
import glob
import importlib.util
import json
import os
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
EV = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
HARN = os.path.join(EV, "baselines", "harness")
sys.path.insert(0, HARN)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


new = load(os.path.join(HARN, "case_v2.py"), "case_new")
old = load(os.path.join(HERE, "before", "case_v2.py"), "case_old")


def run(m, *a):
    try:
        h, s = m.harness_for(*a)
        return ("ok", h, tuple(sorted(s.items())))
    except Exception as e:                                   # Stage 등 — 이름과 인자만 비교
        return ("exc", type(e).__name__, str(e.args))


print("== 1) 빌드 산출물")
cnt = collections.Counter()
changed = collections.Counter()
bad = []
for bi in sorted(glob.glob(os.path.join(HARN, "work", "*", "exec_v2", "*", "out", "build-info", "*.json"))):
    cnt["build_info"] += 1
    d = json.load(open(bi, encoding="utf-8"))
    solc = d.get("solcVersion") or "0.8.0"
    out = d.get("output", d)
    by_id = {}
    for src in out.get("sources", {}).values():
        for n in (src.get("ast") or {}).get("nodes", []):
            if n.get("nodeType") == "ContractDefinition":
                by_id[n["id"]] = n
    idx = types.SimpleNamespace(by_id=by_id)
    for c in by_id.values():
        if c.get("contractKind") == "interface":
            continue
        for fd in c.get("nodes", []):
            if fd.get("nodeType") != "FunctionDefinition" or fd.get("kind") != "function" or not fd.get("implemented"):
                continue
            cnt["functions"] += 1
            a = (idx, c, fd, solc, "X.sol", False)
            b, n = run(old, *a), run(new, *a)
            if b == n:
                cnt["same"] += 1
                continue
            cnt["diff"] += 1
            lib = c.get("contractKind") == "library"
            pub = fd.get("visibility") in ("public", "external")
            nosref = not any(old._is_storage_ref(p) for p in fd["parameters"]["parameters"])
            key = f"{c['name']}.{fd['name']}"
            changed[key] += 1
            if not (lib and pub and nosref and b[0] == "ok" and b[1] is None and n[0] == "ok" and "__exposed" in (n[1] or "")):
                bad.append((key, b[:2], str(n[:2])[:120]))
    del d, out, by_id
print(dict(cnt))
print("바뀐 함수(계약.함수: 산출물 수):", sorted(changed.items()))
print("기대 밖 변화:", bad)

print("== 2) 확인 실행 후보와 확인 묶음 제외 목록")
exc = [l.strip() for l in open(os.path.join(EV, "baselines", "sealed", "exclude_confirm.txt"), encoding="utf-8") if l.strip()]
WANT = [("ConfiguratorLogic", n) for n in ("initReserve", "updateAToken", "updateStableDebtToken", "updateVariableDebtToken")] + \
       [("FraxBond_NFT_Library", "uint2str"), ("MagnitudesAndPowers", "magnitude")]
NORM = os.path.join(EV, "Dataset", "norm_sources")
sys.path.insert(0, os.path.join(EV, "Dataset"))
import build_deps as BD  # noqa: E402
HEAD = re.compile(rb"function\s+([A-Za-z_$][\w$]*)\s*\(")


def fname_of(line):
    _, rel, cname, src = line.split("|")
    tid = BD.tid_of(rel)
    parts = rel.split("/")
    best = None
    for f in glob.glob(os.path.join(NORM, tid, "**", parts[-1]), recursive=True):
        fp = os.path.relpath(f, os.path.join(NORM, tid)).replace(os.sep, "/").split("/")
        k = 0
        while k < min(len(fp), len(parts)) and fp[-1 - k] == parts[-1 - k]:
            k += 1
        if best is None or k > best[0]:
            best = (k, f)
    if not best:
        return cname, None
    s, ln = (int(x) for x in src.split(":")[:2])
    m = HEAD.search(open(best[1], "rb").read()[s:s + ln])
    return cname, m.group(1).decode() if m else None


names = collections.Counter()
for l in exc:
    c, f = fname_of(l)
    if any(c == wc for wc, _ in WANT):
        names[(c, f)] += 1
for w in WANT:
    print(f"  {w[0]}.{w[1]}: 확인 묶음 제외 목록에 {'있음' if names.get(w) else '없음'}")
print(f"  (제외 목록 {len(exc)} 정의, 후보 계약 이름이 든 정의 {sum(names.values())})")
