"""(B-2026-12-14-42 판: h7 를 옛 실행·h6 와 비교) B-2026-12-14-39 재실행 셋 비교: 고친 하네스(case_v2 ee00c5f80d32, (ㄴ) MOCK_DEFAULT_ADDRESS + (ㄱ) 경보)의 실행을 옛 실행과 함수별로 비교.
짝: t1b_b13 ↔ t1b_b13_h5, tv2_hfix4 ↔ tv2_h5, tv3 ↔ tv3_h5. 비교 = H 실패 사유·exit 꼴(kind·panic_code·error_string·cause·return_data·
revert 자리)·path_sig·depth·n_steps. 각 실행의 프리컴파일 수신자(CG2 mocks·실행 중 수신자·env 호출 0x01–0x11·0x100)·cg2_receiver_precompile·
0xD0001 호출 수도 센다. 옛 최종 판정으로 옛·새 상태를 함께 보인다(새 실행에서 꼴이 바뀐 멈춤은 다시 판정해야 한다).
사용: python compare_h7.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
sys.path.insert(0, H)
import stop_causes as S
R = os.path.join(H, "results", "exec")
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LAB = {"t1b": os.path.join(RL, "B-2026-12-14-27", "labels_t1b_b13_final.json"),
       "tv2": os.path.join(RL, "B-2026-12-14-39", "labels_tv2_final_v2.json"),
       "tv3": os.path.join(RL, "B-2026-12-14-39", "labels_tv3_final.json")}
# (B-2026-12-14-42) h7 짝: 옛 실행 ↔ h7, h6 ↔ h7. 판정은 옛 최종 판정(멈춘 자리·꼴이 같으면 이어짐).
PAIRS = [("t1b_b13", "t1b_b13_h7", LAB["t1b"]), ("t1b_b13_h6", "t1b_b13_h7", LAB["t1b"]),
         ("tv2_hfix4", "tv2_h7", LAB["tv2"]), ("tv2_h6", "tv2_h7", LAB["tv2"]),
         ("tv3", "tv3_h7", LAB["tv3"]), ("tv3_h6", "tv3_h7", LAB["tv3"])]
PRE = set(range(1, 0x12)) | {0x100}
DEF = 0xD0001
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
load = lambda n: {json.loads(l)["case_id"]: json.loads(l) for l in open(os.path.join(R, n + ".jsonl"), encoding="utf-8")}
def key(r):
    bad = [(k, v.get("reason")) for k, v in sorted((r.get("H") or {}).items()) if not v.get("ok")]
    e = r.get("exit") or {}
    return {"H_bad": bad, "exit": {k: e.get(k) for k in ("kind", "panic_code", "error_string", "cause", "return_data")},
            "loc": (e.get("revert_location") or {}).get("id"), "path_sig": r.get("path_sig"), "depth": r.get("depth"), "n_steps": r.get("n_steps")}
def scan(r):
    m = r.get("materialize") or {}
    a = lambda x: int(x, 16)
    pre = sorted({x for x in m.get("cg2_mocks") or {} if a(x) in PRE} | {x["receiver"] for x in m.get("cg2_runtime_resolved") or [] if a(x["receiver"]) in PRE}
                 | {c["to"] for c in r.get("env_calls") or [] if a(c["to"]) in PRE})
    alarm = any(v.get("reason") in ("cg2_receiver_precompile", "cg2_receiver_mismatch", "cg2_callsite_unresolved", "call_trace_mismatch") for v in (r.get("H") or {}).values())
    dflt = sum(1 for c in r.get("env_calls") or [] if a(c["to"]) == DEF) + sum(1 for x in m.get("cg2_runtime_resolved") or [] if a(x["receiver"]) == DEF)
    return pre, alarm, dflt
out = {"pairs": []}
for old, new, lab in PAIRS:
    A, B = load(old), load(new); assert set(A) == set(B), (old, new)
    L = json.load(open(lab, encoding="utf-8"))["labels"]
    st = lambda r: (lambda s: s["class"] if s["state"] == "stopped" else s["state"])(S.status([r], L)[0])
    ch = {}
    for cid in sorted(A):
        ka, kb = key(A[cid]), key(B[cid])
        if ka != kb:
            sb = S.status([B[cid]], L)[0]
            ch[cid] = {"old": ka, "new": kb, "old_class": st(A[cid]),
                       "new_class": (sb["class"] if sb["state"] == "stopped" else sb["state"]) if not sb.get("stale_label") and sb.get("by") != "needs_label" else "needs_label",
                       "new_scan": scan(B[cid]), "old_scan": scan(A[cid])}
    sc = {n: collections.Counter() for n in (old, new)}
    for n, D in ((old, A), (new, B)):
        for r in D.values():
            pre, alarm, dflt = scan(r)
            sc[n]["precompile_rows"] += bool(pre); sc[n]["alarm_rows"] += alarm; sc[n]["default_addr_rows"] += bool(dflt)
    out["pairs"].append({"old": [old, sha(os.path.join(R, old + ".jsonl"))], "new": [new, sha(os.path.join(R, new + ".jsonl"))],
                         "labels": [os.path.basename(lab), sha(lab)], "n": len(A), "n_changed": len(ch),
                         "scan": {k: dict(v) for k, v in sc.items()}, "changed": ch})
    print(old, "→", new, "changed", len(ch), {k: dict(v) for k, v in sc.items()})
    for cid, v in ch.items():
        print("   ", cid.split("::")[1][:60], v["old_class"], "→", v["new_class"], "|", v["old"]["exit"]["kind"], "→", v["new"]["exit"]["kind"], v["new"]["H_bad"] or "", v["new"]["loc"] or "")
json.dump(out, open(sys.argv[1], "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
