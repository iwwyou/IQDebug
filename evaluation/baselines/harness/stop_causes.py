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

판정 기준 보충(B-2026-12-14-16, t1b 대조에서 정함 — 코드 동작은 그대로):
  (가) 케이스가 채운 외부 반환 칸(externals 값)은 케이스 입력이다. 그 값이 정한 검사는 검사 꼴로 판정한다.
  (나) 외부 반환 칸이 빈칸이라 mock 기본 반환이 정한 검사, 그리고 수신자 동작(ETH 보내기·mock revert)은 ② 다.
  (다) 저장·파라미터 쪽 칸이 빈칸(생성기 빈칸 코드)이거나 케이스가 표현하지 못하는 칸(unsupported)이라 멈춘 것은 ⑧ 이다.
       why 에 빈칸 코드를 적는다.
  (라) internal·private 대상을 하네스 감싸개(__exposed)로 불러서, calldata 를 직접 읽은 값(Yul calldataload·calldatacopy·
       calldatasize, msg.data·msg.sig)이 원래 외부 입구와 달라 멈춘 것은 H 단계가 모두 ok 여도 ⑦ 이다(손 판정).
       멈춘 문장이나 그 조건이 그 읽기에 기대는 것을 실행 기록·원문으로 확인하고 why 에 적는다
       (B-2026-12-14-27, 사용자 결정 — 검증 세션 전달, ConsiderationInternal 사례).
  (마) H2 cg2_receiver_precompile(CG2 수신자가 프리컴파일 주소 0x01–0x11·0x100)은 받아들이는 ⑦ 이 아니라 결함 신호(경보)다.
       한 건이라도 나오면 그 묶음의 새 결함 종류로 세고(연속 수 0), 원인을 고친다. 집계 코드는 다른 H 실패처럼 ⑦ 로 센다
       (B-2026-12-14-39, 사용자 결정 — 검증 세션 전달: "ㄴ만 하는 것은 어떻게 생각해?", "ㄱ을 했을 때 의도치 않은 실패가 조용히 넘어갈까봐", "응 그렇게 고치고 재실행까지 진행해줘").
       같은 집계 뜻을 H2 cg2_receiver_mismatch(마지막 실행에서 CG2 행의 호출 자리가 그 selector 로 실행됐는데 묶인 수신자를
       부르지 않음)에도 쓴다 — 새 사용자 결정이 아니라, 위 사용자 결정(경보 규칙)을 검증 세션이 같은 꼴에 넓혀 적용한 제안이다
       (VERIFY_B-2026-12-14-41, B-2026-12-14-42).

자동 판정과 손 판정:
  - panic 이고 exit.cause == "target" 이면 코드로 정한다(0x11·0x12 → ①b, 0x21 → ⑤, 0x32 → ⑥, 그 밖 → ⑧).
  - revert 전부와 cause != "target" 인 panic 은 손 판정 파일(--labels)이 있어야 한다. 손 판정은 revert_location.id 와
    exit 꼴(kind·panic_code·error_string)에 묶인다 — 같은 함수라도 멈춘 자리·꼴이 바뀌면 옛 판정을 쓰지 않고 다시 묻는다.
  - 판정이 빠진 함수가 있으면 --draft 로 초안(문장 원문·힌트)을 내고 최종 집계는 멈춘다(조용히 ⑧ 로 두지 않는다).

사용:
  .venv/Scripts/python.exe stop_causes.py --run <새 실행> --base b4_ga100 b5_ga100c --labels <판정.json> --out <폴더> [--draft]
출력(<폴더>): classes.jsonl(함수별), summary.json(분류 수·기준 실행 대비 바뀐 함수), draft.json(--draft 때 판정 빈 함수).
  --evidence: 손 판정이 필요한 케이스의 증거 파일 evidence.json 만 낸다(B-2026-12-13-147, 독립 대조용 — 판정 칸 없음).
    케이스마다 exit 꼴·revert 문장 원문·감싼 함수(또는 modifier) 원문·케이스 입력(params·sender·value·context·state 경로와 값·
    externals)·생성기 기준점(base_point.centers)·실행이 읽은 칸(sloads: 문장 줄·값·케이스 칸인지·먼저 쓰였는지)·환경 호출(env_calls).
    케이스 파일은 meta.cases_dir 의 manifest 로 찾고, manifest sha256 이 meta 와 다르면 멈춘다(다른 판 케이스를 섞지 않는다).
  --evidence --carry <판정.json> --carry-run <이전 실행>(B-2026-12-13-150): 이전 실행에서 합의된 판정이 있고 멈춘 자리·꼴이 같은
    케이스에 carried: true·carried_label(class·why)·inputs_changed(이전 실행 케이스 대비 값이 바뀌거나 한쪽에만 있는 입력 칸)를 싣는다.
    inputs_changed 가 비어 있지 않은 carried 케이스와 carried 가 아닌 케이스는 양쪽이 다시 독립 판정한다(n_to_judge).
    최종 집계의 --labels 파일은 이어 쓴 판정(inputs_changed 빈 것)과 새 판정을 합쳐 따로 만든다 — 이전 판정 파일을 그대로 넘기지 않는다.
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
TOOL_VERSION = "stop-causes-4"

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


def _build_info_sources(row):
    bk = row.get("build_key")
    bis = glob.glob(os.path.join(WORK, bk[0], "exec_v2", bk[1], "out", "build-info", "*.json")) if bk else []
    if len(bis) != 1:
        return None
    with open(bis[0], encoding="utf-8") as fh:
        return json.load(fh).get("input", {}).get("sources", {})


def enclosing_text(row):
    """revert 문장을 감싼 가장 안쪽 FunctionDefinition·ModifierDefinition 원문과 이름. 빌드 폴더 out/ 의 AST 로 찾는다."""
    loc = (row.get("exit") or {}).get("revert_location") or {}
    bk = row.get("build_key")
    if not loc.get("id") or not bk:
        return None
    f, s, _ = loc["id"].rsplit(":", 2)
    s = int(s)
    d = os.path.join(WORK, bk[0], "exec_v2", bk[1], "out")
    ast = None
    for root, _, files in os.walk(d):
        if "build-info" in root:
            continue
        for fn in files:
            if fn.endswith(".json"):
                with open(os.path.join(root, fn), encoding="utf-8") as fh:
                    a = json.load(fh).get("ast")
                if a and a.get("absolutePath") in ("src/" + f, f):
                    ast = a
                    break
        if ast:
            break
    if ast is None:
        return None
    best = None
    stack = [ast]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") and n.get("src"):
                ns, nl, _ = map(int, n["src"].split(":"))
                if ns <= s < ns + nl and (best is None or nl < best[1]):
                    best = (ns, nl, n.get("name"), n.get("nodeType"))
            stack.extend(v for v in n.values() if isinstance(v, (dict, list)))
        elif isinstance(n, list):
            stack.extend(n)
    if best is None:
        return None
    srcs = _build_info_sources(row) or {}
    ent = srcs.get("src/" + f) or srcs.get(f) or {}
    if "content" not in ent:
        return None
    body = ent["content"].encode("utf-8")
    return {"kind": best[3], "name": best[2], "file": f,
            "first_line": body[:best[0]].count(b"\n") + 1,
            "text": body[best[0]:best[0] + best[1]].decode("utf-8", "replace")}


def target_function_texts(row, case):
    """대상 함수 원문 — revert 가 도우미(SafeMath sub·state() 등) 안이면 enclosing 만으로는 부른 자리가 안 보여서 함께 싣는다.
    케이스 contract 안의 같은 이름 FunctionDefinition 을 찾고, 없으면(상속) 모든 파일에서 이름·파라미터 수가 같은 것을 찾는다.
    여럿이면 모두 싣고 match 로 어떻게 찾았는지 남긴다."""
    bk = row.get("build_key")
    if not bk:
        return None
    d = os.path.join(WORK, bk[0], "exec_v2", bk[1], "out")
    srcs = _build_info_sources(row) or {}
    seen, by_contract, by_name = set(), [], []
    for root, _, files in os.walk(d):
        if "build-info" in root:
            continue
        for fn in files:
            if not fn.endswith(".json"):
                continue
            with open(os.path.join(root, fn), encoding="utf-8") as fh:
                ast = json.load(fh).get("ast")
            if not ast or ast.get("absolutePath") in seen:
                continue
            path = ast["absolutePath"]
            seen.add(path)
            body = (srcs.get(path) or {}).get("content")
            if body is None:
                continue
            body = body.encode("utf-8")
            for cdef in ast.get("nodes") or []:
                if cdef.get("nodeType") != "ContractDefinition":
                    continue
                for n in cdef.get("nodes") or []:
                    if n.get("nodeType") != "FunctionDefinition" or n.get("name") != case.get("function"):
                        continue
                    ns, nl, _ = map(int, n["src"].split(":"))
                    ent = {"contract": cdef.get("name"), "file": path[4:] if path.startswith("src/") else path,
                           "first_line": body[:ns].count(b"\n") + 1, "text": body[ns:ns + nl].decode("utf-8", "replace")}
                    if cdef.get("name") == case.get("contract"):
                        by_contract.append(ent)
                    elif len((n.get("parameters") or {}).get("parameters") or []) == len(case.get("params") or []):
                        by_name.append(ent)
    if by_contract:
        return {"match": "contract", "defs": by_contract}
    if by_name:
        return {"match": "name_and_arity", "defs": by_name}
    return None


def load_cases(meta):
    """meta.cases_dir 의 manifest → case_id → 케이스. manifest sha256 이 meta 와 다르면 멈춘다."""
    cdir = os.path.normpath(os.path.join(HERE, "..", "..", "Dataset", meta["cases_dir"]))
    fp = os.path.join(cdir, "manifest.json")
    with open(fp, "rb") as f:
        body = f.read()
    if hashlib.sha256(body).hexdigest() != meta["manifest_sha256"]:
        raise SystemExit(f"{fp} 의 sha256 이 실행 meta 와 다르다 — 그 실행의 케이스가 아니다")
    return cdir, json.loads(body)["cases"]


def evidence(row, case):
    ex = row.get("exit") or {}
    keep_ex = ("kind", "panic_code", "error_string", "revert_location", "revert_at_top", "cause", "env_call_in_revert_stmt")
    return {
        "function_id": row["function_id"], "case_id": row["case_id"],
        "exit": {k: ex.get(k) for k in keep_ex},
        "E1": row.get("E1"), "E2": row.get("E2"), "guard_prefix_len": row.get("guard_prefix_len"),
        "case_completeness": row.get("case_completeness"), "case_unsupported_reasons": row.get("case_unsupported_reasons"),
        "revert_stmt": stmt_text(row), "enclosing": enclosing_text(row), "target_function": target_function_texts(row, case),
        "case_input": {"sender": case.get("sender"), "value": case.get("value"), "context": case.get("context"),
                       "params": case.get("params"),
                       "state": [{"path": s.get("path"), "value": s.get("value")} for s in case.get("state") or []],
                       "externals": case.get("externals"), "unfilled": case.get("unfilled")},
        "base_point_centers": (case.get("base_point") or {}).get("centers"),
        "sloads": [{"line": (s.get("stmt") or {}).get("line"), "file": (s.get("stmt") or {}).get("file"),
                    "address": s.get("address"), "slot": s.get("slot"), "value": s.get("value"),
                    "in_case": s.get("in_case"), "written_before": s.get("written_before"),
                    "by_env_code": s.get("by_env_code")} for s in row.get("sloads") or []],
        "env_calls": [{"line": (c.get("stmt") or {}).get("line"), "file": (c.get("stmt") or {}).get("file"),
                       "to": c.get("to"), "op": c.get("op")} for c in row.get("env_calls") or []],
    }


def case_inputs_flat(case):
    """케이스 입력을 칸 → 값 사전으로 편다(inputs_changed 비교용, B-2026-12-13-150).
    sender·value·context, 파라미터(값 또는 fields 의 경로 값·길이), state 경로 값·동적 배열 길이 줄(length),
    externals 칸 값·수신자 주소(call.receiver_address), unfilled 칸 사유 code.
    (B-2026-12-14-23: state 의 length 줄과 call.receiver_address 가 빠져 있어 이 둘만 바뀐 케이스를 "입력 같음"으로 셌다.)"""
    out = {"sender": case.get("sender"), "value": case.get("value")}
    for k, v in (case.get("context") or {}).items():
        out["context." + k] = v
    for p in case.get("params") or []:
        if "fields" in p:
            for fd in p["fields"]:
                if "length" in fd:
                    out["param." + fd["path"] + ".length"] = fd["length"]
                if "value" in fd:
                    out["param." + fd["path"]] = fd["value"]
        else:
            out["param." + p["name"]] = p.get("value")
    for s in case.get("state") or []:
        if "length" in s:
            out["state." + str(s.get("path")) + ".length"] = s["length"]
        if "value" in s or "length" not in s:
            out["state." + str(s.get("path"))] = s.get("value")
    for x in case.get("externals") or []:
        out["external." + str(x.get("slot"))] = x.get("value")
        out["external." + str(x.get("slot")) + ".receiver_address"] = (x.get("call") or {}).get("receiver_address")
    for u in case.get("unfilled") or []:
        out["unfilled." + str(u.get("slot"))] = u.get("code")
    return out


def inputs_changed(old_case, new_case):
    """두 판 케이스 입력에서 값이 다르거나 한쪽에만 있는 칸 목록(정렬)."""
    o, n = case_inputs_flat(old_case), case_inputs_flat(new_case)
    return sorted(k for k in set(o) | set(n) if o.get(k, "<없음>") != n.get(k, "<없음>"))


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
    ap.add_argument("--evidence", action="store_true", help="손 판정이 필요한 케이스의 증거 파일만 낸다(판정 칸 없음)")
    ap.add_argument("--carry", default=None,
                    help="--evidence 와 함께: 이전 실행의 합의된 판정 파일. 멈춘 자리·꼴이 같은 케이스에 carried 표시와 그 판정을 싣는다")
    ap.add_argument("--carry-run", default=None, help="--carry 판정이 붙은 실행 이름 — 케이스 입력 비교(inputs_changed)에 쓴다")
    a = ap.parse_args()
    if a.evidence:
        by_fn, meta, sha = load_run(a.run)
        cdir, listed = load_cases(meta)
        carry, carry_sha, old_cdir, old_listed = {}, None, None, None
        if a.carry:
            if not a.carry_run:
                raise SystemExit("--carry 에는 --carry-run 이 필요하다(입력 비교)")
            with open(a.carry, "rb") as f:
                cb = f.read()
            carry, carry_sha = json.loads(cb)["labels"], hashlib.sha256(cb).hexdigest()
            _, old_meta, _ = load_run(a.carry_run)
            old_cdir, old_listed = load_cases(old_meta)
        ev = []
        for fn in sorted(by_fn):
            for r, st in zip(by_fn[fn], status(by_fn[fn], {})):
                if st.get("by") != "needs_label":
                    continue
                with open(os.path.join(cdir, listed[r["case_id"]]), encoding="utf-8") as f:
                    case = json.load(f)
                e = evidence(r, case)
                lab = carry.get(r["case_id"])
                if lab is not None and lab.get("exit") == exit_shape(r):
                    e["carried"] = True
                    e["carried_label"] = {"class": lab["class"], "why": lab.get("why")}
                    if r["case_id"] not in old_listed:
                        raise SystemExit(f"--carry-run 케이스 목록에 없다: {r['case_id']}")
                    with open(os.path.join(old_cdir, old_listed[r["case_id"]]), encoding="utf-8") as f:
                        e["inputs_changed"] = inputs_changed(json.load(f), case)
                else:
                    e["carried"] = False
                ev.append(e)
        os.makedirs(a.out, exist_ok=True)
        n_car = sum(1 for e in ev if e["carried"])
        n_rej = sum(1 for e in ev if e["carried"] and e["inputs_changed"])
        body = json.dumps({"tool": TOOL_VERSION, "run": a.run, "jsonl_sha": sha, "generator": meta.get("generator"),
                           "manifest_sha256": meta.get("manifest_sha256"),
                           "carry": {"file": a.carry, "sha256": carry_sha, "run": a.carry_run} if a.carry else None,
                           "n": len(ev), "n_carried": n_car, "n_carried_inputs_changed": n_rej,
                           "n_to_judge": len(ev) - n_car + n_rej, "cases": ev},
                          ensure_ascii=False, indent=1).encode("utf-8")
        with open(os.path.join(a.out, "evidence.json"), "wb") as f:
            f.write(body)
        miss = [e["case_id"] for e in ev if e["revert_stmt"] is None or e["enclosing"] is None or e["target_function"] is None]
        print(f"증거 {len(ev)} 케이스 → {os.path.join(a.out, 'evidence.json')} sha256 {hashlib.sha256(body).hexdigest()[:12]}"
              f"; 원문 못 찾음 {len(miss)} {miss}")
        return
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
