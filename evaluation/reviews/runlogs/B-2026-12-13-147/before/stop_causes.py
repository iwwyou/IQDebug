"""기준 실행이 멈춘 원인 분류(B-2026-12-13-146) — 측정 도구. 엔진·anvil 을 쓰지 않고 실행 기록(results/exec/<이름>.jsonl)만 읽는다.

함수마다 상태 하나를 정한다.
  정상            exit.kind == normal 이고 H 단계가 모두 ok
  ⑦ 하네스 실패    H 단계 중 하나라도 ok 가 아님(H0_case 케이스 없음은 no_case 로 따로 센다)
  ①–⑥·⑧          exit.kind ∈ {revert, panic} — 아래 규칙
  no_case          케이스가 없다(run_exec_v2 의 H0_case)

분류표(검증 세션 안 + 이 도구의 규칙, 판정 전에 고정한다):
  ① 두 입력 관계·암묵 산술     ①a 입력끼리(또는 입력과 상수가 된 시각·블록 번호) 비교하는 require·if-revert
                               ①b 암묵 산술 panic 0x11(넘침)·0x12(0 나누기), 또는 SafeMath 류 함수 안 검사 revert
  ② ETH·외부 환경               msg.value·잔고·ETH 보내기, mock 이 정한 외부 반환값으로 정해진 검사
  ③ 상태 계산 함수를 거친 검사  검사 조건이 저장값을 조합해 상태를 계산하는 함수(Governor state() 류)의 결과에 달림
  ④ 서명·머클 등 암호           ecrecover·서명 검사·머클 증명·해시 같음 검사
  ⑤ enum 범위                   panic 0x21, 또는 enum 값 검사 revert
  ⑥ 배열 범위                   panic 0x32, 또는 index 범위 require
  ⑧ 그 밖                       위에 들지 않는 것(panic 0x01·0x22·0x31·0x41·0x51 기본값 포함)
  한 문장이 여럿에 걸리면 앞 번호가 아니라 "그 검사를 통과시키려면 무엇을 풀어야 하나"로 하나를 고른다. 근거는 why 에 적는다.

자동 판정과 손 판정:
  - panic 이고 exit.cause == "target" 이면 코드로 정한다(0x11·0x12 → ①b, 0x21 → ⑤, 0x32 → ⑥, 그 밖 → ⑧).
  - revert 전부와 cause != "target" 인 panic 은 손 판정 파일(--labels)이 있어야 한다. 손 판정은 revert_location.id 와
    exit 꼴(kind·panic_code·error_string)에 묶인다 — 같은 함수라도 멈춘 자리·꼴이 바뀌면 옛 판정을 쓰지 않고 다시 묻는다.
  - 판정이 빠진 함수가 있으면 --draft 로 초안(문장 원문·힌트)을 내고 최종 집계는 멈춘다(조용히 ⑧ 로 두지 않는다).

사용:
  .venv/Scripts/python.exe stop_causes.py --run <새 실행> --base b4_ga100 b5_ga100c --labels <판정.json> --out <폴더> [--draft]
출력(<폴더>): classes.jsonl(함수별), summary.json(분류 수·기준 실행 대비 바뀐 함수), draft.json(--draft 때 판정 빈 함수).
"""
import argparse
import collections
import glob
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXEC = os.path.join(HERE, "results", "exec")
WORK = os.path.join(HERE, "work")
TOOL_VERSION = "stop-causes-1"

CLASSES = ("①a", "①b", "②", "③", "④", "⑤", "⑥", "⑦", "⑧")
PANIC_AUTO = {"0x11": "①b", "0x12": "①b", "0x21": "⑤", "0x32": "⑥"}


def load_run(name):
    fp = os.path.join(EXEC, name + ".jsonl")
    with open(fp, "rb") as f:
        body = f.read()
    rows = [json.loads(l) for l in body.decode("utf-8").splitlines() if l.strip()]
    by_fn = collections.defaultdict(list)
    for r in rows:
        by_fn[r["function_id"]].append(r)
    with open(os.path.join(EXEC, name + ".meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    return by_fn, meta, hashlib.sha256(body).hexdigest()[:12]


def stmt_text(row):
    """revert 문장 원문 — 그 행의 빌드 폴더 build-info 입력 소스(컴파일러가 받은 바이트)에서 id 의 offset·length 로 자른다."""
    loc = (row.get("exit") or {}).get("revert_location") or {}
    bk = row.get("build_key")
    if not loc.get("id") or not bk:
        return None
    f, s, l = loc["id"].rsplit(":", 2)
    bis = glob.glob(os.path.join(WORK, bk[0], "exec_v2", bk[1], "out", "build-info", "*.json"))
    if len(bis) != 1:
        return None
    with open(bis[0], encoding="utf-8") as fh:
        srcs = json.load(fh).get("input", {}).get("sources", {})
    ent = srcs.get("src/" + f) or srcs.get(f)
    if not ent or "content" not in ent:
        return None
    return ent["content"].encode("utf-8")[int(s):int(s) + int(l)].decode("utf-8", "replace")


def exit_shape(row):
    ex = row.get("exit") or {}
    return {"kind": ex.get("kind"), "panic_code": ex.get("panic_code"), "error_string": ex.get("error_string"),
            "loc": (ex.get("revert_location") or {}).get("id")}


def status(rows, labels):
    """함수 하나(케이스 한 개 이상)의 상태. 케이스가 여럿이면 케이스마다 정하고 모두 남긴다 — 함수 상태는 첫 케이스(B0)."""
    out = []
    for r in rows:
        h = r.get("H") or {}
        if "H0_case" in h and not h["H0_case"]["ok"]:
            out.append({"case_id": r.get("case_id"), "state": "no_case", "class": None, "by": "auto"})
            continue
        bad = [f"{k}:{v.get('reason')}" for k, v in h.items() if not v["ok"]]
        if bad:
            out.append({"case_id": r["case_id"], "state": "stopped", "class": "⑦", "by": "auto", "why": ",".join(bad)})
            continue
        ex = r.get("exit") or {}
        if ex.get("kind") == "normal":
            out.append({"case_id": r["case_id"], "state": "normal", "class": None, "by": "auto"})
            continue
        shp = exit_shape(r)
        ent = {"case_id": r["case_id"], "state": "stopped", "exit": shp, "cause": ex.get("cause"),
               "E1": r.get("E1"), "E2": r.get("E2"), "case_completeness": r.get("case_completeness"),
               "case_unsupported_reasons": r.get("case_unsupported_reasons")}
        lab = labels.get(r["case_id"])
        if lab is not None and lab.get("exit") != shp:
            ent["stale_label"] = lab                     # 멈춘 자리·꼴이 바뀌었다 — 옛 판정을 쓰지 않는다
            lab = None
        if ex.get("kind") == "panic" and ex.get("cause") == "target" and lab is None:
            ent.update({"class": PANIC_AUTO.get(ex.get("panic_code"), "⑧"), "by": "auto", "why": f"panic {ex.get('panic_code')}"})
        elif lab is not None:
            if lab.get("class") not in CLASSES:
                raise SystemExit(f"판정 파일의 분류가 표에 없다: {r['case_id']} {lab.get('class')}")
            ent.update({"class": lab["class"], "by": "label", "why": lab.get("why")})
        else:
            ent.update({"class": None, "by": "needs_label", "stmt": stmt_text(r)})
        out.append(ent)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--base", nargs="*", default=[])
    ap.add_argument("--labels", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--draft", action="store_true", help="판정 빈 함수의 초안만 내고 집계는 하지 않는다")
    a = ap.parse_args()
    labels, lab_sha = {}, None
    if a.labels:
        with open(a.labels, "rb") as f:
            body = f.read()
        labels = json.loads(body)["labels"]
        lab_sha = hashlib.sha256(body).hexdigest()[:12]
    runs = {}
    for n in [a.run] + a.base:
        by_fn, meta, sha = load_run(n)
        runs[n] = {"st": {fn: status(rs, labels if n == a.run else {}) for fn, rs in by_fn.items()},
                   "meta": meta, "sha": sha}
    os.makedirs(a.out, exist_ok=True)
    cur = runs[a.run]["st"]
    need = {fn: [c for c in cs if c.get("by") == "needs_label"] for fn, cs in cur.items()}
    need = {fn: cs for fn, cs in need.items() if cs}
    if a.draft or need:
        with open(os.path.join(a.out, "draft.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"run": a.run, "needs_label": need}, f, ensure_ascii=False, indent=1)
        print(f"판정 빈 함수 {len(need)} 개 → {os.path.join(a.out, 'draft.json')}")
        if need:
            raise SystemExit("판정이 빠져 집계하지 않는다(--labels 를 채워 다시)")
        return
    with open(os.path.join(a.out, "classes.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for fn in sorted(cur):
            f.write(json.dumps({"function_id": fn, "cases": cur[fn]}, ensure_ascii=False) + "\n")

    def fstate(cs):
        c = cs[0]
        return c["state"], c.get("class")

    summ = {"tool": TOOL_VERSION, "run": {"name": a.run, "jsonl_sha": runs[a.run]["sha"], "meta": runs[a.run]["meta"]},
            "labels_sha": lab_sha, "functions": len(cur)}
    summ["state"] = dict(collections.Counter(fstate(cs)[0] for cs in cur.values()))
    summ["class"] = dict(sorted(collections.Counter(fstate(cs)[1] for cs in cur.values() if fstate(cs)[0] == "stopped").items()))
    summ["class_by"] = dict(collections.Counter(cs[0].get("by") for cs in cur.values() if cs[0]["state"] == "stopped"))
    summ["vs"] = {}
    for b in a.base:
        old = runs[b]["st"]
        ch = {"normal_to_stopped": [], "stopped_to_normal": [], "stop_shape_changed": [], "only_in_one": []}
        for fn in sorted(set(cur) | set(old)):
            if fn not in cur or fn not in old:
                ch["only_in_one"].append(fn)
                continue
            (sn, _), (so, _) = fstate(cur[fn]), fstate(old[fn])
            if so == "normal" and sn == "stopped":
                ch["normal_to_stopped"].append({"function_id": fn, "class": cur[fn][0].get("class")})
            elif so == "stopped" and sn == "normal":
                ch["stopped_to_normal"].append({"function_id": fn, "old": old[fn][0].get("exit") or old[fn][0].get("why")})
            elif so == sn == "stopped":
                o = old[fn][0].get("exit") or old[fn][0].get("why")       # ⑦ 은 exit 가 없어 H 사유로 비교한다
                n = cur[fn][0].get("exit") or cur[fn][0].get("why")
                if o != n:
                    ch["stop_shape_changed"].append({"function_id": fn, "old": o, "new": n, "class": cur[fn][0].get("class")})
        summ["vs"][b] = {"jsonl_sha": runs[b]["sha"], "generator": runs[b]["meta"].get("generator"),
                         "harness_version": runs[b]["meta"].get("harness_version"),
                         "state": dict(collections.Counter(fstate(cs)[0] for cs in old.values())),
                         "counts": {k: len(v) for k, v in ch.items()}, **ch}
    with open(os.path.join(a.out, "summary.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(summ, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: summ[k] for k in ("functions", "state", "class", "class_by")}, ensure_ascii=False))
    for b, v in summ["vs"].items():
        print(b, v["counts"])


if __name__ == "__main__":
    sys.exit(main())
