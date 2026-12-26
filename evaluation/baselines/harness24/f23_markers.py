"""F-23 (케이스 상태 도달 가능성) 사후 표지 집계 (B-2026-12-13-112·121, 사용자 확정 2026-12-13 "a+b", 정의 = EXPERIMENT_PLAN §F).
하네스가 아니다(HARNESS_FILES 밖) — 기록된 기준 실행 결과 jsonl 과 빌드 폴더의 소스만 읽는다. anvil·엔진을 쓰지 않는다.

표지는 판정이 아니다. 표지가 붙은 함수의 케이스 상태가 실제 트랜잭션 열로 도달할 수 없다는 증거가 아니라, 그럴 의심이 드는 꼴이다.
  M1  케이스가 0 을 준 칸 읽기: 대상 storage SLOAD 중 케이스 칸(in_case)이고, 그 읽기 전에 실행이 쓰지 않았고(written_before 아님),
      읽은 값이 0 인 것. 하네스는 케이스 값을 그대로 써 넣으므로 이것은 "케이스가 그 칸에 0 을 줬다" 는 뜻이다.
  M1s M1 중 같은 문장에서 같은 칸을 곧 쓰는 읽기(next_sstore.same_slot 이고 same_stmt — `x += 1`·push 같은 read-modify-write)를 뺀 것.
  M2  큰 고정 상한 루프 소진: 대상·라이브러리 코드(하네스 감싸개 제외)의 for 문 중 머리가 `i = s; i < N; i++`(또는 `<=`, `++i`,
      `i += 1`, 초기식 생략 = 0, s·N 정수 리터럴) 꼴이라 최대 반복 수 M = N − s(`<=` 면 +1)가 정해지고, M ≥ M2_MIN 이며,
      기준 실행의 본문 반복 수 I(본문 첫 문장의 방문 수 — 본문 첫 문장은 반복마다 한 번 실행된다)가 I ≥ M 인 것.
      I 는 진입들의 합이다(진입 수는 문장 방문 수로 알 수 없다 — 머리의 방문 수는 코드 배치에 따라 반복당 1–2 회로 달라진다).
      그래서 짧은 진입 여러 번이 합쳐 M 을 넘는 경우를 가르지 못한다(한계). M < M2_MIN 인 작은 열거 루프(예: 레벨 1–4)는 끝까지 도는 것이
      보통의 경로라 표지에서 빼고 M2_small 로 따로 센다. 위 꼴이 아닌 for·while 은 표지 밖이고 수만 남긴다(loops_other).

사용: .venv/Scripts/python.exe evaluation/baselines/harness/f23_markers.py --exec <기준 결과 이름> --out <출력 json>
        [--time <jsonl 경로>:<함수 키 필드>:<시간 필드>[:<이름>]] ...   (없으면 기준 실행 jsonl 의 case_id·sec_function)
출력: 표지별 함수 수·목록, 시간 분포(전체 / 표지 뺀 것 / 표지만). 시험 집계(b5_ga100c)의 시간은 하네스 시간이라 도구 비교 시간이 아니다.
"""
import argparse
import collections
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402

FOR_HEAD = re.compile(rb"for\s*\(")
LIT = r"0x[0-9a-fA-F_]+|[0-9]+e[0-9]+|[0-9][0-9_]*"


def _lit(s):
    s = s.replace("_", "")
    if "e" in s and not s.startswith("0x"):
        a, b = s.split("e")
        return int(a) * 10 ** int(b)
    return int(s, 0)


M2_MIN = 64   # 작은 열거 루프와 안전 상한 루프를 가르는 문턱(예: ve 의 255 주 걷기). 표지 정의의 일부다 — 바꾸면 기록한다.
INIT = re.compile(r"^\s*(?:[A-Za-z_]\w*\s+)?([A-Za-z_]\w*)\s*(?:=\s*(" + LIT + r"))?\s*$")
COND = re.compile(r"^\s*([A-Za-z_]\w*)\s*(<=?)\s*(" + LIT + r")\s*$")
STEP = re.compile(r"^\s*(?:\+\+\s*([A-Za-z_]\w*)|([A-Za-z_]\w*)\s*\+\+|([A-Za-z_]\w*)\s*\+=\s*1)\s*$")


def parse_for(src, off, ln):
    """for 문 원문에서 (최대 반복 수 M 또는 None, 머리 끝 바이트 위치). 머리 = 'for (' 에서 짝 맞는 ')' 까지."""
    seg = src[off:off + ln]
    m = FOR_HEAD.match(seg)
    if not m:
        raise SystemExit(f"for 문 원문이 for 로 시작하지 않는다: {seg[:60]!r}")
    depth, i = 1, m.end()
    while i < len(seg) and depth:
        depth += {40: 1, 41: -1}.get(seg[i], 0)
        i += 1
    head = seg[m.end():i - 1].decode("utf-8", "replace")
    parts = head.split(";")
    if len(parts) != 3:
        return None, off + i
    mi, mc, ms = INIT.match(parts[0]), COND.match(parts[1]), STEP.match(parts[2])
    if not (mi and mc and ms):
        return None, off + i
    var = mi.group(1)
    step_var = next(g for g in ms.groups() if g)
    if mc.group(1) != var or step_var != var:
        return None, off + i
    start = _lit(mi.group(2)) if mi.group(2) else 0
    n = _lit(mc.group(3))
    return max(0, n - start + (1 if mc.group(2) == "<=" else 0)), off + i


def src_path(build_dir, file):
    for p in (os.path.join(build_dir, "src", file), os.path.join(build_dir, file)):
        if os.path.isfile(p):
            return p
    return None


def loops(rec, build_dir):
    """함수 하나의 for·while 문 판정 목록."""
    out = []
    stm = [s for s in rec.get("statements") or [] if not s["file"].startswith("__harness__")]
    for s in stm:
        if s["kind"] not in ("ForStatement", "WhileStatement"):
            continue
        file, off, ln = s["id"].rsplit(":", 2)
        off, ln = int(off), int(ln)
        row = {"id": s["id"], "kind": s["kind"], "line": s["line"], "visits": s["visits"]}
        if s["kind"] == "WhileStatement":
            out.append({**row, "bound": None, "why": "while"})
            continue
        p = src_path(build_dir, file)
        if p is None:
            raise SystemExit(f"소스를 찾지 못했다: {file} in {build_dir}")
        with open(p, "rb") as f:
            src = f.read()
        n, head_end = parse_for(src, off, ln)
        body = sorted((int(t["id"].rsplit(":", 2)[1]), t) for t in stm
                      if t["file"] == file and head_end <= int(t["id"].rsplit(":", 2)[1]) < off + ln)
        it = body[0][1]["visits"] if body else 0
        row.update(max_iter=n, iterations=it)
        if n is None:
            row["why"] = "bound_not_literal"
        elif it >= n and n >= M2_MIN:
            row["exhausted"] = True
        elif it >= n:
            row["why"] = "small_bound_reached"
        else:
            row["exhausted"] = False
        out.append(row)
    return out


def m1(rec):
    z, zs = set(), set()
    for s in rec.get("sloads") or []:
        if s["in_case"] and not s["written_before"] and int(s["value"] or "0x0", 16) == 0:
            z.add(s["slot"])
            ns = s.get("next_sstore") or {}
            if not (ns.get("same_slot") and ns.get("same_stmt")):
                zs.add(s["slot"])
    return sorted(z), sorted(zs)


def dist(xs):
    if not xs:
        return {"n": 0}
    xs = sorted(xs)
    q = statistics.quantiles(xs, n=20, method="inclusive") if len(xs) > 1 else [xs[0]] * 19
    return {"n": len(xs), "mean": round(statistics.fmean(xs), 3), "q1": round(q[4], 3),
            "median": round(statistics.median(xs), 3), "q3": round(q[14], 3), "p90": round(q[17], 3),
            "max": round(xs[-1], 3), "sum": round(sum(xs), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--time", action="append", default=[])
    a = ap.parse_args()
    path = os.path.join(C.RESULTS, "exec", a.exec + ".jsonl")
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(l) for l in f]
    marks, detail, not_eval = collections.defaultdict(set), {}, []
    loops_other = collections.Counter()
    for r in rows:
        cid = r["case_id"]
        if "sloads" not in r or "statements" not in r:
            not_eval.append(cid)          # 기준 실행이 추적까지 가지 못한 행(H 실패)
            continue
        tid, key = r["build_key"]
        z, zs = m1(r)
        lp = loops(r, os.path.join(C.WORK, tid, "exec_v2", key))
        ex = [x for x in lp if x.get("exhausted")]
        for x in lp:
            if "exhausted" not in x:
                loops_other[x["why"]] += 1
            if x.get("why") == "small_bound_reached":
                marks["M2_small"].add(cid)
        if z:
            marks["M1"].add(cid)
        if zs:
            marks["M1s"].add(cid)
        if ex:
            marks["M2"].add(cid)
        detail[cid] = {"M1_slots": z, "M1s_slots": zs, "loops": lp}
    marks["any"] = marks["M1"] | marks["M2"]
    times = a.time or [f"{path}:case_id:sec_function:sec_function"]
    tdist = {}
    for spec in times:
        parts = spec.rsplit(":", 3) if spec.count(":") >= 3 else spec.split(":")
        p, kf, tf = parts[0], parts[1], parts[2]
        name = parts[3] if len(parts) > 3 else tf
        with open(p, encoding="utf-8") as f:
            tv = {x[kf]: x[tf] for x in map(json.loads, f) if isinstance(x.get(tf), (int, float))}
        tv = {k: v for k, v in tv.items() if k in detail}
        tdist[name] = {"all": dist(list(tv.values()))}
        for mk in ("M1", "M1s", "M2", "any"):
            tdist[name][mk] = {"marked": dist([v for k, v in tv.items() if k in marks[mk]]),
                               "unmarked": dist([v for k, v in tv.items() if k not in marks[mk]])}
    res = {"exec": a.exec, "functions": len(detail), "not_evaluable": not_eval,
           "counts": {k: len(v) for k, v in sorted(marks.items())},
           "marked": {k: sorted(v) for k, v in sorted(marks.items())},
           "loops_other": dict(loops_other), "time": tdist, "detail": detail}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"# {a.exec}: 함수 {len(detail)}, 추적 없는 행 {len(not_eval)} {not_eval}")
    print("# 표지별 함수 수 (표지는 판정이 아니다):", res["counts"])
    for k in ("M1", "M1s", "M2", "M2_small"):
        for cid in sorted(marks[k]):
            d = detail[cid]
            extra = (f"slots={len(d['M1_slots'] if k == 'M1' else d['M1s_slots'])}" if k.startswith("M1") else
                     "; ".join(f"line {x['line']} M={x['max_iter']} I={x['iterations']}"
                               for x in d["loops"] if x.get("exhausted") or x.get("why") == "small_bound_reached"))
            print(f"  {k:3s} {cid.split('::')[-1][:70]}  {extra}")
    print("# 표지 밖 루프(꼴 밖·while·작은 상한 도달):", res["loops_other"])
    for name, td in tdist.items():
        print(f"# 시간 {name}: 전체 {td['all']}")
        for mk in ("M1", "M1s", "M2", "any"):
            print(f"  {mk:4s} 표지만 {td[mk]['marked']}")
            print(f"  {mk:4s} 표지 뺌 {td[mk]['unmarked']}")


if __name__ == "__main__":
    main()
