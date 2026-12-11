# -*- coding: utf-8 -*-
"""시범 표본(DECISIONS 27-15 — 100 함수, 고정 seed 층화, 한 프로젝트 ≤ 10%) — 엔진 없이 데이터셋 함수 레코드(select_functions 결과)만 쓴다.

층(축 6 개): tier(T1/T2) · 추상 컨트랙트 여부 · 입력 구조(파라미터에 구조체·배열·mapping·동적 bytes/string·storage 참조가 있나) ·
호출 구조(CG3 > CG2 > CG1 > 없음 — 가장 바깥 종류) · 제어 흐름(반복 > 분기 > 직선) · 규모(문장 수 ≤5 / ≤20 / 그 이상).
(설계의 "칸 규모"는 엔진 슬롯이 있어야 알 수 있어 문장 수로 대신했다 — 표본 추출에 평가 대상 도구가 끼지 않게.)
배분: 칸(층 조합)별 크기 비례(최대 나머지 방식) → 칸 안은 seed 로 섞은 순서 → 프로젝트 상한 → 축 값마다 최소 3 개 보장(가장 큰 칸에서 바꿔 넣음).

  python evaluation/Dataset/pilot_sample.py [--n 100] [--seed 0]   →  pilot_defs.txt · pilot_sample.json
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import random
import sys

DS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(DS))
sys.path.insert(0, str(DS.parent.parent))
import f0_measure as F  # noqa: E402

AXES = ("tier", "abstract", "inputs", "calls", "flow", "size")



def features(f):
    ps = f.get("params") or []

    def is_complex(p):
        t = p["type"].strip()
        return (p.get("location") == "storage" or t.startswith(("struct ", "mapping(")) or "[" in t
                or t in ("bytes", "string"))
    complex_in = any(is_complex(p) for p in ps)
    calls = f.get("calls") or {}
    cg = "CG3" if any(k.startswith("CG3") for k in calls) else "CG2" if any(k.startswith("CG2") for k in calls) \
        else "CG1" if any(k.startswith("CG1") for k in calls) else "none"
    ft = f.get("features") or {}
    flow = "loop" if ft.get("loops") else "branch" if ft.get("branches") else "straight"
    n = ft.get("stmts_all") or 0
    size = "s" if n <= 5 else "m" if n <= 20 else "l"
    return {"tier": f["tier"], "abstract": bool(f.get("abstract")), "inputs": "complex" if complex_in else "simple",
            "calls": cg, "flow": flow, "size": size}


def project_of(f):
    return f["definition_id"].split("|")[0]


def sample(n=100, seed=0, cap_frac=0.10, min_per_value=3):
    fs = [f for r in F.selected_files() for f in r["functions"] if f["selected"]]
    feats = {f["definition_id"]: features(f) for f in fs}
    cells = collections.defaultdict(list)
    for f in sorted(fs, key=lambda x: x["definition_id"]):
        cells[tuple(feats[f["definition_id"]][a] for a in AXES)].append(f)
    rng = random.Random(seed)
    for k in sorted(cells):
        rng.shuffle(cells[k])
    N = len(fs)
    quota = {k: n * len(v) / N for k, v in cells.items()}
    alloc = {k: int(q) for k, q in quota.items()}
    for k in sorted(cells, key=lambda k: (-(quota[k] - alloc[k]), k))[: n - sum(alloc.values())]:
        alloc[k] += 1
    cap = max(1, int(n * cap_frac))
    proj = collections.Counter()
    picked, ptr = [], {k: 0 for k in cells}

    def take(k):
        v = cells[k]
        while ptr[k] < len(v):
            f = v[ptr[k]]
            ptr[k] += 1
            if proj[project_of(f)] < cap:
                proj[project_of(f)] += 1
                picked.append(f)
                return True
        return False

    for k in sorted(cells):
        for _ in range(alloc[k]):
            take(k)
    # 축 값마다 최소 개수 — 모자라면 그 값을 가진 칸에서 하나 더 넣고, 가장 많이 뽑힌 칸의 마지막 것을 뺀다
    for a in AXES:
        for val in sorted({feats[f["definition_id"]][a] for f in fs}, key=str):
            while sum(1 for f in picked if feats[f["definition_id"]][a] == val) < min_per_value:
                ks = [k for k in sorted(cells) if k[AXES.index(a)] == val and ptr[k] < len(cells[k])]
                if not ks or not any(take(k) for k in ks[:1]):
                    break
                cnt = collections.Counter(tuple(feats[f["definition_id"]][x] for x in AXES) for f in picked)
                big = max(sorted(cnt), key=lambda k: cnt[k])
                drop = next(f for f in reversed(picked) if tuple(feats[f["definition_id"]][x] for x in AXES) == big
                            and feats[f["definition_id"]][a] != val)
                picked.remove(drop)
                proj[project_of(drop)] -= 1
    picked.sort(key=lambda f: f["definition_id"])
    summary = {a: dict(collections.Counter(str(feats[f["definition_id"]][a]) for f in picked)) for a in AXES}
    summary["population"] = {a: dict(collections.Counter(str(feats[f["definition_id"]][a]) for f in fs)) for a in AXES}
    summary["projects"] = len({project_of(f) for f in picked})
    summary["max_per_project"] = max(collections.Counter(project_of(f) for f in picked).values())
    return picked, feats, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    picked, feats, summary = sample(a.n, a.seed)
    (DS / "pilot_defs.txt").write_text("".join(f["definition_id"] + "\n" for f in picked), encoding="utf-8")
    (DS / "pilot_sample.json").write_text(json.dumps({"n": len(picked), "seed": a.seed, "axes": AXES, "summary": summary,
                                                      "functions": [{"definition_id": f["definition_id"], **feats[f["definition_id"]]}
                                                                    for f in picked]}, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print(json.dumps({"n": len(picked), **{k: v for k, v in summary.items() if k != "population"}}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
