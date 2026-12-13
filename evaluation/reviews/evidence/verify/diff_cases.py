"""두 케이스 폴더의 케이스별 필드 차이(읽기 전용) — 판 사이 변화 확인용.
사용: .venv/Scripts/python.exe evaluation/reviews/evidence/verify/diff_cases.py <옛 폴더> <새 폴더> [-v]
비교에서 빼는 필드: generator.* · base_point.version (판 이름·커밋 표기만 다른 것).
출력: 한쪽에만 있는 case_id, 경로가 바뀐 케이스, 필드가 바뀐 케이스(-v 면 필드별 옛 값 → 새 값 40 개까지), 최상위 필드별 바뀐 케이스 수.
재현 목록: evaluation/repro/REPRO_verify.csv. 제출 시 삭제 가능(검증용).
(2026-12-13 스크래치 diff_b3_b4.py 를 폴더 인자로 일반화해 옮김 — 비교 규칙은 같다.)"""
import collections, glob, json, os, sys


def load(root):
    out = {}
    for f in glob.glob(os.path.join(root, "**", "*.json"), recursive=True):
        d = json.load(open(f, encoding="utf-8"))
        if isinstance(d, dict) and "case_kind" in d:
            out[d["case_id"]] = (os.path.relpath(f, root), d)
    return out


def flat(x, p=""):
    if isinstance(x, dict):
        r = {}
        for k, v in x.items():
            r.update(flat(v, f"{p}.{k}" if p else k))
        return r
    if isinstance(x, list):
        r = {}
        for i, v in enumerate(x):
            key = v.get("slot") or v.get("path") or v.get("name") if isinstance(v, dict) else None
            r.update(flat(v, f"{p}[{key if key is not None else i}]"))
        return r
    return {p: x}


def main():
    old, new = sys.argv[1], sys.argv[2]
    a, b = load(old), load(new)
    print("old", len(a), "new", len(b), "only old", sorted(set(a) - set(b)), "only new", sorted(set(b) - set(a)))
    ign = ("generator.", "base_point.version")
    tops = collections.Counter()
    for cid in sorted(set(a) & set(b)):
        (fa, da), (fb, db) = a[cid], b[cid]
        if fa != fb:
            print("PATH", fa, "->", fb)
        xa, xb = flat(da), flat(db)
        diff = sorted(k for k in set(xa) | set(xb) if xa.get(k) != xb.get(k) and not k.startswith(ign))
        if diff:
            ts = sorted({k.split(".")[0].split("[")[0] for k in diff})
            for t in ts:
                tops[t] += 1
            print("==", db["contract"] + "." + db["function"], "fields", ts, "n", len(diff))
            if "-v" in sys.argv:
                for k in diff[:40]:
                    print("    ", k, ":", xa.get(k), "->", xb.get(k))
    print("top-level fields changed (cases)", tops)


if __name__ == "__main__":
    main()
