# -*- coding: utf-8 -*-
"""주석이 든 소스는 주석을 뺀 소스와 똑같이 해석된다(2026-12-20, KNOWN_ISSUES I6) — 화면에서 코드를 넣는 길(analyze)과 고치는 길(update).
1. 자리마다 주석의 꼴을 끼운 것의 출구 값과 지점의 줄이 주석 없는 것과 같다. 2. 주석만 바꾼 편집은 코드가 바뀐 것이 아니다. 3. 데이터셋처럼 주석이 없는 소스는 자른 결과가 글자까지 같다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_comments.py"""
import contextlib, glob, io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace"); HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(HERE); sys.path.insert(0, ROOT)
import engine_api
from Dependencies import main as dm
#   @ = 주석을 끼울 자리
SRC = """contract C {@
    uint256 public out;@
    string public name;
    struct P {@
        uint256 n;@
    }
    P p;
    enum E {@
        A,@
        B
    }
    modifier m() {@
        require(out < 100);@
        _;@
    }
    function g(@
        uint256 x,@
        uint256 y
    ) internal pure returns (uint256) {@
        return x +@
            y;@
    }
    function f(bool c) public m {@
        out = 2;@
        out = out + 1;@
        name = "http://a;b";@
        if (c) {@
            p.n = 4;@
        } else if (out == 7) {@
            p.n = 5;@
        } else {@
            p.n = 6;@
        }@
        for (uint256 i = 0; i < 2; i++) {@
            out = out + 0;@
        }@
        do {@
            p.n = p.n + 0;@
        } while (p.n > 100);@
        unchecked {@
            out = g(out,@
                1);@
        }@
        require(@
            out > 0,@
            "x // y"@
        );@
        emit L(out);@
        assembly {@
            let z := add(1, 2)@
        }@
        delete p.n;@
        p.n = 9;@
    }@
    event L(uint256 v);@
}@
"""
FORMS = {"// c": " // c", "// @dev": " // @dev x; y", "다음 줄 // @dev": "\n// @dev x; y {", "다음 줄 // @notice": "\n        // @notice it's", "다음 줄 /// @param": "\n/// @param x y", "다음 줄 // @return": "\n//@return z", "// 안에 ;": " // a; b", "// 안에 {": " // {", "// 안에 }": " // }", "// 안에 따옴표": " // it's \"", "/* */": " /* c */", "/* */ 안에 ;": " /* a; } */", "여러 줄 /* */": " /* a\n   out = 9;\n   } */", "다음 줄 전체가 //": "\n// out = 9;", "/** */": " /** @dev x\n * y\n */", "//": " //"}
def run(src):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession(); s.analyze(dm.slice_solidity(src), contract="C", func="f"); ev = s.evaluate({}, contract="C", func="f")
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit); return s, {k: ex.state.get(k) for k in ("out", "p.n", "p")}, sorted((re.sub(r"\d+", "#", n.name), n.display_line) for n in ev.cfg.nodes)
N = SRC.count("@"); _, BASE, SHAPE = run(SRC.replace("@", "")); bad = n = 0; print("주석 없음", BASE)
assert BASE["out"] == "[4,4]", BASE
for name, c in FORMS.items():
    for i in [*range(N), None]:                             # None = 모든 자리에 한꺼번에
        parts = SRC.split("@"); src = c.join(parts) if i is None else "".join(parts[:i + 1]) + c + "".join(parts[i + 1:]); n += 1
        try: _, st, sh = run(src)
        except Exception as e: bad += 1; print("멈춤", name, i, type(e).__name__, str(e)[:140].replace("\n", " ")); continue     # noqa: BLE001,E701
        if st != BASE or [a for a, _ in sh] != [a for a, _ in SHAPE] or ("\n" not in c and sh != SHAPE): bad += 1; print("다름", name, i, st)
# 글 안의 주석 글자, 닫히지 않은 주석
for lit in ('"a/*b"', '"//"', '"a\\\\"', '"\\""', "'//'", "'\\''", 'unicode"가 // 나 /* 다"', '"*/"'):
    for tail in ("", " // c", " /* c */"):
        t = SRC.replace("@", "").replace('name = "http://a;b";', f"name = {lit};{tail}"); n += 1
        try: ok = run(t)[1] == BASE
        except Exception as e: ok = False; print("멈춤", lit, tail, type(e).__name__, str(e)[:120].replace("\n", " "))     # noqa: BLE001,E701
        if not ok: bad += 1; print("글", lit, tail)
for tail in ("\n/* 닫히지 않음", "\n/* a\n} b;\n", "\n// 끝"):
    n += 1
    if run(SRC.replace("@", "") + tail)[1] != BASE: bad += 1; print("끝의 주석", repr(tail))
# 고치는 길 — 주석만 바꾼 편집, 주석이 있는 채로 코드를 고친 편집
for a, b in ((SRC.replace("@", ""), SRC.replace("@", " // c")), (SRC.replace("@", " // c"), SRC.replace("@", " /* d */")), (SRC.replace("@", " // c"), SRC.replace("@", " // c").replace("out = 2;", "out = 5;"))):
    s, *_ = run(a); n += 1
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s.update(b, contract="C", func="f"); ev = s.evaluate({}, contract="C", func="f")
    got = next(x for x in ev.cfg.nodes if x.id == ev.cfg.exit).state.get("out"); want = run(b)[1]["out"]
    if got != want: bad += 1; print("편집이 새 분석과 다름", got, want)
# 주석이 없는 소스는 그대로
for f in sorted(glob.glob(os.path.join(os.path.dirname(HERE) if not os.environ.get("IQDEBUG_ROOT") else os.environ.get("IQDEBUG_DATA", ""), "evaluation/Dataset/norm_sources/*/*.sol")))[:60]:
    t = open(f, encoding="utf-8").read(); n += 1
    if hasattr(dm, "blank_comments") and dm.blank_comments(t) != t: bad += 1; print("주석 없는 소스가 달라짐", f)
#   호출 옵션만 있고 부르지 않는 식의 글
for line, want in (("address(this).call{value: 1};", "호출 옵션"), ("if (c) { out = 1; }", "한 줄 블록"), ("struct S { uint256 u; uint256 v; }", "한 줄 블록"), ("address(this).call{value: 1}(\"\");", None), ("uint256 q; uint256 r;", "둘 이상")):
    got = dm._one_statement_violation(line, False); n += 1
    if (got is None) != (want is None) or want and want not in got: bad += 1; print("글이 다름", line, "→", got)
print(f"{n} 가지, 어긋남 {bad}"); sys.exit(1 if bad else 0)
