"""튜닝 묶음 뽑기(DECISIONS 27-45 (나), B-2026-12-13-158). 엔진·anvil 을 쓰지 않는다.

모집단 = sealed/sweep_defs_v1.txt(선정 2,653 에서 확인 묶음 150 을 뺀 2,503) − 파일럿 100 − 이전 튜닝 묶음(--exclude)
  − 개발 중 함수 단위로 본 함수(--exclude-defs, 예: sealed/exclude_confirm.txt 76 — B-2026-12-13-160, 검증 세션 판단:
    이미 보고 고친 함수가 섞이면 멈출 기준 "세 묶음 연속 새 결함 0" 이 쉽게 채워지는 쪽으로 기운다).
  확인 묶음 목록(sealed/confirm_v1.json)은 열지 않는다 — sweep_defs_v1 이 이미 그 여집합이다.
모양 표지 = survey v3(survey/results/full_survey_v3.jsonl) 의 flags 에 그 모양 키가 있으면 속한다.
규칙(27-45 (나)):
  1. 부족 모양(--shapes, 순서대로): 덮음(파일럿 + 이미 뽑은 함수 중 그 모양) 이 3 이 될 때까지, 그 모양 후보를
     정렬한 뒤 고정 시드로 섞은 순서대로 뽑는다.
  2. 나머지: 남은 후보 전체를 정렬·섞은 순서대로 묶음 크기(--size)까지 채운다.
  3. 같은 타깃(survey tid) 에서 묶음 안 최대 2 함수 — 1·2 모두에 적용.
시드 = sha256("IQDebug tuning_v<N>") 앞 8 hex 의 정수 — 결과를 보기 전에 이름으로 정해지는 값이다.
출력:
  tuning/tuning_v<N>.json        목록(정렬)·시드·규칙·입력 파일 sha256·모양별 (survey 모집단, 파일럿 덮음, 필요 수, 뽑은 수, 모자람)
  sealed/tuning_v<N>.sealed.json 모양별 후보 수(확인 묶음을 뺀 뒤의 수 — 확인 묶음의 모양 구성이 차로 드러나므로 봉인)
"""
import argparse
import hashlib
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
DATASET = os.path.join(BASE, "..", "Dataset")
TARGET_COVER = 3
PER_TID_MAX = 2


def sha(fp):
    with open(fp, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, required=True, help="묶음 번호")
    ap.add_argument("--size", type=int, default=150)
    ap.add_argument("--shapes", nargs="+", required=True)
    ap.add_argument("--exclude", nargs="*", default=[], help="이전 튜닝 묶음 json(그 functions 를 뺀다)")
    ap.add_argument("--exclude-defs", nargs="*", default=[], help="definition_id 한 줄에 하나인 txt — 모집단에서 뺀다")
    ap.add_argument("--prior-batch", nargs="*", default=[],
                    help="(B-2026-12-14-19) 앞 튜닝 묶음 json — 모집단에서 빼고, 모양 덮음에 센다(파일럿과 함께). "
                         "--exclude·--exclude-defs 는 빼기만 하고 덮음에 세지 않는다(exclude_confirm 등)")
    ap.add_argument("--tag", default="", help="출력 파일 이름 꼬리(예: b → tuning_v1b). 시드는 --n 으로만 정한다")
    a = ap.parse_args()
    f_pop = os.path.join(BASE, "sealed", "sweep_defs_v1.txt")
    f_sur = os.path.join(BASE, "survey", "results", "full_survey_v3.jsonl")
    f_pil = os.path.join(DATASET, "pilot_sample.json")
    pop = sorted({l.strip() for l in open(f_pop, encoding="utf-8") if l.strip()})
    rows = {}
    for l in open(f_sur, encoding="utf-8"):
        r = json.loads(l)
        rows[r["definition_id"]] = r
    pilot = {f["definition_id"] for f in json.load(open(f_pil, encoding="utf-8"))["functions"]}
    prev = set()
    for fp in a.exclude:
        prev |= set(json.load(open(fp, encoding="utf-8"))["functions"])
    exdefs = set()
    for fp in a.exclude_defs:
        exdefs |= {l.strip() for l in open(fp, encoding="utf-8") if l.strip()}
    prior, prior_meta = set(), {}
    for fp in a.prior_batch:
        fs = json.load(open(fp, encoding="utf-8"))["functions"]
        prior |= set(fs)
        prior_meta[os.path.basename(fp)] = {"sha256": sha(fp), "n": len(fs)}
    missing = [d for d in pop if d not in rows]
    if missing:
        raise SystemExit(f"survey 에 없는 모집단 함수 {len(missing)}")
    cand = [d for d in pop if d not in pilot and d not in prev and d not in exdefs and d not in prior]
    seed = int(hashlib.sha256(f"IQDebug tuning_v{a.n}".encode()).hexdigest()[:8], 16)
    chosen, per_tid = [], {}

    def ok(d):
        return d not in chosen and per_tid.get(rows[d]["tid"], 0) < PER_TID_MAX

    def take(d):
        chosen.append(d)
        per_tid[rows[d]["tid"]] = per_tid.get(rows[d]["tid"], 0) + 1

    shape_rep, sealed_rep = [], {}
    for s in a.shapes:
        mem = [d for d in sorted(rows) if rows[d]["flags"].get(s)]
        pil = sum(d in pilot for d in mem)
        pri = sum(d in prior for d in mem)          # 앞 튜닝 묶음이 덮은 수(B-2026-12-14-19)
        sc = sorted(d for d in cand if rows[d]["flags"].get(s))
        sealed_rep[s] = {"candidates": len(sc)}
        before = sum(bool(rows[d]["flags"].get(s)) for d in chosen)
        need = max(0, TARGET_COVER - pil - pri - before)
        rng = random.Random(f"{seed}:{s}")
        order = sc[:]
        rng.shuffle(order)
        got = 0
        for d in order:
            if got >= need:
                break
            if ok(d):
                take(d)
                got += 1
        row = {"shape": s, "survey_population": len(mem), "pilot_covered": pil}
        if a.prior_batch:
            row["prior_batches_covered"] = pri
        row.update({"already_in_batch": before, "need": need, "picked": got, "short": need - got})
        shape_rep.append(row)
    rest = sorted(d for d in cand if d not in chosen)
    rng = random.Random(f"{seed}:rest")
    rng.shuffle(rest)
    n_shape = len(chosen)
    for d in rest:
        if len(chosen) >= a.size:
            break
        if ok(d):
            take(d)
    for x in shape_rep:   # 최종 묶음(나머지 무작위 포함) 기준 덮음도 남긴다
        x["final_in_batch"] = sum(bool(rows[d]["flags"].get(x["shape"])) for d in chosen)
        x["final_cover"] = x["pilot_covered"] + x.get("prior_batches_covered", 0) + x["final_in_batch"]
    funcs = sorted(chosen)
    name = f"tuning_v{a.n}{a.tag}"
    body = {"tuning": a.n, "name": name, "size": len(funcs), "n_shape_fill": n_shape, "n_random": len(funcs) - n_shape,
            "seed": seed, "seed_rule": f'int(sha256("IQDebug tuning_v{a.n}")[:8], 16); 모양별 random.Random(f"{{seed}}:{{shape}}"), 나머지 random.Random(f"{{seed}}:rest")',
            "rules": {"target_cover": TARGET_COVER, "per_tid_max": PER_TID_MAX, "population": "sweep_defs_v1 − pilot − exclude − exclude_defs"},
            "inputs_sha256": {"sealed/sweep_defs_v1.txt": sha(f_pop), "survey/results/full_survey_v3.jsonl": sha(f_sur),
                              "Dataset/pilot_sample.json": sha(f_pil), "exclude": {os.path.basename(p): sha(p) for p in a.exclude},
                              "exclude_defs": {os.path.basename(p): sha(p) for p in a.exclude_defs}},
            "shapes": shape_rep, "max_per_tid_in_batch": max(per_tid.values()), "functions": funcs}
    if a.prior_batch:   # (B-2026-12-14-19) 앞 묶음이 없으면 칸을 두지 않는다 — v1b 출력이 바이트 단위로 그대로다
        body["rules"]["population"] = "sweep_defs_v1 − pilot − prior_batches − exclude − exclude_defs"
        body["rules"]["cover"] = "pilot + prior_batches + 이번 묶음(exclude·exclude_defs 는 세지 않음)"
        body["prior_batches_covered"] = prior_meta
        body = {k: body[k] for k in ["tuning", "name", "size", "n_shape_fill", "n_random", "seed", "seed_rule", "rules",
                                     "inputs_sha256", "prior_batches_covered", "shapes", "max_per_tid_in_batch", "functions"]}
    out = os.path.join(HERE, name + ".json")
    raw = json.dumps(body, ensure_ascii=False, indent=1).encode("utf-8")
    with open(out, "wb") as f:
        f.write(raw)
    with open(os.path.join(BASE, "sealed", name + ".sealed.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"tuning": a.n, "shape_candidates_after_exclusion": sealed_rep, "candidates_total": len(cand)}, f, ensure_ascii=False, indent=1)
    print(f"{name}: {len(funcs)} 함수(모양 채움 {n_shape}, 무작위 {len(funcs) - n_shape}), sha256 {hashlib.sha256(raw).hexdigest()}")
    for x in shape_rep:
        print(" ", x)


if __name__ == "__main__":
    main()
