"""묶음 하나의 결과가 본 결과로 쓸 수 있는가 — 재기 전에 정한 기준(B-2026-12-15-285 검증 세션 제안, 사용자 결정 2026-12-22 "응 git 못 찾게 하는 쪽으로 하고 기준도 바꾸자").
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/timing/group_check.py RESULT_DIR
기준: 다섯 도구 각각, 같은 함수의 k 바퀴 / 1 바퀴 시간 비(t_s 가 있는 짝만)의 가운데가 k = 2, 3 모두 [0.97, 1.03] 안. 하나라도 밖이면 그 묶음은 본 결과에서 빼고 다시 잰다.
설명용(판정에 쓰지 않음): 도구·바퀴·시각(시)별 t_s 가운데, 기준 함수(probes.jsonl)의 바퀴별 값, 같은 함수의 상태가 바퀴 사이에 다른 수.
화면에는 수만 낸다(함수 이름 없음). 끝 코드 0 = 통과, 1 = 기준 밖, 2 = 세 바퀴가 다 없음."""
import collections, json, pathlib, statistics, sys

TOOLS = ("W1", "W2", "W3b", "IQ", "IQ2")
LO, HI = 0.97, 1.03


def main(d):
    d = pathlib.Path(d)
    rows = [json.loads(l) for l in open(d / "rows.jsonl", encoding="utf-8")]
    by = collections.defaultdict(dict)
    for r in rows: by[(r["case_id"], r["tool"])][r["lap"]] = r
    laps = sorted({r["lap"] for r in rows})
    out, ok = {"laps": laps, "rows": len(rows), "ratio": {}, "status_differs": {}, "by_hour": {}, "probe": {}}, True
    for t in TOOLS:
        for k in (2, 3):
            v = [m[k]["t_s"] / m[1]["t_s"] for (c, tt), m in by.items() if tt == t and 1 in m and k in m and m[1].get("t_s") and m[k].get("t_s")]
            med = statistics.median(v) if v else None
            good = med is not None and LO <= med <= HI
            ok &= good
            out["ratio"][f"{t} {k}/1"] = {"n": len(v), "median": med and round(med, 4), "pass": good}
        out["status_differs"][t] = sum(1 for (c, tt), m in by.items() if tt == t and len({x["status"] for x in m.values()}) > 1)
        h = collections.defaultdict(list)
        for r in rows:
            if r["tool"] == t and r.get("t_s"): h[f'{r["lap"]}:{r["start"][11:13]}'].append(r["t_s"])
        out["by_hour"][t] = {k: [len(v), round(statistics.median(v), 3)] for k, v in sorted(h.items())}
    pf = d / "probes.jsonl"
    if pf.exists():
        for p in map(json.loads, open(pf, encoding="utf-8")):
            out["probe"].setdefault(p["tool"], []).append([p["lap"], p.get("t_s") and round(p["t_s"], 3)])
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if laps[:3] != [1, 2, 3] or any(r["n"] == 0 for r in out["ratio"].values()): print("세 바퀴가 다 없음"); return 2
    print("통과" if ok else "기준 밖 — 이 묶음은 본 결과에서 빼고 다시 잰다")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1]))
