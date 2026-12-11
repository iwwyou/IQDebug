# -*- coding: utf-8 -*-
"""(2026-12-10) 입력 생성기 케이스 → 엑셀용 CSV 두 장 (보고용 — 생성 결과에 영향 없음).

  unfilled.csv  빈 칸 한 줄씩: case_id, target, contract, function, sig, case_kind, completeness, slot, code, by, reason
  cases.csv     케이스 한 줄씩: case_id, target, contract, function, sig, case_kind, tier, completeness, unsupported_reason, unsupported_detail, engine_check,
                unfilled, unfilled_tool, unfilled_generator, unfilled_unknown, entry_keyed, baseline_ready, storage_unresolved, generator

by = tool(IQDebug 입력 형식이 없다) | generator(도구는 받지만 생성기에 규칙이 없다) — evaluation/Dataset/make_cases.UNFILLED_CODES,
DECISIONS 27-18. 엑셀에서 한글이 깨지지 않게 UTF-8 BOM 으로 쓴다.

  python evaluation/Dataset/export_cases_csv.py [--cases evaluation/Dataset/cases_v2] [--out <폴더>]   (기본 out = <cases>/_export)
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib

DS = pathlib.Path(__file__).resolve().parent

UNFILLED_COLS = ["case_id", "target", "contract", "function", "sig", "case_kind", "completeness", "slot", "code", "by", "reason"]
CASE_COLS = ["case_id", "target", "contract", "function", "sig", "case_kind", "tier", "completeness", "unsupported_reason", "unsupported_detail", "engine_check",
             "unfilled", "unfilled_tool", "unfilled_generator", "unfilled_unknown", "entry_keyed", "baseline_ready",
             "storage_unresolved", "generator"]


def load_cases(root: pathlib.Path):
    man = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    for cid, rel in sorted(man["cases"].items()):
        yield json.loads((root / rel).read_text(encoding="utf-8"))


def rows_of(case):
    base = {"case_id": case["case_id"], "target": case.get("target"), "contract": case.get("contract"),
            "function": case.get("function"), "sig": case.get("sig"), "case_kind": case.get("case_kind"),
            "completeness": case.get("completeness")}
    un = case.get("unfilled") or []
    urows = [{**base, "slot": u.get("slot"), "code": u.get("code"), "by": u.get("by"), "reason": u.get("reason")} for u in un]
    crow = {**base, "tier": case.get("tier"), "unsupported_reason": case.get("unsupported_reason"),
            "unsupported_detail": case.get("unsupported_detail"), "engine_check": (case.get("engine_check") or {}).get("status"),
            "unfilled": len(un), "unfilled_tool": sum(1 for u in un if u.get("by") == "tool"),
            "unfilled_generator": sum(1 for u in un if u.get("by") == "generator"),
            "unfilled_unknown": sum(1 for u in un if u.get("by") is None),
            "entry_keyed": len(case.get("entry_keyed") or []),
            "baseline_ready": (case.get("baseline") or {}).get("ready"),
            "storage_unresolved": (case.get("baseline") or {}).get("storage_unresolved"),
            "generator": (case.get("generator") or {}).get("version")}
    return urows, crow


def export(root: pathlib.Path, out: pathlib.Path):
    out.mkdir(parents=True, exist_ok=True)
    urows, crows = [], []
    for c in load_cases(root):
        u, r = rows_of(c)
        urows += u
        crows.append(r)
    for name, cols, rows in (("unfilled.csv", UNFILLED_COLS, urows), ("cases.csv", CASE_COLS, crows)):
        with open(out / name, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
    return len(urows), len(crows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(DS / "cases_v2"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    root = pathlib.Path(a.cases)
    out = pathlib.Path(a.out) if a.out else root / "_export"
    nu, nc = export(root, out)
    print("unfilled.csv %d 줄, cases.csv %d 줄 → %s" % (nu, nc, out))


if __name__ == "__main__":
    main()
