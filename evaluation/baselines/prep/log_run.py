# -*- coding: utf-8 -*-
"""Hardhat 의 console.log(W3b)의 준비: W1 의 시험 파일(읽음 판)을 그대로 쓰고, 볼 문장 바로 앞에 console 을 부르는 문장을 넣는다. run.py --w3b 가 부른다.
볼 자리: 시간 실험의 "첫 관찰"과 같은 규칙(대상 본문의 루프 밖에서 마지막으로 실행된, 볼 변수가 있는 문장. timing/time_points.py). 자리가 없는 함수는 0 으로 넣지 않고 까닭과 함께 따로 센다.
묶기: uint·enum·address·계약·bool·string 은 한 번의 console.log 에 넷까지, int·bytesN·bytes 는 하나씩(logInt·logBytes32·logBytes). 넷씩 묶어 컴파일되지 않으면(Stack too deep) 하나씩으로 다시 해 본다. console 의 import 는 파일마다 하나.
확인: 같은 소스를 forge 와 Hardhat 으로 돌려, 시험의 통과 여부가 넣기 전과 같고 찍힌 글이 두 도구에서 같은가."""
import json, re, shutil, subprocess, sys, time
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


def point(fn, r):
    """→ ({file, line, offset, insert, reads}, None) 또는 (None, 까닭)."""
    T, body, src = fn.T, {}, fn.T.u.out["sources"]
    names = {v["id"]: k for k, v in src.items()}
    rel = names[int(fn.fd["src"].split(":")[2])]
    for n, lp, par in TP.walk(fn.fd["body"]):
        if n.get("nodeType") in X.STMT_TYPES:
            s, ln, _ = X._src(n)
            body[f"{rel}:{s}:{ln}"] = (n, lp or n["nodeType"] in TP.LOOPS, par)
    seq = [s for s in r["statements"] if s["id"] in body]
    if not seq:
        return None, "실행된 본문 문장이 없음"
    see = [s for s in seq if TP.seen(T, body[s["id"]][0])]
    out = [s for s in see if not body[s["id"]][1]]
    if not out:
        return None, "루프 안에만 있음" if see else "assembly 만 있음" if all(body[s["id"]][0]["nodeType"] == "InlineAssembly" for s in seq) else "볼 변수가 있는 문장이 없음"
    n, _, par = body[out[-1]["id"]]
    s, ln, _ = X._src(n)
    norm = (V.NORM / fn.c["file"].split("/")[1] / rel).read_bytes() if hasattr(V.NORM, "joinpath") else open(f"{V.NORM}/{fn.c['file'].split('/')[1]}/{rel}", "rb").read()
    return {"file": rel, "line": norm[:s].count(b"\n") + 1, "offset": s, "length": ln, "wrap": par["nodeType"] not in TP.BLOCKS, "reads": TP.reads(T, n, norm)}, None


def calls(reads, step=4):
    """→ (console 을 부르는 문장들, 찍는 값의 수, 찍을 방법이 없는 변수)."""
    many, alone, miss = [], [], []
    for x in reads:
        e, t = x["expr"], (x["type"] or "").split()[0]
        if not e:
            miss.append(x["var"])
        elif t.startswith("uint") or t in ("bool", "string"):
            many.append(e)
        elif t == "enum":
            many.append(f"uint256({e})")
        elif t in ("address", "contract", "interface"):
            many.append(f"address({e})" if t != "address" else e)
        elif t.startswith("int"):
            alone.append(f"console.logInt({e});")
        elif t == "bytes":
            alone.append(f"console.logBytes({e});")
        elif t.startswith("bytes"):
            alone.append(f"console.logBytes32({e});")
        else:
            miss.append(x["var"])
    return [f"console.log({', '.join(many[i:i + step])});" for i in range(0, len(many), step)] + alone, len(many) + len(alone), miss


def put_in(src, pts):
    """한 파일에 여러 함수의 문장을 넣는다(뒤에서부터). 줄 번호는 바뀌지 않는다."""
    ends = {}
    for p in pts:
        ends.setdefault((p["offset"], p["length"], p["wrap"]), []).extend(c for c in p["calls"] if c not in ends.get((p["offset"], p["length"], p["wrap"]), []))
    for (s, ln, wrap), cs in sorted(ends.items(), reverse=True):
        t = " ".join(cs).encode()
        src = src[:s] + (b"{ " if wrap else b"") + t + b" " + src[s:s + ln] + (b" }" if wrap else b"") + src[s + ln:]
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
        rows[k]["W3b"] = {"볼 자리": {"파일": pt["file"], "줄": pt["line"]}, "찍는 값": n, "찍을 방법이 없는 변수": miss}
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
            save(rows[k], f"F{k}_console", {".txt": f"{todo[k]['file']}:{todo[k]['line']}\n" + "\n".join(todo[k]["calls"]) + "\n"})
    finally:
        for p, b in src.items():
            (P.d / "src" / p).write_bytes(b)
        P.clear()
