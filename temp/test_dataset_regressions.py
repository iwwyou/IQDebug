# -*- coding: utf-8 -*-
"""데이터셋 함수 회귀 — 고친 실패가 F0 와 같은 조건(같은 기본 입력·의존성 빌드)에서 다시 나지 않는다 (2026-12-05).

작은 예제로 재현하지 못한 결함(D2-41 memory 포인터 풀기 — Seaport 의 함수 진입 입력 객체 안 포인터 필드)과, I28·I30 에서 고친 함수들을
F0 워커(`evaluation/Dataset/f0_measure.worker`)로 그 함수만 돌려 확인한다. 의존성 빌드(`evaluation/Dataset/deps`)가 필요하다 —
엔진을 고친 뒤엔 `build_deps.py --jobs 1` 로 다시 빌드(D2-36, 아니면 StaleBuild).

사례: (타깃 경로 부분 문자열, 시그니처 접두, 기대 stage, 이유에 없어야 할 글 / 있어야 할 글)
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_dataset_regressions.py
"""
import contextlib
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "evaluation", "Dataset"), os.path.join(ROOT, "temp")]
os.environ.setdefault("IQDEBUG_SOLC_DIR", os.path.join(ROOT, "evaluation", "solc"))
import f0_measure as M  # noqa: E402

CASES = [
    # D2-41 — 고치기 전: "storage 참조 …: `…offer` 는 mapping·배열이 아니다". 고친 뒤엔 그 단계를 지나 Yul enum 대입(명시적 미지원, E-14)에서 멈춘다.
    ("contracts/lib/ConsiderationPure.sol", "_applyCriteriaResolvers", "evaluate",
     {"absent": "mapping·배열이 아니다", "present": "Yul"}),
    # D2-38 주소 리터럴
    ("contracts/Harvester.sol", "getHarvestTransaction", "ok", {}),
    # D2-37 this.f() → 미구현 요약
    ("protocol/contracts/Liquidity/Lender.sol", "redeemInternal", "ok", {}),
    # D2-40 대입 오른쪽 읽기 + D2-35/36 연쇄 대입(의존성 ReserveLogic)
    # (2026-12-26, 검증 회신) 회귀 감시가 적는 "인덱스 미입력" 거부 셋 — 이 함수의 _reserves[asset], 아래 StableDebtToken mint 의 _userState[onBehalfOf]·
    #   burn 의 _userState[user] (f0_measure 의 evaluate) — 는 v23 에도 있던 꼴이다(merge8 regress8 에 같은 오류). 까닭은 F0 입력이 인덱스
    #   파라미터를 주지 않는 것이며 엔진 결함이 아니다. stage 판정에는 영향이 없다.
    ("contracts/protocol/pool/Pool.sol", "mintUnbacked", "ok", {}),
    # (2026-12-26, 27-20·27-72 사용자 결정 "응 그렇게 진행해줘") 대상이 라이브러리 함수이고 자기 storage 참조 파라미터(reserve·userConfig)를 쓴다.
    #   입력과 상관없이 해석 전에 StorageParamUnbound 로 멈추고 실험에서는 "지원 안 됨" 으로 센다(이어서 190 — 대상 함수 자신의 storage 참조 파라미터는
    #   전부 미지원, 가리킬 곳 고르기는 지웠다). 라이브러리 대상도 같다(27-20).
    #   D2-40·D2-35/36 의 뜻은 위 Pool.mintUnbacked 가 계속 지킨다.
    ("logic/BridgeLogic.sol", "mintUnbacked", "evaluate", {"present": ["StorageParamUnbound", "reserve", "userConfig"]}),
    # D2-35 중첩 삼항
    # (2026-12-26, 27-20·27-72) 라이브러리 함수가 자기 storage 참조 파라미터 counter 를 쓴다 — 위와 같은 까닭으로 멈춘다. 중첩 삼항(D2-35)은 test_assoc 이 지킨다.
    ("2d21bcc62d7a5b770a1f0ed1cf31eca/contracts/utils/Counters.sol", "decrement", "evaluate", {"present": ["StorageParamUnbound", "counter"]}),
    # D2-35 연쇄 대입(타깃 자신)
    ("StableDebtToken.sol", "mint(", "ok", {}),
    ("StableDebtToken.sol", "burn(", "ok", {}),
]

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def run_one(tsub, sig):
    orig = M.selected_files

    def sel():
        out = []
        for r in orig():
            if tsub.lower() in r["target"].lower():
                r = dict(r)
                r["functions"] = [dict(f, selected=f["selected"] and f["sig"].startswith(sig)) for f in r["functions"]]
                out.append(r)
        return out
    M.selected_files = sel
    try:
        files = sel()
        if not files:
            return None, "타깃 없음"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            M.worker(files[0]["target"])
        rows = [json.loads(l) for l in buf.getvalue().splitlines() if l.startswith("{")]
        return rows, None
    finally:
        M.selected_files = orig


def main():
    for tsub, sig, want, reason in CASES:
        rows, err = run_one(tsub, sig)
        label = f"{tsub.split('/')[-1]} {sig}"
        if err or not rows:
            check(label, False, err or "함수 없음")
            continue
        for r in rows:
            why = r.get("reason") or ""
            check(f"{label} → {r['sig'][:48]}: stage {want}", r["stage"] == want, f"{r['stage']} {why[:200]}")
            if reason.get("absent"):
                check(f"    이유에 '{reason['absent']}' 없음", reason["absent"] not in why, why[:200])
            pres = reason.get("present")
            for x in ([pres] if isinstance(pres, str) else (pres or [])):
                check(f"    이유에 '{x}' 있음", x in why, why[:200])
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")


if __name__ == "__main__":
    main()
