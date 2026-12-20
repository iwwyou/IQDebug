# -*- coding: utf-8 -*-
"""stmt_exec.py 를 고치지 않고 얹는다: 대상 함수의 본문이 감싼 계약이 아니라 **따로 배포된 라이브러리의 코드**에서 도는 때(외부 라이브러리의 public/external 함수를 DELEGATECALL 로 부름).
stmt_exec.py 는 본문이 대상 주소의 코드에 있다고 보므로 이런 함수에서는 멈춘다. 여기서는 멈출 자리를 라이브러리의 코드에서 정하고, "대상의 코드인가"를 라이브러리의 주소로 본다.
저장소는 DELEGATECALL 이라 그대로 대상 주소의 것이다(추적기의 getAddress 도 대상 주소를 준다). 본문이 대상 주소에 있으면 stmt_exec.py 와 같은 일을 한다.
라이브러리의 주소: 감싼 계약의 산출물이 적은 링크 자리(deployed_link_refs)를 배포된 코드에서 읽는다.
B-246 에서 문장의 시작을 정하는 자리 셋을 더 고쳤다(대상 함수가 아닌 곳을 포함해 전에는 쓰지 않고 세기만 했다. 이미 쓴 지점의 값은 바뀌지 않는다):
  (1) constant 를 계산하는 도중 컴파일러가 만든 보조 코드(소스 자리가 없거나 AST 가 없는 파일)를 다녀와도 이어진 것으로 본다.
  (2) constant 가 문장의 것이 아니라 modifier 의 인자이면 시작은 문장의 첫 명령이다. 두 자리의 높이는 늘 다르므로 AST 의 높이와 맞는 쪽이 하나로 정해진다.
  (3) 여러 함수에 붙은 modifier 의 문장은 함수마다 변수 목록이 다르므로 표의 이름을 "문장#함수"로 나눈다.
usage(저장소 뿌리): stmt_exec.py 와 같다. 결과의 판에 이 파일의 해시가 더 들어가므로 stmt_exec.py 의 결과와 한 폴더에 섞이지 않는다."""
import argparse, inspect, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import stmt_exec as SE      # noqa: E402
RE, C, CUR = SE.RE, SE.C, SE.CUR; AT = {}; _prepare, _function = SE.prepare, SE.function


def patched(f, *subs):
    s = inspect.getsource(f)
    for x, y in subs: assert s.count(x) == 1, (s.count(x), x); s = s.replace(x, y)
    exec(compile(s, "stmt_exec_lib." + f.__name__, "exec"), SE.__dict__)


patched(SE.events, ('mine = fr["code"] == T', 'mine = fr["code"] == CUR["code"]'),
        ('elif node is None: fr["const"] = None', 'elif node is None and rng and rng[2] in CUR["files"]: fr["const"] = None'),
        ('point(k, caps.get(k if fr.get("const") is None else fr["const"]), node,', 'point(k, (caps.get(k) if fr.get("const") is None else caps.get(fr["const"]), caps.get(k)), node,'))
patched(SE.point, ('    a = fr["act"]\n    if c is None:', '    a = fr["act"]; c, c1 = c\n    if c is None:'),
        ('    if not fit: n[', '    if not fit and c1 is not None and c1 is not c: fit = [o for o in opts if head + sum(map(size, o[0] + o[1])) == len(c1[1])]; c = c1 if fit else c; n["constant 가 modifier 의 인자임"] += bool(fit)\n    if not fit: n['),
        ('tab = CUR["tab"].setdefault(str(node["id"]), None); row = par + ret + (mid if own["id"] != fd["id"] else []) + loc', 'row = par + ret + (mid if own["id"] != fd["id"] else []) + loc; key = str(node["id"]); t0 = CUR["tab"].get(key); key = key if t0 is None or [x[0] for x in t0["vars"]] == [v["id"] for v in row] else "%s#%d" % (key, fd["id"]); tab = CUR["tab"].get(key)'),
        ('CUR["tab"][str(node["id"])] = {', 'CUR["tab"][key] = {'), ('ev.append([a["no"], node["id"], -1', 'ev.append([a["no"], node["id"] if key == str(node["id"]) else key, -1'))


def home(b, idx, fd, addr, code):
    """fd 의 본문이 있는 코드의 주소: 링크된 라이브러리의 함수면 그 주소, 아니면 대상 주소."""
    own = next(n for n in idx.by_id.values() if n["nodeType"] == "ContractDefinition" and any(m["id"] == fd["id"] for m in n["nodes"])); got = set()
    if own.get("contractKind") != "library" or fd["visibility"] not in ("public", "external"): return addr
    for a in b["arts"].values():
        if len(a["code"]) != len(code): continue
        for libs in (a.get("deployed_link_refs") or {}).values():
            got |= {"0x" + code[2 * r["start"]:2 * r["start"] + 40] for r in libs.get(own["name"]) or []}
    if len(got) > 1: raise RE.Bad("라이브러리의 주소가 여럿")
    return got.pop() if got else addr


def prepare(b, idx, code_map, addr):
    h = home(b, idx, AT["fd"], addr.lower(), AT["get"](addr)[2:].lower()); m = code_map if h == addr.lower() else AT["cmap"].match(AT["get"](h))
    if m is None: raise RE.Bad("본문이 있는 코드의 짝이 없음")
    _prepare(b, idx, m, addr); CUR["code"] = h; CUR["files"] = {SE.X._src(n)[2] for n in idx.by_id.values()}; AT["n"] = AT.get("n", 0) + (h != addr.lower())


def function(job, anvil, b, idx, cmap, case0, addr, fd, *rest):
    AT.update(cmap=cmap, fd=fd, get=lambda a: C.rpc(anvil.url, "eth_getCode", [a, "latest"])); return _function(job, anvil, b, idx, cmap, case0, addr, fd, *rest)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=("run",)); ap.add_argument("--out", required=True); ap.add_argument("--only"); ap.add_argument("--state", default="override"); a = ap.parse_args()
    SE.prepare, SE.function = prepare, function; SE.patch(); v0 = RE.version
    RE.version = lambda: {**v0(), "stmt_exec_lib.py": RE.sha(open(os.path.join(HERE, "stmt_exec_lib.py"), "rb").read())}; RE.run(a); print("본문이 라이브러리의 코드에 있던 함수", AT.get("n", 0))
