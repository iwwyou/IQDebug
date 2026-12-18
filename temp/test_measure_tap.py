"""측정 장치(evaluation/measure/common.py 의 HeldTap)가 이 엔진에서 도는가 (2026-12-19, LOG_impl I-193).
장치는 엔진의 안쪽 함수를 밖에서 감싼다. 엔진의 함수 모양이 바뀌면 기록(run_iq.py record)만 실패하고 다른 시험에는 드러나지 않는다.
1. 감싸도 결과가 같고, 사라진 쓰기와 되풀이한 호출이 0 이며, 여섯 자리를 모두 감싼다.
2. 갈래마다(lost_write, lost_pointer, repeat, lost_push) 한 번 이상 실제로 들여다본다 — 0 이면 엔진의 안쪽 이름이 바뀌어 조용히 멈춘 것이다.
3. 갈래마다 일부러 잃게(되풀이하게) 하면 잡는다.
lost_push 는 push 가 쓰기 길을 지나지 않는 v18 까지의 갈래다. v19 에서는 push·pop 을 lost_write 가 본다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_measure_tap.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import collections, contextlib, dataclasses, io, json, os, sys
ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "evaluation", "measure"), ROOT]
import common as M                                     # noqa: E402
H = """contract C {
    struct P {
        uint256 n;
        uint256[] xs;
    }
    uint256 public out;
    uint256[] arr;
    uint256[][] nest;
    P[] ps;
    mapping(uint256 => uint256[]) m;
    function bump() internal returns (uint256) {
        arr.push(1);
        return arr.length;
    }
    function make(uint256 v) internal pure returns (P memory p) {
        p.n = v;
    }
"""
T = {"push(호출)": "arr.push(bump());\nout = arr[0];", "push()·pop": "delete arr;\narr.push();\narr.push(2);\narr.pop();\nout = arr.length;",
     "모르는 index 의 배열": "delete nest;\nnest.push();\nnest.push();\nrequire(i <= 1);\nnest[i].push(bump());\nnest[i].pop();\nout = nest[0].length;",
     "모르는 키의 배열": "m[i].push(bump());\nm[i].pop();\nout = m[1].length;",
     "빠진 칸의 안쪽 배열": "delete ps;\nps.push();\nP storage p = ps[0];\nps.pop();\np.xs.push(bump());\np.n = bump();\nps.push();\nout = ps[0].xs.length;",
     "어느 칸인지 모르는 참조": "delete ps;\nps.push();\nps.push();\nrequire(i <= 1);\nP storage p = ps[i];\nps.pop();\np.xs.push(bump());\np.xs.pop();\np.n = bump();\ndelete p.xs;\nout = ps[0].n;",
     "후보가 둘인 참조": "uint256[] storage q = i > 3 ? arr : nest[0];\nq.push(bump());\nout = arr.length;", "struct 를 push": "ps.push(make(bump()));\nout = ps[ps.length - 1].n;",
     "호출이 돌려준 값의 칸": "P memory p = make(3);\np.xs = new uint256[](bump());\np.n = bump();\nout = p.n;", "delete 와 대입": "arr = nest[0];\ndelete nest[i];\nnest[0] = arr;\nout = nest[0].length;"}

OLD = ("빠진 칸의 안쪽 배열", "어느 칸인지 모르는 참조", "struct 를 push")     # v18 까지의 엔진이 오류로 거부한다(떠 있는 참조 I90, 이름 있는 반환의 안쪽 배열 I86)


def run(body, tap, before=None, after=None):
    """before·after = HeldTap 을 끼우기 전·후에 엔진을 일부러 망가뜨리는 함수(ps, box). box["held"] 로 장치에 닿는다."""
    import engine_api
    from Dependencies.main import slice_solidity
    src = H + "    function f(uint256 i) public {\n" + "\n".join("        " + x for x in body.split("\n")) + "\n    }\n}\n"
    box = {}
    with M.Patches() as ps, contextlib.redirect_stdout(io.StringIO()):
        if before:
            before(ps, box)
        held = box["held"] = M.HeldTap(ps) if tap else None
        if after:
            after(ps, box)
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func="f")
        ev = s.evaluate({}, contract="C", func="f")
    return M.canon_text(json.loads(json.dumps(dataclasses.asdict(ev), ensure_ascii=False, default=str))), held


def swap(env, want):
    """환경의 객체를 사본으로 바꾼다 — 부른 함수가 바꿔 끼운 것처럼."""
    from Utils.Helper import VariableEnv
    for x in [x for x in env or {} if want(x)]:
        env[x] = VariableEnv.copy_single_variable(env[x])


STATE = ("arr", "nest", "m", "ps")


def lose_write(ps, box):
    """칸을 찾은 뒤 쓰기를 마치기 전에 상태변수를 바꿔 끼운다."""
    from Interpreter.Semantics.Update import Update

    def make(orig):
        def w(up, *a, **k):
            swap(up._resolved[1], lambda x: x in STATE)
            return orig(up, *a, **k)
        return w
    ps.wrap(Update, "flush_resolved_write", make)


def lose_pointer(ps, box):
    """담는 객체를 찾은 뒤 오른쪽을 계산하는 동안 호출이 있었고 그 객체가 바뀌었다."""
    from Interpreter.Engine import Engine

    def make(orig):
        def w(eng, rexpr, proto, variables):
            v = orig(eng, rexpr, proto, variables)
            box["held"].gen += 1
            swap(variables, lambda x: x.startswith("@heap"))
            return v
        return w
    ps.wrap(Engine, "_memory_value", make)


def lose_push(ps, box):
    """push 가 배열을 잡은 뒤 호출이 그 배열을 바꿔 끼웠다."""
    from Interpreter.Semantics.Evaluation import Evaluation

    def make(orig):
        def w(ev, expr, variables, callerObject=None, callerContext=None):
            if getattr(expr, "member", None) == "push" and getattr(ev, "_call_args", None):
                box["held"].gen += 1
                swap(variables, lambda x: x in STATE)
            return orig(ev, expr, variables, callerObject, callerContext)
        return w
    ps.wrap(Evaluation, "evaluate_member_access_context", make)


def twice(ps, box):
    """같은 호출식을 두 번 실행한다."""
    from Interpreter.Engine import Engine

    def make(orig):
        def w(eng, fcfg, args, env, *, kind, call_expr=None):
            orig(eng, fcfg, args, env, kind=kind, call_expr=call_expr)
            return orig(eng, fcfg, args, env, kind=kind, call_expr=call_expr)
        return w
    ps.wrap(Engine, "invoke_callee", make)


def main():
    from Interpreter.Semantics.Storage import Storage
    new = hasattr(Storage, "resize")                   # v19 — push·pop 이 쓰기 길을 지난다
    bad, n, looked = [], 0, collections.Counter()
    for name, body in T.items():
        if not new and name in OLD:
            continue
        plain, _ = run(body, False)
        got, held = run(body, True)
        looked += held.looked
        r = held.result()
        n += 1
        if got != plain or r["lost"] or r["repeat"] or len(r["probes"]) != 6:
            bad.append((name, "결과가 같은가", got == plain, r))
    KINDS = {"lost_write", "lost_pointer", "repeat"} | (set() if new else {"lost_push"})
    n += 1
    if {k for k, v in looked.items() if v} != KINDS:
        bad.append(("들여다본 횟수", dict(looked), "있어야 하는 것", sorted(KINDS)))
    SPOIL = [("lost_write", "delete 와 대입", lose_write, None), ("lost_pointer", "호출이 돌려준 값의 칸", lose_pointer, None), ("repeat", "push(호출)", None, twice)]
    SPOIL += [("lost_write", x, lose_write, None) for x in ("모르는 index 의 배열", "모르는 키의 배열")] if new else [("lost_push", "push(호출)", lose_push, None)]
    for kind, name, before, after in SPOIL:
        _, held = run(T[name], True, before, after)
        n += 1
        if not any(k[0] == kind for k in held.sites):
            bad.append((name, "잃은 것을 잡지 못했다", kind, held.result()))
    for b in bad:
        print("FAIL", *b)
    print("%d 가운데 %d 통과" % (n, n - len(bad)), dict(looked), "PASSED" if not bad else "FAILED")
    sys.exit(bool(bad))


main()
