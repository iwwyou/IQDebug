"""B-2026-12-15-94(93 의 판에 "다시 봄" 을 더함) 손 판정 이어 쓰기 — 묶음 15 개의 합의된 판정 384 개를 전체 실행(full_v1_cNN)에 옮긴다. 엔진·anvil 없음. stop_causes.py 는 부르기만 한다.
usage(저장소 뿌리): .venv/Scripts/python.exe <이 파일> full <출력 폴더>          끝난 실행 묶음 전부
                    … pair <옛 판정 json> <옛 실행> <새 실행> <출력 폴더>        시험용(실행 한 쌍)
옮기는 조건: 같은 case_id, 멈춘 자리·exit 꼴이 같고(stop_causes.exit_shape), 케이스 입력이 같다(stop_causes.inputs_changed 가 빔), 멈춘 문장 원문이 같다.
하나라도 다르면 옮기지 않고 다시 판정할 목록에 넣는다(사유: new·stop_changed·inputs_changed·text_changed).
옛 실행에서 손 판정이 있던 행이 새 실행에서 자동 판정 대상(target panic)이어도 판정을 옮긴다 — stop_causes.status 가 판정을 자동보다 먼저 쓰는 것과 같다.
일관성 점검 목록(B-2026-12-15-93/consistency.json)의 행은 조건이 모두 같아도 옮기지 않고 again = "review" 로 증거 파일에 넣는다(검증 세션 요청).
출력: labels_carried.json(stop_causes --labels 형식), evidence.json(다시 판정할 케이스의 증거, 판정 칸 없음), summary.json(개수).
확인 묶음의 구성은 드러내지 않는다: 어느 묶음에서 온 판정인지는 어떤 파일에도 적지 않고, 화면에는 개수만 낸다.
"""
import collections, hashlib, json, os, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8")
EV = pathlib.Path(__file__).resolve().parents[3]
H = EV / "baselines" / "harness"
sys.path.insert(0, str(H))
import stop_causes as SC                                   # noqa: E402
L = EV / "reviews" / "runlogs"
SRC = [(L / f"B-2026-12-{a}.json", run, h) for a, run, h in (
    ("14-03/labels_b11_final", "b11_ga100", "87e2de94a599"), ("14-46/labels_t1b_b13_h7_final", "t1b_b13_h7", "725779992698"),
    ("14-46/labels_tv2_h7_final", "tv2_h7", "7d0ab9423f16"), ("14-46/labels_tv3_h7_final", "tv3_h7", "d6bcbb7d3d14"),
    ("15-17/labels_tv4hf_final", "tv4hf", "07e84748b94b"), ("15-35/labels_tv5_final", "tv5", "f3f944bc3fa0"),
    ("15-38/labels_tv6_final", "tv6", "f2b15807b15a"), ("15-44/labels_tv7_final", "tv7", "d558b1b523c8"),
    ("15-50/labels_tv8_final", "tv8", "90a802acb094"), ("15-55/labels_tv9_final", "tv9", "098b48b92d5b"),
    ("15-61/labels_tv10_final", "tv10", "75c94d12859f"), ("15-66/labels_tv11_final", "tv11", "310f7373baf3"),
    ("15-69/labels_tv12_final", "tv12", "536c9a1e8c35"), ("15-72/labels_tv13_final", "tv13", "088d41f1cb6f"))] + [
    (EV / "baselines" / "sealed" / "confirm_v1" / "labels_confirm_v1_final.json", "confirm_v1", "06490d2b717c")]


STALE = collections.Counter()


def cases_of(meta):
    cdir, listed = SC.load_cases(meta)
    return lambda cid: json.loads(pathlib.Path(cdir, listed[cid]).read_text(encoding="utf-8"))


def run_rows(name):
    by_fn, meta, sha = SC.load_run(name)
    return {r["case_id"]: r for rs in by_fn.values() for r in rs if r.get("case_id")}, cases_of(meta), sha, by_fn


def old_labels(src):
    out = {}
    for fp, run, h in src:
        b = pathlib.Path(fp).read_bytes()
        if h and hashlib.sha256(b).hexdigest()[:12] != h:
            raise SystemExit("판정 파일 해시가 다르다")
        rows, case, _, _ = run_rows(run)
        for cid, lab in json.loads(b)["labels"].items():
            if cid in out:
                raise SystemExit("같은 케이스의 판정이 두 묶음에 있다")
            if lab.get("exit") != SC.exit_shape(rows[cid]):
                STALE[run] += 1                         # 판정 파일에 남았지만 그 실행에서는 쓰이지 않은 판정(하네스 고침 뒤 정상·⑦ 이 됨)
                continue
            out[cid] = (lab, rows[cid], case)
    return out


def review_ids():
    """일관성 목록의 case_id. 확인 묶음의 #번호는 봉인된 증거 파일의 순서로 푼다(출력에는 개수만)."""
    d = json.loads((L / "B-2026-12-15-93" / "consistency.json").read_text(encoding="utf-8"))
    conf = [c["case_id"] for c in json.loads((EV / "baselines/sealed/confirm_v1/evidence/evidence.json").read_text(encoding="utf-8"))["cases"]]
    rows = [e["case"] for x in d["split"] for e in x["rows"]] + [e["case"] for e in d["eth"]]
    return {conf[int(c[1:])] if c.startswith("#") else c for c in rows}


def carry(src, runs, out, review=frozenset()):
    old = old_labels(src)
    c, why, carried, todo, keys, seen = collections.Counter(), collections.Counter(), {}, [], collections.Counter(), set()
    shas = {}
    for run in runs:
        rows, case, shas[run], by_fn = run_rows(run)
        for fn in sorted(by_fn):
            for r, st in zip(by_fn[fn], SC.status(by_fn[fn], {})):
                cid = r.get("case_id"); c["행"] += 1; seen.add(cid)
                o = old.get(cid)
                need = st.get("by") == "needs_label"
                if st["state"] != "stopped" or st["class"] == "⑦":
                    c["정상" if st["state"] == "normal" else "케이스 없음" if st["state"] == "no_case" else "자동 ⑦"] += 1
                    if o: c["옛 손 판정이 있었으나 이제 정상·자동 ⑦"] += 1
                    continue
                if not need and not o:
                    c["자동(panic)"] += 1; continue
                reason = None
                if not o: reason = "new"
                elif SC.exit_shape(r) != o[0]["exit"]: reason = "stop_changed"
                else:
                    ch = SC.inputs_changed(o[2](cid), case(cid))
                    if ch: reason = "inputs_changed"; keys.update(k.split(".")[0] for k in ch)
                    elif SC.stmt_text(r) != SC.stmt_text(o[1]) or (SC.stmt_text(r) is None and SC.exit_shape(r)["loc"]): reason = "text_changed"
                    elif SC.exit_shape(r)["loc"] is None: c["  옮긴 것 중 멈춘 자리 기록이 없는 것"] += 1
                if reason is None and cid in review: reason = "review"
                if reason is None:
                    carried[cid] = {k: o[0][k] for k in ("class", "why", "exit")}; c["옮김"] += 1
                elif need or reason == "review":
                    e = SC.evidence(r, case(cid)); e["again"] = reason; todo.append(e); c["다시 판정"] += 1; why[reason] += 1
                else:
                    c["자동(panic) — 옛 손 판정은 조건이 달라 버림"] += 1
    c["이번 실행에 없는 옛 판정"] = sum(1 for k in old if k not in seen)
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    put = lambda n, d: (out / n).write_bytes(json.dumps(d, ensure_ascii=False, indent=1).encode())
    put("labels_carried.json", {"tool": SC.TOOL_VERSION, "runs": runs, "n": len(carried), "labels": dict(sorted(carried.items()))})
    put("evidence.json", {"tool": SC.TOOL_VERSION, "runs": shas, "n": len(todo), "cases": sorted(todo, key=lambda e: e["case_id"])})
    s = {"옛 판정": len(old), "다시 봄 목록": len(review), "판정 파일에 남았지만 쓰이지 않던 것": sum(STALE.values()), "수": dict(c), "다시 판정 사유": dict(why), "바뀐 입력 칸 종류": dict(keys), "원문 못 찾음": sum(1 for e in todo if not e["revert_stmt"] or not e["target_function"]),
         "sha256": {n: hashlib.sha256((out / n).read_bytes()).hexdigest()[:12] for n in ("labels_carried.json", "evidence.json")}}
    put("summary.json", s); print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["full"] and len(a) == 2:
        st = EV / "baselines" / "full" / "state"
        runs = [f"full_v1_{p.name.split('.')[0]}" for p in sorted(st.glob("*.exec.done.json"))]
        carry(SRC, runs, a[1], review_ids())
    elif a[:1] == ["pair"] and len(a) == 5:
        carry([(a[1], a[2], None)], [a[3]], a[4], review_ids())
    else:
        sys.exit(__doc__)
