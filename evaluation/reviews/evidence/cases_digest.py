# -*- coding: utf-8 -*-
"""(2026-12-11, LOG_impl I-15) 케이스 폴더 내용 해시 — 판 고정용.
정의: 폴더 안 *.json 중 첫 경로 성분이 `_validate`·`_export` 가 아닌 것(manifest.json 포함)을, 폴더 기준 상대경로의 POSIX 문자열
(`/` 구분)로 **대소문자를 구분하는 코드포인트 순서**(Python `sorted(str)`)로 정렬하고, 파일마다 상대경로 UTF-8 바이트 ‖ 0x00 ‖ 파일 바이트를
차례로 sha256 에 넣는다. (예전 값 3be83ed7… 은 pathlib 정렬 — Windows 에서 대소문자 무시 — 로 계산한 것이라 이 정의와 다르다.)
사용: .venv/Scripts/python.exe evaluation/reviews/evidence/cases_digest.py [폴더(기본 evaluation/Dataset/cases_v2)]"""
import hashlib, os, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[3]


def digest(folder):
    folder = pathlib.Path(folder)
    rels = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.json"))
    rels = [r for r in rels if r.split("/", 1)[0] not in ("_validate", "_export")]
    h = hashlib.sha256()
    for r in rels:
        h.update(r.encode("utf-8")); h.update(b"\0"); h.update((folder / r).read_bytes())
    return len(rels), h.hexdigest()


if __name__ == "__main__":
    f = sys.argv[1] if len(sys.argv) > 1 else ROOT / "evaluation" / "Dataset" / "cases_v2"
    n, d = digest(f)
    print(n, d)
