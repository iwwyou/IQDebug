"""solc_resolution_check — 엔진이 고른 내부 호출 대상을 solc AST 의 해석과 대조한다 (2026-12-04 사용자 승인).

엔진은 solc AST 를 쓰지 않는다(대화형 파서가 증분으로 해석한다). 정적 의미론(오버로드·using-for·라이브러리 함수 선택)은
solc 가 정답이므로, 데이터셋 케이스를 다시 evaluate 하며 엔진이 실제로 부른 callee 를 기록하고 solc 가 같은 호출 지점에 묶은
선언과 비교한다. 예외 없이 **조용히 틀린** 선택(DECISIONS D2-25 의 EnumerableSet `contains` 같은 것)을 찾는 용도.

대조 단위
  호출 지점 = (실행 중인 함수가 속한 컨트랙트/라이브러리, 실행 중인 함수 이름, 호출 줄, 호출 이름)
  선택     = 호출된 함수의 시그니처 (이름, 표준 파라미터 타입들) — `Utils/TypeKey.canonical_type`
  virtual 함수는 엔진이 실행 시점의 override 를 부르고 solc 는 정적으로 보이는 선언을 가리키므로 소유자는 비교하지 않는다
  (override 는 시그니처가 같다). 소유자는 참고로만 적는다.
  엔진이 부르지 않은 호출(외부 호출·도달하지 않은 경로)은 대조 대상이 아니다.

판정
  match     — 엔진의 선택이 solc 의 선택과 같다
  mismatch  — 같은 호출 지점에서 solc 와 다른 함수를 불렀다 (= 정적 의미론 결손)
  unmatched — solc 쪽에 같은 호출 지점이 없다(줄·이름 대응 실패 — 도구 한계로 따로 센다)

사용: .venv/Scripts/python.exe evaluation/Dataset/solc_resolution_check.py [--cases DIR] [--ids FILE] [--out FILE]
출력: JSON 요약(+ mismatch·unmatched 목록). 직렬 실행(엔진 작업은 한 번에 하나).
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import traceback

R = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R))
sys.path.insert(0, str(R / "evaluation" / "Dataset"))

import f0_measure as F                      # noqa: E402
import solc_gate                            # noqa: E402
from Utils.TypeKey import canonical_type    # noqa: E402
from engine_values import for_engine        # noqa: E402

_SOLC_SUFFIX = re.compile(r"\s+(?:pointer|ref|slice)\b")


def _ptype(type_string: str) -> str:
    """solc typeString(`struct L.AddressSet storage pointer`) → 표준 형태. `pointer`·`ref`·`slice` 는 solc 표기 꼬리라 뗀다."""
    return canonical_type(_SOLC_SUFFIX.sub("", type_string or ""))


# ── solc 쪽 ─────────────────────────────────────────────────────────────────
def solc_ast(source: str, project) -> tuple[dict, dict, dict]:
    """({파일 이름: AST}, {파일 이름: 소스}, {src 의 파일 번호: 파일 이름}). 컴파일 오류면 예외."""
    main, sources, remap = project.bundle(source)
    specs = [s.strip() for t in sources.values() for s in solc_gate._PRAGMA.findall(solc_gate._blank_comments(t))]
    have = solc_gate.installed()
    ok = [v for v in have if all(solc_gate._satisfies(v, s) for s in specs)]
    if not ok:
        raise RuntimeError(f"no installed solc satisfies {sorted(set(specs))}")
    req = {"language": "Solidity", "sources": {n: {"content": t} for n, t in sources.items()},
           "settings": {"remappings": remap, "outputSelection": {"*": {"": ["ast"]}}}}
    with tempfile.TemporaryDirectory() as cwd:
        p = subprocess.run([have[max(ok)], "--standard-json"], input=json.dumps(req).encode("utf-8"),
                           capture_output=True, timeout=solc_gate.TIMEOUT, cwd=cwd)
    out = json.loads(p.stdout.decode("utf-8", "replace"))
    errs = [e for e in out.get("errors", []) if e.get("severity") == "error"]
    if errs:
        raise RuntimeError("solc: " + errs[0].get("message", "")[:200])
    return ({n: s["ast"] for n, s in out["sources"].items()}, sources,
            {s["id"]: n for n, s in out["sources"].items()})


def solc_calls(asts: dict, sources: dict, by_index: dict) -> dict:
    """{(컨트랙트, 함수, 줄, 호출 이름): {(이름, 파라미터 표준 타입 튜플)}} — FunctionCall 중 선언이 함수인 것."""
    decl = {}                                   # id → (노드, 소유 컨트랙트)

    def index(node, contract):
        if isinstance(node, dict):
            if node.get("nodeType") == "ContractDefinition":
                contract = node.get("name")
            if "id" in node:
                decl[node["id"]] = (node, contract)
            for v in node.values():
                index(v, contract)
        elif isinstance(node, list):
            for v in node:
                index(v, contract)

    for ast in asts.values():
        index(ast, None)

    line_cache = {}

    def line_of(src: str) -> int | None:
        start, _len, fidx = (int(x) for x in src.split(":"))
        name = by_index.get(fidx)
        if name is None:
            return None
        if name not in line_cache:
            line_cache[name] = sources[name].encode("utf-8")
        return line_cache[name][:start].count(b"\n") + 1

    out = collections.defaultdict(set)

    def walk(node, contract, func, stmt_line=None, def_line=None):
        if isinstance(node, dict):
            nt = node.get("nodeType")
            if nt and (nt.endswith("Statement") or nt in ("Return", "Break", "Continue")) and "src" in node:
                stmt_line = line_of(node["src"])     # 엔진 CFG 노드의 줄 = 문장 시작 줄(여러 줄에 걸친 문장)
            if nt == "ContractDefinition":
                contract = node.get("name")
            elif nt in ("FunctionDefinition", "ModifierDefinition"):
                func = node.get("name") or node.get("kind")
                def_line = line_of(node["src"])
            elif nt == "ModifierInvocation":
                stmt_line = def_line                  # modifier 인자 안의 호출 — 엔진은 함수 정의 줄에 기록한다
            elif nt == "FunctionCall":
                e = node.get("expression") or {}
                name = e.get("name") if e.get("nodeType") == "Identifier" else (
                    e.get("memberName") if e.get("nodeType") == "MemberAccess" else None)
                rid = e.get("referencedDeclaration")
                d = decl.get(rid)
                if name and d is not None and d[0].get("nodeType") == "FunctionDefinition":
                    ps = tuple(_ptype((p.get("typeDescriptions") or {}).get("typeString"))
                               for p in (d[0].get("parameters") or {}).get("parameters", []))
                    for ln in {line_of(node["src"]), stmt_line} - {None}:
                        out[(contract, func, ln, name)].add((d[0].get("name"), ps, d[1]))
            for v in node.values():
                walk(v, contract, func, stmt_line, def_line)
        elif isinstance(node, list):
            for v in node:
                walk(v, contract, func, stmt_line, def_line)

    for ast in asts.values():
        walk(ast, None, None)
    return out


def _repr_compatible(engine_t: str, solc_t: str) -> bool:
    """엔진 FunctionCFG.parameter_types 의 거친 표기와 solc 타입이 같은 타입을 가리키는가 — 엔진은 배열을 `array`, mapping 을
    `mapping`, 컨트랙트·인터페이스 타입을 `address` 로 적는다(2026-12-04 대조에서 확인한 표기 차이, 선택 오류 아님)."""
    if engine_t == solc_t:
        return True
    if engine_t == "array":
        return solc_t.endswith("]")
    if engine_t == "mapping":
        return solc_t.startswith("mapping(")
    if engine_t == "address":
        return (re.fullmatch(r"[A-Za-z_$][\w$]*", solc_t or "") is not None
                and solc_t not in ("bool", "string", "bytes") and not re.fullmatch(r"u?int\d*|bytes\d+", solc_t))
    return False


# ── 엔진 쪽 ─────────────────────────────────────────────────────────────────
class Recorder:
    """Engine.invoke_callee 를 감싸 (호출 지점 → 고른 callee) 를 모은다. 엔진 동작은 바꾸지 않는다."""

    def __init__(self):
        self.calls = collections.defaultdict(set)
        from Interpreter.Engine import Engine
        orig = Engine.invoke_callee
        rec = self

        def wrapped(eng, fcfg, arg_values, caller_env, *, kind, call_expr=None):
            try:
                cur = eng.an.current_target_function_cfg
                c_owner, c_func = eng._fcfg_owner(cur) if cur is not None else (None, None)
                node = getattr(eng, "_call_site_node", None)
                line = getattr(node, "src_line", None)
                name = getattr(fcfg, "function_name", None)
                ps = tuple(canonical_type(t) for t in (getattr(fcfg, "parameter_types", None) or []))
                callee_owner = eng._fcfg_owner(fcfg)[0]
                if line is not None:
                    rec.calls[(c_owner, c_func, line, name)].add((name, ps, callee_owner, kind))
            except Exception:                       # noqa: BLE001 — 기록 실패는 대조에서 빠질 뿐 엔진을 멈추지 않는다
                rec.calls[("?", "?", -1, "?")].add(("record-error", (), None, kind))
            return orig(eng, fcfg, arg_values, caller_env, kind=kind, call_expr=call_expr)

        self._orig = orig
        Engine.invoke_callee = wrapped

    def close(self):
        from Interpreter.Engine import Engine
        Engine.invoke_callee = self._orig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(R / "evaluation" / "Dataset" / "cases"))
    ap.add_argument("--ids", help="타깃 id 목록 파일(한 줄에 하나)")
    ap.add_argument("--out", default=str(R / "evaluation" / "Dataset" / "cases" / "_validate" / "solc_resolution.json"))
    a = ap.parse_args()
    import engine_api

    cases_dir = pathlib.Path(a.cases)
    tg = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"]
    by_id = {v["deps"]: (t, v) for t, v in tg.items()}
    ids = sorted(d.name for d in cases_dir.iterdir() if d.is_dir() and d.name in by_id)
    if a.ids:
        want = set(pathlib.Path(a.ids).read_text(encoding="utf-8").split())
        ids = [i for i in ids if i in want]
    recs = {r["target"]: r for r in F.selected_files()}

    tally = collections.Counter()
    mismatches, unmatched, errors = [], [], []
    t0 = time.time()
    for k, tid in enumerate(ids):
        target, info = by_id[tid]
        root = F.DEPS / info["deps"]
        source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
        try:
            asts, srcs, by_index = solc_ast(source, solc_gate.Project.load(str(root), tuple(info["exclude"])))
            sc = solc_calls(asts, srcs, by_index)
        except Exception as e:                      # noqa: BLE001
            errors.append({"id": tid, "stage": "solc", "error": f"{type(e).__name__}: {e}"[:300]})
            continue
        funcs = {f["definition_id"]: f for f in recs[target]["functions"]}
        for cf in sorted(cases_dir.joinpath(tid).glob("*.json")):
            case = json.loads(cf.read_text(encoding="utf-8"))
            f = funcs.get(case["definition_id"])
            if f is None:
                continue
            rec = Recorder()
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
                    s.analyze_source(source)
                    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
                    s.structure(contract=f["contract"], func=f["name"])
                    s.evaluate(for_engine(case["iqdebug"]), contract=f["contract"], func=f["name"])
            except Exception as e:                  # noqa: BLE001
                errors.append({"id": tid, "sig": f["sig"], "stage": "evaluate",
                               "error": f"{type(e).__name__}: {e}"[:300]})
            finally:
                rec.close()
            for key, chosen in rec.calls.items():
                if key[2] == -1:
                    tally["record_error"] += 1
                    continue
                truth, loose = sc.get(key), False
                if not truth:
                    # modifier 본문의 호출 — 엔진은 실행 중인 함수를 modifier 가 붙은 함수(와 그 컨트랙트)로 기록하고 solc 는
                    #   modifier(와 그 정의 컨트랙트)로 기록한다. 같은 컨트랙트·줄·호출 이름, 없으면 줄·호출 이름으로 맞춘다.
                    c, _f, ln, nm = key
                    ks = [k for k in sc if k[0] == c and k[2] == ln and k[3] == nm] or                          [k for k in sc if k[2] == ln and k[3] == nm]
                    truth = set().union(*(sc[k] for k in ks)) if ks else None
                    loose = bool(ks)
                if not truth:
                    tally["unmatched"] += 1
                    unmatched.append({"id": tid, "sig": f["sig"], "site": list(key),
                                      "engine": sorted(map(str, chosen))})
                    continue
                tsig = {(n, ps) for n, ps, _o in truth}
                for name, ps, owner, kind in chosen:
                    if (name, ps) in tsig:
                        tally["match_loose" if loose else "match"] += 1
                    elif any(n == name and len(p) == len(ps) and all(_repr_compatible(a, b) for a, b in zip(ps, p))
                             for n, p in tsig):
                        tally["match_repr"] += 1          # 같은 함수 — 엔진 파라미터 표기가 거칠 뿐
                    else:
                        tally["mismatch"] += 1
                        mismatches.append({"id": tid, "sig": f["sig"], "site": list(key), "kind": kind,
                                           "engine": [name, list(ps), owner],
                                           "solc": [[n, list(p), o] for n, p, o in sorted(truth)]})
        print(f"[{k + 1}/{len(ids)}] {tid} {time.time() - t0:.0f}s {dict(tally)}", flush=True)

    out = {"summary": {"targets": len(ids), **tally, "errors": len(errors), "sec": round(time.time() - t0)},
           "mismatches": mismatches, "unmatched": unmatched, "errors": errors}
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
