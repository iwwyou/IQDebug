# -*- coding: utf-8 -*-
"""storage 참조 파라미터를 받는 라이브러리 함수 — 재현 집계 (2026-12-11, DECISIONS 27-20).

이 함수들은 데이터셋에 그대로 두고 케이스 completeness 를 `unsupported`(사유 `library_storage_param`)로 둔다.
수는 두 경로로 독립적으로 세서 같은 집합인지 확인한다.

  (1) 정본 태그   target_functions.json 의 선정 함수 중 contract_kind == "library" ∧ requires_storage_binding
                  (select_functions.py 가 F3 컴파일의 타입 AST `parameters[].storageLocation == "storage"` 로 붙인 태그)
  (2) 다시 컴파일  norm_sources 정규화본을 기록된 solc 로 다시 컴파일(storage_paths.unit_of)해, 타깃 파일 AST 의
                  library 안 본문 있는 FunctionDefinition 중 storageLocation == "storage" 파라미터가 있는 것.
                  선정 여부는 (1) 의 selected 를 쓰고, 정의 대조는 src 의 "시작:길이"(정규화본이 바이트 단위로 같으므로 동일).

사용: .venv/Scripts/python.exe evaluation/Dataset/count_library_storage_param.py [out.csv]
  기대 출력(2026-12-11): 정본 태그 110 · 다시 컴파일 110 · 차이 0
"""
import csv
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DS)
import f0_measure as F          # noqa: E402
import storage_paths as SP      # noqa: E402


def is_lib_storage(f):
    return f["contract_kind"] == "library" and f["requires_storage_binding"]


def span(src):                  # "start:len:file" → "start:len"
    return ":".join(src.split(":")[:2])


def from_tags(files):
    return {f["definition_id"]: (r["target"], f) for r in files for f in r["functions"]
            if f["selected"] and is_lib_storage(f)}


def from_recompile(files):
    man = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
    found, errors = set(), []
    for r in files:
        sel = {span(f["definition_id"].split("|")[3]): f for f in r["functions"] if f["selected"]}
        if not any(f["contract_kind"] == "library" for f in sel.values()):
            continue
        u = SP.unit_of(r["target"])
        if u.err or not u.out:
            errors.append((r["target"], u.err))
            continue
        entry = man[r["target"]].get("entry")
        ast = (u.out.get("sources", {}).get(entry) or {}).get("ast")
        if ast is None:
            errors.append((r["target"], "entry AST 없음: %s" % entry))
            continue
        for top in ast.get("nodes", []):
            if top.get("nodeType") != "ContractDefinition" or top.get("contractKind") != "library":
                continue
            for fd in top.get("nodes", []):
                if fd.get("nodeType") != "FunctionDefinition" or not fd.get("body"):
                    continue
                ps = (fd.get("parameters") or {}).get("parameters", [])
                if any(p.get("storageLocation") == "storage" for p in ps):
                    f = sel.get(span(fd["src"]))
                    if f is not None:
                        found.add(f["definition_id"])
    return found, errors


def main():
    files = F.selected_files()
    tags = from_tags(files)
    rec, errors = from_recompile(files)
    only_tag, only_rec = sorted(set(tags) - rec), sorted(rec - set(tags))
    print("정본 태그 %d · 다시 컴파일 %d · 차이 %d (태그만 %d, 컴파일만 %d) · 컴파일 오류 %d"
          % (len(tags), len(rec), len(only_tag) + len(only_rec), len(only_tag), len(only_rec), len(errors)))
    for x in only_tag + only_rec:
        print("  차이:", x)
    for t, e in errors:
        print("  오류:", t, e)
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["definition_id", "target", "contract", "function", "sig", "visibility", "callers_in_closure"])
            for d, (t, f) in sorted(tags.items()):
                w.writerow([d, t, f["contract"], f["name"], f["sig"], f["visibility"], f["callers_in_closure"]])
    return 0 if not (only_tag or only_rec or errors) else 1


if __name__ == "__main__":
    sys.exit(main())
