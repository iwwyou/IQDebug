# -*- coding: utf-8 -*-
"""Hardhat 의 console.log(W3b)의 준비: W1 의 시험 파일(읽음 판)을 그대로 쓰고, 볼 문장의 끝점에 console 을 부르는 문장을 넣는다. run.py --w3b 가 부른다.
볼 자리: 시간 실험과 같은 함수(timing/time_points.point)로 정한다(대상 본문의 루프 밖에서 마지막으로 실행된, 볼 변수가 있는 문장). 자리가 없는 함수는 0 으로 넣지 않고 까닭과 함께 따로 센다.
볼 때: 정본의 끝점(사용자 결정 2026-12-21)과 같다. 실제 실행이 그 문장에서 끝났으면(ended) 문장 앞에서 reads 를, 아니면 문장을 끝내는 세미콜론 뒤(after_insert)에서 after_reads 를 찍는다.
  뒤에 넣을 자리가 없으면 앞에서만 찍는다(before_only, 시간 하네스의 W3b 와 같음). 앞뒤 모두가 아니라 끝점 한쪽만 넣는다(사용자가 보려는 값은 끝점의 값이다). B-2026-12-15-292.
찍을 식: 시간 하네스(timing/instrument.py)와 같다. 배열·struct 전체(whole)는 console.logBytes(abi.encode(x)), mapping 을 품은 struct 는 찍을 수 있는 멤버만 함께 encode, 그런 멤버가 없으면 찍지 않는다.
  칸을 식으로 정할 수 없는 mapping 은 time_points 가 읽을 목록에서 이미 뺐다(left_out).
묶기: uint·enum·address·계약·bool·string 은 한 번의 console.log 에 넷까지, int·bytesN·bytes·통째는 하나씩(logInt·logBytes32·logBytes). 넷씩 묶어 컴파일되지 않으면(Stack too deep) 하나씩으로 다시 해 본다. console 의 import 는 파일마다 하나.
확인: 같은 소스를 forge 와 Hardhat 으로 돌려, 시험의 통과 여부가 넣기 전과 같고 찍힌 글이 두 도구에서 같은가."""
import json, pathlib, re, shutil, subprocess, sys, time
import gen as G
from project import B, V, Proj, sha      # noqa: F401
sys.path[:0] = [str(B / "timing")]
import time_points as TP      # noqa: E402
X = TP.X
CLI = B / "harness/work/node_modules/hardhat/dist/src/cli.js"
CONFIG = '''import {{ defineConfig }} from "hardhat/config";
export default defineConfig({{
  paths: {{ sources: "src", tests: {{ solidity: "test" }} }},
  solidity: {{ version: "{v}", path: "{p}", settings: {{ optimizer: {{ enabled: false }}, metadata: {{ bytecodeHash: "none" }} }} }},
}});
'''


WHY = {"no_baseline_run": "기준 실행이 없음", "no_body_statement_executed": "실행된 본문 문장이 없음", "only_in_loop": "루프 안에만 있음", "assembly_only": "assembly 만 있음", "no_variable": "볼 변수가 있는 문장이 없음"}


def point(fn, r):
    """→ ({file, line, side, offset, length, kind, wrap, after_insert, reads, left_out}, None) 또는 (None, 까닭). 시간 실험의 지점 파일과 같은 함수로 정한다."""
    p = TP.point(r, fn.c)
    if not p.get("point"):
        return None, WHY.get(p["reason"], p["reason"])
    side = "before" if p["ended"] else "before_only" if not p["after_insert"] else "after"
    s, ln = p["offset"]
    rel = p["point"]["file"]
    norm = pathlib.Path(V.NORM, fn.c["file"].split("/")[1], *rel.split("/")).read_bytes()      # time_points 가 빌드 사본과 같은지 확인한 바이트
    return {"file": rel, "line": p["point"]["line"], "side": side, "offset": s, "length": ln, "kind": p["kind"], "wrap": p["insert"] != "before", "stmt": norm[s:s + ln],
            "after_insert": p["after_insert"], "reads": p["after_reads"] if side == "after" else p["reads"], "left_out": p["left_out"]}, None


def what(x):
    """읽을 것 하나 → (console 에 넘길 식, 형식) 또는 (None, None). 통째 = 시간 하네스의 instrument.target 과 같다."""
    if x.get("whole"):
        m = x.get("members")
        e = x["var"] if m is None else ", ".join(f"{x['var']}.{n}" for n in m) or None
        return e, "whole" if e else None
    return x["expr"], (x["type"] or "").split()[0]


def calls(reads, step=4):
    """→ (console 을 부르는 문장들, 찍는 값의 수, 찍을 방법이 없는 변수)."""
    many, alone, miss = [], [], []
    for x in reads:
        e, t = what(x)
        if not e:
            miss.append(x["var"])
        elif t == "whole":
            alone.append(f"console.logBytes(abi.encode({e}));")
        elif t.startswith("uint") or t in ("bool", "string"):
            many.append(e)
        elif t == "enum":
            many.append(f"uint256({e})")
        elif t in ("address", "contract", "interface"):
            many.append(f"address({e})" if t != "address" else e)
        elif t.startswith("int"):
            alone.append(f"console.logInt(int256({e}));")
        elif t == "bytes":
            alone.append(f"console.logBytes({e});")
        elif t.startswith("bytes"):
            alone.append(f"console.logBytes32(bytes32({e}));")
        else:
            miss.append(x["var"])
    return [f"console.log({', '.join(many[i:i + step])});" for i in range(0, len(many), step)] + alone, len(many) + len(alone), miss


def edits(src, p):
    """지점 하나 → 넣을 글 [(위치, 차례, 글)]. 자리는 시간 하네스의 instrument 와 같다: 앞은 문장의 시작, 뒤는 문장을 끝내는 세미콜론 다음(after_insert).
    블록 밖의 한 문장(else if 등)은 문장과 넣은 글을 중괄호로 감싼다.
    차례 = 같은 위치에서 놓이는 차례: 0 문장 뒤에 찍는 글, 1 닫는 중괄호, 2 여는 중괄호, 3 문장 앞에 찍는 글(안쪽 지점의 글이 바깥 지점의 중괄호 안에 남는다)."""
    s, t = p["offset"], " ".join(p["calls"])
    e = s + p["length"]
    if p["wrap"] and p["kind"] not in ("IfStatement", "TryStatement"):      # 중괄호 없는 한 문장: 세미콜론까지 함께 감싼다
        e = src.index(b";", e - 1) + 1
    e = max(e, p["after_insert"] or 0)
    out = [(p["after_insert"], 0, f" {t}")] if p["side"] == "after" else [(s, 3, f"{t} ")]
    return out + ([(s, 2, "{ "), (e, 1, " }")] if p["wrap"] else [])


def put_in(src, pts):
    """한 파일에 여러 함수의 문장을 넣는다. 모든 위치는 원래 바이트의 것이고 뒤에서부터 넣으므로 겹쳐도(한 지점이 다른 지점의 문장 안) 어긋나지 않는다. 줄 번호는 바뀌지 않는다.
    두 케이스의 지점·볼 때·찍는 글이 모두 같으면 한 번만 넣는다(중괄호를 짝 단위로 다룬다)."""
    one = {}
    for p in pts:
        if src[p["offset"]:p["offset"] + p["length"]] != p["stmt"]:
            raise SystemExit(f"지점의 문장이 준비 사본과 다르다: {p['file']}:{p['line']}")
        one.setdefault((p["offset"], p["length"], p["side"], tuple(p["calls"])), p)
    xs = [x for _, p in sorted(one.items()) for x in edits(src, p)]
    for at, _, t in sorted(xs, key=lambda x: x[:2], reverse=True):
        src = src[:at] + t.encode() + src[at:]
    return src


def target(P, fns, rows, read, low, base, save):
    todo, src = {}, {}
    for k, (fn, ref, r) in fns.items():
        if not read[k]["way"]:
            continue
        pt, why = point(fn, r)
        if not pt:
            rows[k]["W3b"] = {"볼 자리": None, "까닭": why}
            continue
        cs, n, miss = calls(pt["reads"])
        rows[k]["W3b"] = {"볼 자리": {"파일": pt["file"], "줄": pt["line"], "볼 때": pt["side"]}, "찍는 값": n, "찍을 방법이 없는 변수": miss, **({"읽을 목록에서 뺀 mapping": len(pt["left_out"])} if pt["left_out"] else {})}
        if not cs:
            rows[k]["W3b"]["까닭"] = "찍을 수 있는 값이 없음"
            continue
        todo[k] = dict(pt, calls=cs)
    P.clear()
    for k in todo:
        f, x = f"F{k}_{read[k]['way']}", read[k]["x"]
        P.place(f, {f"test/{f}.t.sol": x["test"], **({f"src/prep/{f}.sol": x["host"]} if x["host"] else {})})
    if not todo:
        return
    P.build()
    before = P.test("PrepTest", "test_debug", trace=False)
    for p in {q["file"] for q in todo.values()}:
        src[p] = (P.d / "src" / p).read_bytes()
    has = {p: "console" in (P.T.u.out["sources"][p]["ast"].get("exportedSymbols") or {}) for p in src}      # 이미 console 을 import 한 파일

    def write():
        for p, b in src.items():
            pts = [q for q in todo.values() if q["file"] == p]
            (P.d / "src" / p).write_bytes(put_in(b, pts) + (b'\nimport {console} from "forge-std/console.sol";\n' if pts and not has[p] else b""))
    try:
        while todo:                                     # 컴파일되지 않으면 그 줄의 함수를 하나씩으로 나누고, 그래도 안 되면 뺀다
            write()
            q = P.forge("build", "--offline")
            if q.returncode == 0:
                break
            log = q.stdout + q.stderr
            hit = set()
            for blk in re.split(r"\n(?=Error)", log):
                if not blk.lstrip().startswith("Error"):
                    continue
                for m in re.finditer(r"--> src/([^\n:]+):(\d+):", blk):
                    for k, p in todo.items():
                        fd = fns[k][0].fd
                        a, l, _ = map(int, fd["src"].split(":"))
                        one = src[p["file"]][:a].count(b"\n") + 1
                        if p["file"] == m[1] and one <= int(m[2]) <= one + src[p["file"]][a:a + l].count(b"\n"):
                            hit.add(k)
            for k in hit or list(todo):
                split = calls(todo[k]["reads"], 1)[0]
                if todo[k]["calls"] != split:
                    todo[k]["calls"] = split
                else:
                    del todo[k]
                    rows[k]["W3b"]["까닭"] = "넣으면 컴파일되지 않음: " + " ".join((re.search(r"Error[^\n]*", log) or [""])[0].split())[:160]
        if not todo:
            return
        P.sec["W3b 빌드"] += 0
        left = {f"F{k}_{read[k]['way']}": k for k in todo}
        for t in list(P.live):
            if t not in left:
                P.clear(t)
        mine = P.test("PrepTest", "test_debug", trace=False)
        hh = P.d / "hh"
        shutil.rmtree(hh, ignore_errors=True)
        shutil.copytree(P.d / "src", hh / "src", ignore=shutil.ignore_patterns("Prep.sol"))
        shutil.copytree(P.d / "test", hh / "test")
        shutil.copytree(P.d / "lib/forge-std/src", hh / "deps/forge-std")
        (hh / "remappings.txt").write_text("forge-std/=deps/forge-std/\n" + "".join(m + "\n" for m in P.maps), encoding="utf-8")
        (hh / "src/remappings.txt").unlink(missing_ok=True)
        (hh / "package.json").write_text('{"name":"t","private":true,"type":"module"}', encoding="utf-8")
        (hh / "hardhat.config.mjs").write_text(CONFIG.format(v=P.solc, p=V.C.solc_path(P.solc)), encoding="utf-8")
        t0 = time.perf_counter()
        q = subprocess.run(["node", str(CLI), "test", "solidity", "-vv", "--config", "hardhat.config.mjs"], cwd=hh, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        P.sec["Hardhat"] += time.perf_counter() - t0
        out = re.sub(r"\x1b\[[0-9;]*m", "", q.stdout)
        got = {}
        for blk in re.split(r"\n(?=\s*test/F\d+_)", out[out.find("Running Solidity tests"):]):
            m = re.match(r"\s*test/(F\d+_\w+)\.t\.sol:PrepTest", blk)
            if m and m[1] not in got:
                got[m[1]] = blk
        for f, k in left.items():
            row, a = rows[k]["W3b"], mine.get(f)
            row["셈"] = {"원본에 넣은 문장": len(todo[k]["calls"]), "원본에 넣은 import": 0 if has[todo[k]["file"]] else 1, "고친 원본 파일": 1}
            logs = [l.strip() for l in (a or {}).get("decoded_logs") or []]
            row["찍힌 글"] = logs[-8:]
            b = got.get(f)
            if a is None or (before.get(f) or {}).get("status") != a["status"]:
                row["확인"] = "넣은 뒤 forge 의 결과가 달라짐"
            elif b is None:
                row["확인"] = "Hardhat: " + " ".join((q.stderr or out)[-300:].split())[:200]
            elif ("✔" in b) != (a["status"] == "Success"):
                row["확인"] = "Hardhat 의 통과 여부가 다름"
            else:
                L = [l.strip() for l in b.splitlines()]
                it = iter(L)
                row["확인"] = "같음" if logs and all(any(x == y for y in it) for x in logs) else "찍힌 글이 다름" if logs else "찍힌 글이 없음"
            save(rows[k], f"F{k}_console", {".txt": f"{todo[k]['file']}:{todo[k]['line']} {todo[k]['side']}\n" + "\n".join(todo[k]["calls"]) + "\n"})
    finally:
        for p, b in src.items():
            (P.d / "src" / p).write_bytes(b)
        P.clear()
