"""재현 목록 통합 — evaluation/repro/REPRO_{impl,baseline,verify}.csv 를 합쳐 REPRO_all.csv(UTF-8 BOM)를 만든다.
사용: .venv/Scripts/python.exe evaluation/repro/merge_repro.py
- 헤더가 README 의 칸 순서와 다르면 멈춘다.
- 행마다 script 의 지금 sha256 앞 12 자리를 script_sha_now 로 덧붙이고, 기록(script_sha12)과 다르면 sha_mismatch=1.
- id 중복이면 멈춘다. 봉인 목록(evaluation/baselines/sealed/)은 읽지 않는다."""
import csv, hashlib, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
COLS = ["id", "claim", "log_ref", "command", "script", "script_sha12", "inputs", "output", "output_sha12", "volatile",
        "tools", "runtime", "status", "paper", "delete_at_submission", "note"]
FILES = ["REPRO_impl.csv", "REPRO_baseline.csv", "REPRO_verify.csv"]


def sha12(rel):
    p = os.path.join(ROOT, rel) if rel else None
    if not p or not os.path.isfile(p):
        return "missing" if rel else ""
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]


def main():
    rows, seen = [], set()
    for fn in FILES:
        p = os.path.join(HERE, fn)
        if not os.path.exists(p):
            print("없음:", fn)
            continue
        with open(p, encoding="utf-8-sig", newline="") as f:
            rd = csv.DictReader(f)
            if rd.fieldnames != COLS:
                sys.exit(f"{fn}: 헤더가 다르다 {rd.fieldnames}")
            for r in rd:
                if r["id"] in seen:
                    sys.exit(f"id 중복: {r['id']}")
                seen.add(r["id"])
                now = sha12(r["script"].split(" ; ")[0].strip())
                r["source"] = fn
                r["script_sha_now"] = now
                r["sha_mismatch"] = "1" if r["script_sha12"] and now not in ("", r["script_sha12"]) else ""
                rows.append(r)
    out = os.path.join(HERE, "REPRO_all.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["source"] + COLS + ["script_sha_now", "sha_mismatch"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} 행 → {out}; sha 불일치 {sum(1 for r in rows if r['sha_mismatch'])} 행")


if __name__ == "__main__":
    main()
