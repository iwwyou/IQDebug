# -*- coding: utf-8 -*-
"""해석의 결정성 — 같은 코드·입력이면 프로세스·해시 시드가 달라도 작업량·상태가 같다 (2026-12-05, DECISIONS D2-42, KNOWN_ISSUES I31).

예전엔 루프 안 memory 별칭(`R memory r = rs[i];`)의 숨은 index 변수 이름을 참조를 펼친 **사본**의 주소로 지어, 반복마다 새 숨은
변수가 생겨 환경이 계속 커졌다 → fixpoint 가 해제된 주소가 우연히 재사용될 때만 멈춰 실행마다 1.6 s ~ 끝나지 않음. 함께
`traverse_loop_nodes` 의 `set`(주소 해시) 순회 순서가 작업 순서를 바꿨다.

검사(사례마다, 별도 프로세스 × 해시 시드 4 × 2 회):
  - 모두 끝난다(프로세스당 제한 시간 안)
  - transfer 횟수·숨은 index 변수 종류 수·노드 상태(주소 부분 정규화, 노드 순서 무관)가 모든 실행에서 같다
  - 숨은 index 변수 종류 수가 인덱스 자리 수를 넘지 않는다(같은 자리 재방문으로 늘지 않는다)
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_determinism.py
"""
import collections
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

STRUCTS = """    struct R {
        uint256 oi;
        uint256 ci;
    }
    struct Item {
        uint256 a;
    }
    struct Params {
        Item[] offer;
    }
    struct Order {
        Params parameters;
    }
    struct S {
        uint256 v;
    }
    uint256 public total;
    S[] public ss;
"""

# 사례: (본문, 파라미터, 인덱스 자리 수 = 숨은 index 변수 종류 상한 — 묶는 자리마다 경로 안 index 하나씩.
#   `p.offer[r.ci]` 는 포인터를 풀면 `orders 객체[k0].parameters.offer[k1]` 라 둘)
CASES = {
    "memory 별칭 루프(입력 없음)": (
        ["for (uint256 i = 0; i < rs.length; ++i) {", "    R memory r = rs[i];", "    total = r.oi;", "}"],
        "R[] memory rs, Order[] memory orders", 1),
    "구조체 필드 포인터 루프(입력 없음)": (
        ["for (uint256 i = 0; i < rs.length; ++i) {", "    R memory r = rs[i];", "    Params memory p = (orders[r.oi].parameters);",
         "    Item memory it = (p.offer[r.ci]);", "    it.a = 9;", "}", "total = 1;"],
        "R[] memory rs, Order[] memory orders", 4),
    "storage 참조 재바인딩 루프(대조군)": (
        ["for (uint256 i = 0; i < ss.length; ++i) {", "    S storage d = ss[i];", "    total = total + d.v;", "}"],
        "R[] memory rs, Order[] memory orders", 1),
}

SEEDS = ("0", "1", "42", "random")
RUNS = 2
TIMEOUT = 60

fails = 0

# (2026-12-25, LOG_impl I-2026-12-24-218 이어서 156 — 검증 VERIFY_I §112 1) 프로세스마다 바뀌는 식별자 꼴만 지운다. 예전엔 6 자 이상 16진 꼴을
#   모두 지워 6 자리 이상 숫자 값도 지웠다(큰 값이 실행마다 달라도 같다고 봄). 꼴은 shift_count v4e·c3_canon_cmp(I-2026-12-14-127)와 같다
NAME_FORMS = [
    (re.compile("(?<=[\x1e@])[0-9a-f]{9,16}(?![0-9A-Za-z_])"), "#"),          # (r·h) 0x1E·@ 뒤 id()
    (re.compile(r"(#\d+:)[0-9a-f]{12}(?![0-9A-Za-z])"), r"\1#"),              # (m) modifier 문맥 이름의 노드 uid
    (re.compile(r"(symbolic_new_)[0-9a-f]{8,16}(?![0-9A-Za-z])"), r"\1#"),     # (s) symbolic_new_<id()>
    (re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{12}(?=#\d+#)"), "#"),               # (k) callee 키의 호출 자리 uid
]


def norm(x):
    s = str(x)
    for rx, rep in NAME_FORMS:
        s = rx.sub(rep, s)
    return s


def selftest():
    """그물 — 엔진 없음. 큰 값만 다른 두 상태는 다르게, 이름 꼴만 다른 두 상태는 같게."""
    a = "[1000000,1000000] x\x1e1f2e3d4c5b6a.k0 symbolic_new_3007877651744 onlyPool#0:bdc0bd09a06c#0#C.f abcdef012345#3#g"
    b = "[1000000,1000000] x\x1e7a6b5c4d3e2f.k0 symbolic_new_1940442352080 onlyPool#0:7fb519b115bf#0#C.f 0123456789ab#3#g"
    c = a.replace("[1000000,1000000]", "[9999999,9999999]")
    check("정규화 그물: 이름 꼴만 다른 두 상태는 같다", norm(a) == norm(b), (norm(a), norm(b)))
    check("정규화 그물: 큰 값만 다른 두 상태는 다르다", norm(a) != norm(c), (norm(a), norm(c)))


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def child(case):
    import engine_api
    from Dependencies.main import slice_solidity
    import Interpreter.Engine as EM
    body, params, _ = CASES[case]
    src = ("contract C {\n" + STRUCTS + "    function f(" + params + ") public {\n"
           + "\n".join("        " + x for x in body) + "\n    }\n}")
    cnt = collections.Counter()
    hidden = set()
    orig = EM.Engine.transfer_function

    def tf(self, node, env):
        cnt["transfer"] += 1
        out = orig(self, node, env)
        if isinstance(out, dict):
            hidden.update(k for k in out if "\x1e" in k and re.search(r"\.k\d+$", k))
        return out
    EM.Engine.transfer_function = tf
    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func="f")
        # (이어서 156) 칸인 입력만 넣는다 — v23 에서 쓰기만 하는 `total` 은 칸이 아니라 예전엔 evaluate 가 진단 오류로 해석 전에 멈췄다(transfer 0)
        inp = {k: v for k, v in {"total": {"t": "interval", "lo": "0", "hi": "0"}}.items()
               if s.match_slot(k) is not None or os.environ.get("DET_OLD_INPUT") == "1"}    # 그물: 옛 입력 그대로
        ev = s.evaluate(inp, contract="C", func="f")
    errs = [d.message for d in (ev.diagnostics or []) if getattr(d, "severity", None) == "error"]

    sig = sorted(repr((n.display_line, sorted((norm(k), norm(v)) for k, v in n.state.items()))) for n in ev.cfg.nodes)
    print(json.dumps({"transfer": cnt["transfer"], "hidden": len(hidden), "errors": errs[:3],
                      "state": hashlib.sha1("\n".join(sig).encode()).hexdigest()[:16],
                      "sec": round(time.time() - t0, 2)}))


def main():
    print("=== 정규화 그물")
    selftest()
    for case, (_, _, sites) in CASES.items():
        print("=== " + case)
        outs, errs = [], []
        for seed in SEEDS:
            for _ in range(RUNS):
                env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONHASHSEED=seed)
                try:
                    p = subprocess.run([sys.executable, __file__, "--child", case], capture_output=True, text=True,
                                       encoding="utf-8", env=env, timeout=TIMEOUT, cwd=ROOT)
                    line = (p.stdout.strip().splitlines() or [""])[-1]
                    outs.append(json.loads(line)) if p.returncode == 0 and line.startswith("{") else \
                        errs.append(f"seed {seed}: rc={p.returncode} {(p.stderr or p.stdout)[-300:]}")
                except subprocess.TimeoutExpired:
                    errs.append(f"seed {seed}: {TIMEOUT}s 안에 끝나지 않음")
        check(f"모든 실행이 끝난다({len(SEEDS) * RUNS}회)", not errs, errs)
        if not outs:
            continue
        # (이어서 156) 해석이 실제로 돌았다 — 진단 오류 없이 transfer > 0 (예전엔 두 사례가 해석 전에 멈춘 채 같다고 통과했다)
        check("해석이 돌았다(진단 오류 없음, transfer > 0)", all(not o.get("errors") and o["transfer"] > 0 for o in outs),
              sorted({(o["transfer"], tuple(o.get("errors") or ())) for o in outs}))
        key = lambda o: (o["transfer"], o["hidden"], o["state"])
        check("transfer 횟수·숨은 변수 수·상태가 모든 실행에서 같다", len({key(o) for o in outs}) == 1,
              sorted({key(o) for o in outs}))
        check(f"숨은 index 변수 종류 ≤ 인덱스 자리 수({sites})", max(o["hidden"] for o in outs) <= sites,
              [o["hidden"] for o in outs])
        print("      (transfer %d, 숨은 변수 %d, 최대 %.2fs)" % (outs[0]["transfer"], outs[0]["hidden"], max(o["sec"] for o in outs)))
    # (이어서 156 그물) 옛 입력(칸이 아닌 total 을 그대로)이면 "해석이 돌았다" 가 거짓이어야 한다 — 새 단언이 빈 시험을 잡는지
    print("=== 그물: 옛 입력")
    case0 = next(iter(CASES))
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONHASHSEED="0", DET_OLD_INPUT="1")
    p = subprocess.run([sys.executable, __file__, "--child", case0], capture_output=True, text=True,
                       encoding="utf-8", env=env, timeout=TIMEOUT, cwd=ROOT)
    line = (p.stdout.strip().splitlines() or [""])[-1]
    o = json.loads(line) if p.returncode == 0 and line.startswith("{") else None
    check("그물: 옛 입력(total)이면 '해석이 돌았다' 가 거짓(진단 오류 있음 또는 transfer 0)",
          o is not None and (bool(o.get("errors")) or o["transfer"] == 0), (p.returncode, line[-300:]))
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--child":
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        child(sys.argv[2])
    else:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        main()
