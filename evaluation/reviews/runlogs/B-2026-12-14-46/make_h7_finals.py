"""B-2026-12-14-46: h7(case_v2 a20436478afe) 세 실행의 최종 판정 + tv2 옛 실행 판정의 CDaiDelegate why 정정.
- 바탕: 옛 최종 판정(t1b B-27, tv2 B-39 v2, tv3 B-39). 멈춘 자리·꼴이 같은 손 판정은 이어진다(stop_causes.status).
- Pool.redeem(t1b)·Pool.redeemUnderlying(tv3): h6 에서 두 판정 모두 ② 로 합의(B-42 2). h7 의 exit 꼴은 h6 와 같다.
- CDaiDelegate._becomeImplementation(tv2): h7 에서는 vat.dai() 행이 더 이상 daiJoin.dai() 에 묶이지 않는다 → dai = mock 기본 주소 0xD0001.
  옛 실행(tv2·tv2_hfix4·h6)은 vat.dai()=30 이 잘못 묶여 dai = 30 이었다(VERIFY_B-2026-12-14-41 3 (다)) — 옛 판정 why 를 그렇게 고친다(class ② 그대로).
사용: python make_h7_finals.py <출력 폴더>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, H)
import stop_causes as S
out_dir = sys.argv[1]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
def rows(run):
    return [json.loads(l) for l in open(os.path.join(H, "results", "exec", run + ".jsonl"), encoding="utf-8")]
def dist(run, L):
    st = [s for r in rows(run) for s in S.status([r], L)]
    bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
    assert not bad, (run, bad)
    return dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
def exit_of(run, key):
    for r in rows(run):
        if key in r["case_id"]:
            return r["case_id"], S.exit_shape(r)
    raise SystemExit(key)
base = {"t1b": os.path.join(RL, "B-2026-12-14-27", "labels_t1b_b13_final.json"),
        "tv2": os.path.join(RL, "B-2026-12-14-39", "labels_tv2_final_v2.json"),
        "tv3": os.path.join(RL, "B-2026-12-14-39", "labels_tv3_final.json")}
h6lab = json.load(open(os.path.join(RL, "B-2026-12-14-41", "baseline_labels_h6.json"), encoding="utf-8"))["labels"]
POOL_SRC = "h6 다시 판정 합의(B-2026-12-14-42 2, baseline·검증 모두 ②) — h7 exit 꼴은 h6 와 같다"
CDAI_OLD_WHY = ("require(address(dai) == underlying) 실패: 옛 하네스가 실행 중 수신자를 selector 만으로 정해, overload 이름으로 모은 "
                "vat.dai() 행(값 30, selectors dai()·dai(address))이 47 줄 daiJoin.dai()(빈칸 nonview_return)에 잘못 묶여 dai = 30 → underlying a6 과 다름. "
                "바르게 묶어도 dai = mock 기본 주소라 같은 자리에서 멈춘다 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나)). "
                "why 정정 B-2026-12-14-46(VERIFY_B-2026-12-14-41 3 (다))")
CDAI_H7_WHY = ("require(address(dai) == underlying) 실패(49 줄): dai = daiJoin.dai() 반환이 빈칸(nonview_return, tool)이라 mock 기본 주소 0xD0001 → "
               "underlying a6 과 다름 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나)). vat.dai()·pot.chi()·dai.balanceOf() 행은 cg2_not_called")
res = {}
for tag, run_new, run_old in (("t1b", "t1b_b13_h7", "t1b_b13"), ("tv2", "tv2_h7", "tv2_hfix4"), ("tv3", "tv3_h7", "tv3")):
    B = json.load(open(base[tag], encoding="utf-8")); L = {k: dict(v) for k, v in B["labels"].items()}
    for k, v in h6lab.items():
        if k in L or (tag == "t1b" and "redeem(uint256)" in k) or (tag == "tv3" and "redeemUnderlying" in k):
            cid, shp = exit_of(run_new, k.split("::")[1])
            assert cid == k
            L[k] = {"class": v["class"], "why": v["why"], "src": POOL_SRC, "exit": shp}
    if tag == "tv2":
        old = {k: dict(v) for k, v in L.items()}
        kc = [k for k in L if "CDaiDelegate._becomeImplementation(" in k]; assert len(kc) == 1
        old[kc[0]]["why"] = CDAI_OLD_WHY
        p3 = os.path.join(out_dir, "labels_tv2_final_v3.json")
        json.dump({"tool": S.TOOL_VERSION, "run": "tv2", "corrected_from": [os.path.basename(base["tv2"]), sha(base["tv2"])],
                   "note": "CDaiDelegate why 만 정정(class 그대로)", "n": len(old),
                   "distribution": dist("tv2", old), "distribution_tv2_hfix4": dist("tv2_hfix4", old), "labels": old},
                  open(p3, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
        L[kc[0]]["why"] = CDAI_H7_WHY
        L[kc[0]]["src"] = "h7 — 옛 판정 ② 이어짐(exit 꼴 같음), why 를 h7 실행에 맞춤"
        print("tv2 old v3", sha(p3))
    d = dist(run_new, L)
    p = os.path.join(out_dir, f"labels_{run_new}_final.json")
    json.dump({"tool": S.TOOL_VERSION, "run": run_new, "jsonl_sha256_12": sha(os.path.join(H, "results", "exec", run_new + ".jsonl")),
               "from": [os.path.basename(base[tag]), sha(base[tag])], "n": len(L), "distribution": d, "labels": L},
              open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    res[run_new] = d
    print(run_new, sha(p), d)
