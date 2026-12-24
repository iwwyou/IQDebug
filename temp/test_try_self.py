# -*- coding: utf-8 -*-
"""(2026-12-18, KNOWN_ISSUES I76, 설계 runlogs/I-2026-12-18-186/DESIGN_V19.md) try 의 두 길 — 성공 쪽은 호출한 뒤, 실패 쪽은 인자까지 계산하고 부르기 직전의 상태다.
본문을 실행하는 try: this.f(), 자기 캐스트, 라이브러리 public 함수. 각 경우는 함수 하나이고 결과를 상태변수 out 에 쓴다. 값 = 엔진의 출구 구간이 정확히 그 값, (a, b) = 그 구간,
None = 되돌림(출구 ⊥). 실제 값(EVM)은 구간에 들어야 한다.
  test_try_self.py --forge FILE    같은 계약을 실제 EVM 에서 돌리는 시험 파일을 만든다
  test_try_self.py --evm LOG       그 출력의 실제 값이 엔진 구간에 드는지까지 본다"""
import contextlib, io, os, re, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HEAD = """interface ISelf {
    function bad(uint256 a) external returns (uint256);
}
library L {
    function add(uint256[] storage a, uint256 x) public returns (uint256) {
        a.push(7);
        require(x > 10, "small");
        return a.length;
    }
}
contract C {
    using L for uint256[];
    struct P {
        uint256 x;
        uint256 y;
    }
    uint256 public out;
    uint256 s;
    uint256 t;
    mapping(uint256 => uint256) m;
    uint256[] arr;
    P p;
    modifier once(uint256 a) {
        try this.bad(a) returns (uint256 r) {
            t = r;
        } catch {
            t = 50;
        }
        _;
    }
    function bad(uint256 a) external returns (uint256) {
        s = 7;
        require(a > 10, "small");
        return 1;
    }
    function bare(uint256 a) external {
        s = 7;
        require(a > 10);
    }
    function good(uint256 a) external returns (uint256) {
        s = a;
        return a + 1;
    }
    function two(uint256 a) external returns (uint256, uint256) {
        s = 8;
        require(a > 10);
        return (a, 2);
    }
    function writes(uint256 a) external {
        s = 7;
        m[1] = 8;
        arr.push(9);
        p.x = 10;
        delete p.y;
        require(a > 10);
    }
    function divide(uint256 a) external returns (uint256) {
        s = 7;
        return 100 / a;
    }
    function outer(uint256 a) external returns (uint256) {
        s = 20;
        return this.bad(a) + s;
    }
    function catches(uint256 a) external returns (uint256) {
        t = 3;
        try this.bad(a) returns (uint256 r) {
            return r;
        } catch {
            return 9;
        }
    }
    function down(uint256 a) public returns (uint256) {
        s = s + 1;
        if (a == 0) {
            return 0;
        }
        try this.down(a - 1) returns (uint256 r) {
            return r + 1;
        } catch {
            return 99;
        }
    }
    function bump() internal returns (uint256) {
        s = 5;
        return 3;
    }
    function boom(uint256 a) internal returns (uint256) {
        s = 6;
        require(a > 100);
        return a;
    }
    function paid(uint256 a) external payable returns (uint256) {
        s = 7;
        require(a > 10);
        return msg.value + 1;
    }
    function unpaid(uint256 a) external returns (uint256) {
        return this.paid(a) + s;
    }
    function who() external view returns (uint256) {
        require(msg.sender == address(this));
        return 4;
    }
"""
CATCH = "catch {"
#  이름: (함수 본문, 머리의 덧붙임, {a: 기대값})   a = 정수 또는 (하, 상)
T = {
    "basic": ("s = 1;\ntry this.bad(a) returns (uint256 r) {\nout = r * 1000 + s;\n} catch {\nout = 2000 + s;\n}", "", {3: 2001, 20: (1007, 2001), (5, 15): (1007, 2001)}),
    "after": ("s = 1;\ntry this.bad(a) {\n} catch {\n}\nout = s;", "", {3: 1, 20: (1, 7), (5, 15): (1, 7)}),
    "good": ("s = 1;\ntry this.good(a) returns (uint256 r) {\nout = r;\n} catch {\nout = s;\n}", "", {3: (1, 4)}),
    "reads": ("s = 1;\ntry this.bad(a) {\ns = s + 100;\n} catch {\ns += 1;\n}\nout = s;", "", {3: 2, 20: (2, 107)}),
    "bare_all": ("s = 1;\ntry this.bare(a) {\nout = s;\n} catch {\nout = 60 + s;\n}", "", {3: 61}),
    "all_kinds": ("m[1] = 1;\np.x = 2;\np.y = 3;\nuint256 n = arr.length;\ntry this.writes(a) {\nout = 1;\n} catch {\nout = m[1] * 1000 + p.x * 100 + p.y * 10 + (arr.length - n);\n}", "", {3: 1230}),
    "pushed": ("uint256 n = arr.length;\ntry this.writes(a) {\n} catch {\n}\nout = arr.length - n;", "", {3: 0}),
    "arg_keeps": ("s = 1;\ntry this.bad(bump()) returns (uint256 r) {\nout = r;\n} catch {\nout = s;\n}", "", {0: 5}),
    "arg_reverts": ("s = 1;\ntry this.bad(boom(a)) returns (uint256 r) {\nout = r;\n} catch {\nout = s;\n}", "", {3: None}),
    "arg_div": ("try this.bad(100 / a) returns (uint256 r) {\nout = r;\n} catch {\nout = 2;\n}", "", {0: None, 50: 2}),
    "nested_call": ("s = 1;\ntry this.outer(a) returns (uint256 r) {\nout = r;\n} catch {\nout = s;\n}", "", {3: 1, 20: (1, 21)}),
    "nested_try": ("s = 1;\nt = 1;\ntry this.catches(a) returns (uint256 r) {\nout = r * 100 + s * 10 + t;\n} catch {\nout = 1;\n}", "", {3: (1, 913)}),
    "try_in_try": ("s = 1;\ntry this.good(4) returns (uint256 r) {\ntry this.bad(a) {\nout = 1;\n} catch {\nout = s * 10 + r;\n}\n} catch {\nout = 45;\n}", "", {3: 45}),
    "try_in_catch": ("s = 1;\ntry this.bad(a) {\nout = 1;\n} catch {\ntry this.bad(a) {\nout = 2;\n} catch {\nout = s + 30;\n}\n}", "", {3: 31}),
    "twice": ("s = 1;\ntry this.bad(a) {\n} catch {\ns = s + 1;\n}\ntry this.bad(a) {\n} catch {\ns = s + 1;\n}\nout = s;", "", {3: 3}),
    "loop_fail": ("s = 0;\nfor (uint256 i = 0; i < 3; i++) {\ntry this.bad(a) {\ns = 500;\n} catch {\ns = s + 1;\n}\n}\nout = s;", "", {3: "loop"}),
    "loop_mixed": ("uint256 k = 0;\nfor (uint256 i = 0; i < 4; i++) {\ntry this.bad(i * 6) {\nk = k + 10;\n} catch {\nk = k + 1;\n}\n}\nout = k;", "", {0: "loop"}),
    "loop_zero": ("s = 2;\nfor (uint256 i = 0; i < a; i++) {\ntry this.bad(1) {\ns = 500;\n} catch {\ns = 3;\n}\n}\nout = s;", "", {0: 2, (0, 2): (2, 3)}),
    "loop_break": ("s = 2;\nwhile (true) {\ntry this.bad(a) {\nout = 1;\nbreak;\n} catch {\nout = s + 40;\nbreak;\n}\n}", "", {3: 42}),
    "in_if": ("s = 1;\nout = 5;\nif (a < 10) {\ntry this.bad(a) {\nout = 1;\n} catch {\nout = s + 70;\n}\n}", "", {3: 71, 30: 5}),
    "in_modifier": ("out = t;", "once(a)", {3: 50}),
    "err": ("s = 1;\ntry this.bad(a) {\nout = 1;\n} catch Error(string memory q) {\nout = s + 80;\n}", "", {3: 81}),
    "err_bare": ("s = 1;\ntry this.bare(a) {\nout = 1;\n} catch Error(string memory q) {\nout = s + 80;\n}", "", {3: "wide"}),
    "panic": ("s = 1;\ntry this.divide(a) returns (uint256 r) {\nout = r;\n} catch Panic(uint256 q) {\nout = s + 90;\n}", "", {0: 91}),
    "bytes_": ("s = 1;\ntry this.bad(a) {\nout = 1;\n} catch (bytes memory q) {\nout = s + 85;\n}", "", {3: 86}),
    "many": ("s = 1;\ntry this.bare(a) {\nout = 1;\n} catch Error(string memory q) {\nout = s + 10;\n} catch Panic(uint256 q) {\nout = s + 20;\n} catch (bytes memory q) {\nout = s + 30;\n}", "", {3: (11, 31)}),
    "cast": ("s = 1;\ntry ISelf(address(this)).bad(a) returns (uint256 r) {\nout = r;\n} catch {\nout = s + 2;\n}", "", {3: 3}),
    "lib": ("uint256 n = arr.length;\ntry L.add(arr, a) returns (uint256 r) {\nout = 1;\n} catch {\nout = 2 + arr.length - n;\n}", "", {3: 2}),
    "lib_using": ("uint256 n = arr.length;\ntry arr.add(a) returns (uint256 r) {\nout = 1;\n} catch {\nout = 2 + arr.length - n;\n}", "", {3: 2}),
    "two_returns": ("s = 1;\ntry this.two(a) returns (uint256 x, uint256 y) {\nout = x * 10 + y;\n} catch {\nout = s;\n}", "", {3: 1, 20: (1, 202)}),
    "shadow": ("s = 1;\ntry this.good(a) returns (uint256 s) {\nout = s;\n} catch {\ns = 9;\n}\nout = out * 100 + s;", "", {3: "wide"}),
    "shadow_two": ("s = 1;\ntry this.two(a) returns (uint256 s, uint256 y) {\nout = s + y;\n} catch {\ns = s + 5;\nout = 0;\n}\nout = out + s;", "", {3: 6}),
    "sender": ("try this.who() returns (uint256 r) {\nout = r;\n} catch {\nout = 1;\n}", "", {3: (1, 4)}),
    # ── 옵션을 붙인 자기 호출(I81) — 잔고가 0 이면 {value: 0}, 그 밖은 보낼 돈이 없어 되돌려진다
    "gas_option": ("s = 1;\ntry this.bad{gas: 100000}(a) returns (uint256 r) {\nout = r;\n} catch {\nout = s + 3;\n}", "", {3: 4, 20: (1, 4)}),
    "gas_plain": ("s = 1;\nout = this.bad{gas: 100000}(a) * 10;\nout = out + s;", "", {3: None, 20: 17}),
    "value_zero": ("s = 1;\nout = this.paid{value: 0, gas: 100000}(a) * 10 + s;", "", {20: "wide"}),
    "value_seen": ("s = 1;\ntry this.paid{value: 5}(20) returns (uint256 r) {\nout = r;\n} catch {\nout = 60;\n}", "", {3: (6, 60)}),
    "value_reset": ("s = 1;\nout = this.unpaid(a);", "", {20: 2}),
    # ── catch 의 파라미터(I80) — 절 안에서만 보이고, 같은 이름의 상태변수를 건드리지 않는다
    "catch_shadow": ("s = 1;\ntry this.bad(a) {\nout = 1;\n} catch (bytes memory s) {\nout = s.length > 0 ? 5 : 6;\n}\nout = out * 10 + s;", "", {3: (51, 61)}),
    "catch_same_name": ("s = 1;\nt = 4;\ntry this.bad(a) {\nout = 1;\n} catch Error(string memory t) {\ns = s + 1;\nout = this.good(s);\n} catch Panic(uint256 t) {\nout = t;\n} catch (bytes memory t) {\nout = 3;\n}\nout = t;", "", {3: 4}),
    "catch_panic_value": ("try this.divide(a) returns (uint256 r) {\nout = r;\n} catch Panic(uint256 q) {\nout = q;\n}", "", {0: "wide"}),
    "recursive": ("s = 0;\nout = down(a);", "", {2: "wide"}),
}


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def ind(body):
    out, d = [], 2
    for ln in body.split("\n"):
        d -= ln.startswith("}")
        out.append("    " * d + ln)
        d += ln.endswith("{")
    return "\n".join(out)


def src_of(names):
    return HEAD + "".join("    function f_%s(uint256 a) external%s {\n%s\n    }\n" % (n, " " + T[n][1] if T[n][1] else "", ind(T[n][0])) for n in names) + "}\n"


SRC = src_of(T)
pts = lambda a: (a, a) if isinstance(a, int) else a
if "--forge" in sys.argv:
    calls = "".join('        run(%d, abi.encodeWithSignature("f_%s(uint256)", %d), %d);\n' % (i, n, x, x) for i, n in enumerate(T) for a in T[n][2] for x in range(pts(a)[0], pts(a)[1] + 1))
    open(sys.argv[sys.argv.index("--forge") + 1], "w", encoding="utf-8").write("// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n" + SRC + """contract TryTest {
    event OK(uint256 i, uint256 a, uint256 v);
    event REVERT(uint256 i, uint256 a);
    function run(uint256 i, bytes memory d, uint256 a) internal {
        C c = new C();
        (bool ok, ) = address(c).call(d);
        if (ok) emit OK(i, a, c.out());
        else emit REVERT(i, a);
    }
    function test_all() external {
""" + calls + "    }\n}\n")
    sys.exit()

import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
evm = {}
if "--evm" in sys.argv:
    for g in re.finditer(r"emit (?:OK\(i: (\d+)[^,]*, a: (\d+)[^,]*, v: (\d+)|REVERT\(i: (\d+)[^,]*, a: (\d+))", open(sys.argv[sys.argv.index("--evm") + 1], encoding="utf-8").read()):
        evm[(int(g[1] or g[4]), int(g[2] or g[5]))] = int(g[3]) if g[3] else None
iv = lambda a: {"t": "interval", "lo": str(a[0]), "hi": str(a[1])}
bad = n = checked = 0


def check(name, ok, info=""):
    global bad, n
    n += 1
    bad += not ok
    if not ok or "-v" in sys.argv:
        print(("PASS " if ok else "FAIL ") + name, info if not ok else "")


def run(name, a, extra=None):
    src = src_of([name[2:]])                             # 그 경우의 함수만 — 경우마다 계약 전체를 다시 분석하지 않는다
    with contextlib.redirect_stdout(io.StringIO()):
        e = engine_api.EngineSession()
        e.analyze(slice_solidity(src), contract="C", func=name)
        return e.evaluate(_v23_drop(e, {"a": iv(pts(a)), **(extra or {})}, {"a", "p.y"}), contract="C", func=name)


def node(ev, line):
    return next(x for x in ev.cfg.nodes if x.display_line == line and "condition" in x.flags)


only = [x for x in sys.argv[1:] if x in T]
part = next((x for x in sys.argv if re.fullmatch(r"--part=\d/\d", x)), None)
names = list(T)
if part:
    k, m = int(part[7]), int(part[9])
    names = names[k::m]
for name in names:
    if only and name not in only:
        continue
    for a, want in T[name][2].items():
        tag = f"{name} a={a}"
        try:
            ev = run("f_" + name, a, extra={"arr.length": iv((0, 0)), "p.y": iv((0, 0))} if "arr" in T[name][0] else None)
        except Exception as ex:                          # noqa: BLE001
            check(tag, False, f"{type(ex).__name__}: {ex}"[:200])
            continue
        x = next(q for q in ev.cfg.nodes if q.id == ev.cfg.exit)
        got = x.state.get("out")
        dead = "⊥" in (got or "⊥")
        rng = None if dead else tuple(int(z) for z in got.strip("[]").split(","))
        if want is None:
            check(tag, dead, got)
        elif isinstance(want, str):                      # wide = 실제를 담기만 하면 된다, loop = 반복문의 넓히기
            check(tag, not dead, got)
        else:
            check(tag, rng == pts(want), f"{got} 기대 {want}")
        for p in range(pts(a)[0], pts(a)[1] + 1):
            if (names_i := (list(T).index(name), p)) in evm:
                checked += 1
                v = evm[names_i]
                check(f"{tag} 실제 {v}", (v is None and (dead or ev.termination["mode"] in ("both", "revert_only"))) or (v is not None and not dead and rng[0] <= v <= rng[1]), got)
        if name == "basic":
            tr = node(ev, src_of(["basic"]).split("\n").index("        try this.bad(a) returns (uint256 r) {", src_of(["basic"]).split("\n").index("    function f_basic(uint256 a) external {")) + 1)
            check(tag + " try 지점의 OUT = 두 쪽을 합친 것", tr.state.get("s") == ("[1,1]" if a == 3 else "[1,7]") and tr.in_state.get("s") == "[1,1]", (tr.in_state.get("s"), tr.state.get("s")))
            check(tag + " 종료 = 정상뿐(잡힌 되돌림은 빼고)", ev.termination["mode"] == "normal_only" and not ev.termination["sources"], ev.termination)
            cal = [c for k, c in (ev.callees if isinstance(ev.callees, dict) else vars(ev.callees)).items() if k.endswith("C.bad")]
            check(tag + " callee 의 MayFail 은 그대로", len(cal) == 1 and any(q.may_fail == ("may_fail" if a != 20 else "never_fails") for q in cal[0].nodes), [q.may_fail for c in cal for q in c.nodes])
            ca = next(q for q in ev.cfg.nodes if q.cond_type == "catch")
            check(tag + " catch 에는 returns 의 이름이 없다", "r" not in ca.state and "a" in ca.state, ca.state.get("r"))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
        if name in ("err", "bytes_", "many", "catch_panic_value"):
            names_q = {q.display_line for q in ev.cfg.nodes if "q" in q.state}
            check(tag + " catch 의 파라미터는 그 절 안에서만", names_q and ev.cfg.exit not in {q.id for q in ev.cfg.nodes if "q" in q.state} and all(q.state["q"] != "None" for q in ev.cfg.nodes if "q" in q.state), names_q)
        if name in ("err", "err_bare"):
            check(tag + " 모두 잡는 절이 없으면 되돌림 자리를 남긴다", ev.termination["mode"] == "both", ev.termination["mode"])
        if name == "arg_reverts":
            check(tag + " 인자의 되돌림은 남는다", ev.termination["mode"] == "revert_only", ev.termination["mode"])
print(f"test_try_self: {n - bad}/{n} 통과, 실제 값 견줌 {checked}" + (f", FAILED {bad}" if bad else ""))
sys.exit(bool(bad))
