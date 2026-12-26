# -*- coding: utf-8 -*-
"""engine_api.py 의 해시 규칙 하나 (2026-12-27, LOG_impl I-2026-12-24-218 이어서 209 — 검증 회신 '부작용 없는 api_hash.py 하나에 규칙').

엔진 지문(Dependencies.registry.ENGINE_DIRS)에는 engine_api.py 가 들지 않는다. 그래서 engine_api 만 다른 두 판의 기록·답 이름을 가르려고
그 파일의 해시를 함께 적는다(이어서 198·199). 규칙: 바이트의 CRLF 를 LF 로 바꾼 뒤 sha256 앞 12 자 — 지문과 같은 줄끝 규칙이라
본 폴더(CRLF)와 사본(LF)의 같은 내용이 같은 이름을 낸다. 예전 규칙(바이트 그대로)은 본 폴더 판에서 다른 값을 냈다.

이 모듈은 hashlib·pathlib 만 쓰고 sys.path·sys.modules 를 건드리지 않는다 — 다른 엔진 폴더를 불러오는 도구(temp/random_cmp/compare.py)가
경로 없이 파일로 불러와도 된다. evaluation/measure/common.py 가 다시 내보낸다(common.engine_api_hash)."""
import hashlib
import pathlib


def engine_api_hash(path) -> str:
    """path = engine_api.py 파일 또는 그 파일이 든 엔진 폴더. CRLF → LF 뒤 sha256 앞 12 자."""
    p = pathlib.Path(path)
    if p.is_dir():
        p = p / "engine_api.py"
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12]
