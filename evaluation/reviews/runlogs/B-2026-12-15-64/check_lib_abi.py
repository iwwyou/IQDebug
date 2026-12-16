"""B-2026-12-15-64 하네스 라이브러리 ABI 결함 — 고치기 전 오프라인 확인(anvil·forge·solc·엔진 실행 없음, 이미 있는 산출물만 읽는다).
1) 415 타깃의 하네스 빌드 산출물 work/<tid>/out-forge/**/<Name>.json 에서 라이브러리(배포 코드 머리 PUSH20 0…0 ADDRESS EQ = 호출 보호)를
   골라, methodIdentifiers 에 있는데 ABI JSON 의 function 에 없는 함수((이름, 파라미터 수))를 모은다.
2) 모집단 sealed/sweep_defs_v1.txt(2,503 정의)의 함수마다 정규화 소스(norm_sources) 조각으로 이름·가시성·상태 변경성을 읽어,
   (가) 라이브러리 public/external 함수 수, (나) 그중 1) 의 "ABI 에 없는" 함수 수, (다) (가) 중 view·pure 가 아닌 함수 수를 센다.
3) 지금까지 실행 기록(results/exec/*.jsonl)에서 H2 function_not_in_abi 행을 센다.
출력에 정의 id 는 없다(계약.함수 이름과 개수만).

사용(저장소 뿌리): .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-64/check_lib_abi.py
"""
import collections
import glob
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
EV = os.path.join(ROOT, "evaluation")
sys.path.insert(0, os.path.join(EV, "Dataset"))
import build_deps as BD  # noqa: E402  (tid_of·full·read_source 만 쓴다)

WORK = os.path.join(EV, "baselines", "harness", "work")
GUARD = "0x73" + "0" * 40 + "3014"


def nparams(sig):
    inner = sig[sig.index("(") + 1:sig.rindex(")")]
    if not inner:
        return 0
    depth, n = 0, 1
    for ch in inner:
        depth += ch == "("
        depth -= ch == ")"
        n += ch == "," and depth == 0
    return n


# 1) 라이브러리 ABI 밖 함수
missing = collections.defaultdict(set)      # (tid, 라이브러리 이름) → {(함수 이름, 파라미터 수)}
inabi = collections.defaultdict(set)
n_libs = 0
for art in glob.glob(os.path.join(WORK, "*", "out-forge", "*", "*.json")):
    tid = os.path.relpath(art, WORK).split(os.sep)[0]
    a = json.load(open(art, encoding="utf-8"))
    if not (a.get("deployedBytecode") or {}).get("object", "").startswith(GUARD):
        continue
    name = os.path.splitext(os.path.basename(art))[0]
    n_libs += 1
    have = {(x["name"], len(x["inputs"])) for x in a["abi"] if x.get("type") == "function"}
    inabi[(tid, name)] |= have
    for sig in a.get("methodIdentifiers") or {}:
        k = (sig[:sig.index("(")], nparams(sig))
        if k not in have:
            missing[(tid, name)].add(k)
print(f"== 1) 라이브러리 산출물 {n_libs}, ABI 밖 함수가 있는 라이브러리 {len(missing)}, ABI 밖 함수 {sum(map(len, missing.values()))}")

# 2) 모집단 — 정의 id 의 src 는 정규화 소스(Dataset/norm_sources/<tid>/…) 기준 바이트 위치다.
NORM = os.path.join(EV, "Dataset", "norm_sources")


def norm_bytes(tid, rel):
    """rel 과 끝 경로가 가장 길게 같은 norm_sources/<tid> 안 파일의 바이트."""
    parts = rel.split("/")
    best = None
    for f in glob.glob(os.path.join(NORM, tid, "**", parts[-1]), recursive=True):
        fp = os.path.relpath(f, os.path.join(NORM, tid)).replace(os.sep, "/").split("/")
        k = 0
        while k < min(len(fp), len(parts)) and fp[-1 - k] == parts[-1 - k]:
            k += 1
        if best is None or k > best[0]:
            best = (k, f)
    return open(best[1], "rb").read() if best else None


HEAD = re.compile(rb"function\s+([A-Za-z_$][\w$]*)\s*\(")
cnt = collections.Counter()
hit, nonview = [], []
for line in open(os.path.join(EV, "baselines", "sealed", "sweep_defs_v1.txt"), encoding="utf-8"):
    line = line.strip()
    if not line:
        continue
    _, rel, cname, src = line.split("|")
    tid = BD.tid_of(rel)
    if (tid, cname) not in inabi and (tid, cname) not in missing:
        continue                                            # 라이브러리 아님(또는 산출물 없음)
    s, ln = (int(x) for x in src.split(":")[:2])
    body = norm_bytes(tid, rel)
    if body is None:
        cnt["norm_source_not_found"] += 1
        continue
    frag = body[s:s + ln]
    m = HEAD.search(frag)
    if not m:
        cnt["lib_def_not_function"] += 1
        continue
    head = frag[:frag.find(b"{")] if b"{" in frag else frag
    fname = m.group(1).decode()
    vis = next((v for v in ("external", "public", "internal", "private") if re.search(rb"\b" + v.encode() + rb"\b", head)), "public")
    if vis not in ("public", "external"):
        cnt["lib_internal_private"] += 1
        continue
    cnt["lib_public_external"] += 1
    pure_view = bool(re.search(rb"\b(view|pure)\b", head))
    if not pure_view:
        cnt["lib_public_external_nonview"] += 1
        nonview.append(f"{cname}.{fname}")
    # 파라미터 목록(첫 괄호 짝)에 storage 가 있으면 지금도 __H 감싸개 길(lib_via_harness)이다
    i0 = head.index(b"(", m.start())
    depth, j = 0, i0
    for j in range(i0, len(head)):
        depth += head[j:j + 1] == b"("
        depth -= head[j:j + 1] == b")"
        if depth == 0:
            break
    sref = bool(re.search(rb"\bstorage\b", head[i0:j + 1]))
    tag = ("" if pure_view else " non-view") + (" storage-param(이미 감싸개)" if sref else " storage-param 없음(직접 CALL 길)")
    if any(fn == fname for fn, _ in missing.get((tid, cname), ())):
        hit.append(f"{cname}.{fname}" + tag)
        cnt["abi_absent_" + ("sref" if sref else "no_sref")] += 1
    else:
        cnt["abi_present_" + ("sref" if sref else "no_sref")] += 1
        hit.append(f"[ABI 안] {cname}.{fname}" + tag)
print("== 2) 모집단 2,503 중 라이브러리 함수", dict(sorted(cnt.items())))
print("   public/external 라이브러리 함수별 ABI·storage 파라미터:", len(hit))
for h in sorted(hit):
    print("    ", h)

# 3) 실행 기록
rows = collections.Counter()
for jl in glob.glob(os.path.join(EV, "baselines", "harness", "results", "exec", "*.jsonl")):
    for l in open(jl, encoding="utf-8"):
        if "function_not_in_abi" in l:
            rows[os.path.basename(jl)] += 1
print("== 3) function_not_in_abi 행:", dict(sorted(rows.items())))
