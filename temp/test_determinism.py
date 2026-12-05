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
        ev = s.evaluate({"total": {"t": "interval", "lo": "0", "hi": "0"}}, contract="C", func="f")

    def norm(x):
        return re.sub(r"[0-9a-f]{6,}", "#", str(x))
    sig = sorted(repr((n.display_line, sorted((norm(k), norm(v)) for k, v in n.state.items()))) for n in ev.cfg.nodes)
    print(json.dumps({"transfer": cnt["transfer"], "hidden": len(hidden),
                      "state": hashlib.sha1("\n".join(sig).encode()).hexdigest()[:16],
                      "sec": round(time.time() - t0, 2)}))


def main():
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
        key = lambda o: (o["transfer"], o["hidden"], o["state"])
        check("transfer 횟수·숨은 변수 수·상태가 모든 실행에서 같다", len({key(o) for o in outs}) == 1,
              sorted({key(o) for o in outs}))
        check(f"숨은 index 변수 종류 ≤ 인덱스 자리 수({sites})", max(o["hidden"] for o in outs) <= sites,
              [o["hidden"] for o in outs])
        print("      (transfer %d, 숨은 변수 %d, 최대 %.2fs)" % (outs[0]["transfer"], outs[0]["hidden"], max(o["sec"] for o in outs)))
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
