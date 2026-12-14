"""(LOG_impl I-134) C3 before·after 비교 — 검증 세션 조건(VERIFY_I-133 · 21:39 회신)까지.
ok 행: sha256(새 필드를 뺀 결과 전체) 같음·다름. error 행: 오류 종류·문자열로 같음·다름·새 오류·사라진 오류.
묶음별(pilot·tuning_v2) ok·error 수, after 의 may_fail 붙은 노드 수(값별)·termination 이 null 이 아닌 케이스 수·mode 별 수.
사용: c3_cmp2.py <before 출력> <after 출력>"""
import collections, json, pathlib, re, sys


def load(p):
    return {r["case_id"]: r for r in (json.loads(l) for l in open(pathlib.Path(p) / "rows.jsonl", encoding="utf-8"))
            if "case_id" in r}


def grp(r):
    f = r.get("file", "")
    return "pilot" if "cases_pilot_b14" in f else "tuning_v2" if "cases_tuning_v2_b14" in f else "other"


A, B = load(sys.argv[1]), load(sys.argv[2])
out = {"before": len(A), "after": len(B), "only_before": sorted(set(A) - set(B)), "only_after": sorted(set(B) - set(A))}
both = sorted(set(A) & set(B))
c = collections.Counter()
diffs = []
for k in both:
    a, b = A[k], B[k]
    sa, sb = a.get("status"), b.get("status")
    if sa == "ok" and sb == "ok":
        same = a.get("sha256") == b.get("sha256")
        c["ok_same" if same else "ok_diff"] += 1
        if not same:
            diffs.append(k)
    elif sa == "error" and sb == "error":
        same = a.get("error") == b.get("error")
        c["error_same" if same else "error_diff"] += 1
        if not same:
            diffs.append(k)
    elif sa == "ok" and sb == "error":
        c["new_error"] += 1
        diffs.append(k)
    elif sa == "error" and sb == "ok":
        c["error_gone"] += 1
        diffs.append(k)
    else:
        c["other_%s_%s" % (sa, sb)] += 1
        diffs.append(k)
out["compare"] = dict(c)
out["diff_cases"] = diffs[:50]
out["by_bundle"] = {side: dict(collections.Counter("%s:%s" % (grp(r), r.get("status")) for r in X.values()))
                    for side, X in (("before", A), ("after", B))}
mf = collections.Counter()
mf_cases = 0
mf_val_cases = 0
term_nonnull = 0
modes = collections.Counter()
unknown_cases = 0
src_kind = collections.Counter()
for r in B.values():
    nf = r.get("new_fields") or {}
    m = nf.get("may_fail") or {}
    if m:
        mf_cases += 1
    if any(v == "may_fail" for v in m.values()):
        mf_val_cases += 1
    for v in m.values():
        mf[v.split(":")[0] if v.startswith("unknown") else v] += 1
    t = nf.get("termination")
    if t is not None:
        term_nonnull += 1
        modes[t.get("mode")] += 1
        if t.get("unknown"):
            unknown_cases += 1
        for s in t.get("sources") or []:
            # (I-135, VERIFY_I-134 보정 3) callee 출처는 "<callee 키 = 자리#n#이름>:<uid>" — 대상 modifier 노드 "이름#n:<uid>" 와 구별
            src_kind["callee" if re.search(r"#\d+#", s) else "target"] += 1
out["after_target_may_fail_nodes"] = dict(mf)
out["after_cases_with_c3_value_node"] = mf_cases          # C3 값(never_fails 포함)이 붙은 대상 노드가 있는 케이스
out["after_cases_with_may_fail_value"] = mf_val_cases     # 값이 may_fail 인 대상 노드가 있는 케이스
out["after_termination_nonnull"] = term_nonnull
out["after_modes"] = dict(modes)
out["after_cases_with_unknown"] = unknown_cases
out["after_revert_sources"] = dict(src_kind)
print(json.dumps(out, ensure_ascii=False, indent=1))
