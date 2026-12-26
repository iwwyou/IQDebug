# -*- coding: utf-8 -*-
"""(B-2026-12-15-436, 검증 VERIFY_I §172 (가)) 상위 실행 도구(prep·timing·compare)가 쓸 하네스 판 하나를 고른다.
IQ_HARNESS = baselines 아래 하네스 폴더 이름. 기본 "harness"(v23 이하 케이스 — 지금 판, 재현용), v24 케이스는 "harness24"(DECISIONS D2-73·C-51).
실행 결과에는 record() 를 남긴다 — 고른 이름과 그 판 .py 파일의 sha256."""
import hashlib
import os
import pathlib

B = pathlib.Path(__file__).resolve().parent
KNOWN = ("harness", "harness24")
NAME = os.environ.get("IQ_HARNESS", "harness")
if NAME not in KNOWN:
    raise SystemExit(f"IQ_HARNESS 를 모름: {NAME!r} (알려진 판: {', '.join(KNOWN)})")
HARNESS = B / NAME


def record():
    return {"IQ_HARNESS": NAME, "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(HARNESS.glob("*.py"))}}
