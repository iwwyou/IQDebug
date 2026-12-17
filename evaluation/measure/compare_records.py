# -*- coding: utf-8 -*-
"""고치기 전·후 record 저장본 비교 (LOG_impl I-174, DECISIONS C-42 합격 기준). 엔진을 돌리지 않는다.
사용: compare_records.py <before DIR> <after DIR> --out <json> [--w 0]

함수마다 부분별로 견준다(실행마다 바뀌는 식별자는 정규화).
  target   대상 CFG 의 구조·state·in_state·loop_exits, top_vars, 진단, 놓인 입력, 반환값, ⊤ 표시 — 달라지면 I51 상한(조건식 안 쓰는 호출 16) 안이거나 단락 오른쪽(TARGET_OK)이어야 한다
  exit     그중 출구 상태와 반환값만
  mayfail  대상 노드의 may_fail
  callees  경로별 callee 기록 — 함수 이름 경로로 짝짓는다(한 노드 안의 순서는 보지 않는다)
  order    한 노드 안 호출들의 순서 — 이항식 양쪽에 호출이 있는 함수(I-179, DECISIONS C-44) 안이어야 한다
  mode     종료 양상
달라진 것마다 정적 상한 표지(I-168 paths_rows, I-170 cond_rows, I-174 shapes_rows 등)를 붙이고, 표지가 없으면 unexplained 로 낸다.
전역 값(I-184, I68): block.coinbase·msg.sig 와 앞 기록에 없던 block./msg./tx. 이름은 쓰지 않는 함수의 모든 노드 상태에도 들어 있다. 이것을 떼고 견주고,
떼어 낸 값의 변화는 따로 센다(globals). 이 컨트랙트의 잔고(새로 환경에 들어간 이름)도 같다. 기대한 변화가 아니면 globals_odd 에 적는다. 이 값을 실제로 쓰는 함수는 다른 변수나 조건이 달라져 그대로 걸린다."""
import argparse, collections, gzip, json, pathlib, re
import common as M
R = M.REPO / "evaluation/reviews/runlogs"


# 대상 함수의 값이 달라져도 되는 표지 — 조건식 안 쓰기(16), 단락·삼항 오른쪽의 revert(78)·양쪽 호출(62), 조건에서 요약되는 호출(4). 달라진 것은 모두 실제 실행과 하나씩 맞춘다
#   I53 = 호출이 든 대입에서 사라지던 쓰기(I-177 held_rows). ORDER_OK = 실행 순서가 왼쪽 먼저에서 오른쪽 먼저로 바뀐 자리(I-179 binary_rows)
#   I57 = 돌려받은 memory 객체를 인자로, I58 = 튜플로 받은 memory 변수, I59 = memory 배열의 복합 원소, I62 = modifier 뒤의 합류, I63 = 글 값의 삼항식, I67 = 자기 호출 안의
#   msg.sender 칸, I68 = 내장 값(잔고·code.length), I69 = storage struct 멤버에 통째로 대입 (모두 I-183·I-184 와 V-2026-12-17-1 의 정적 목록)
NEW = ("I57", "I58", "I59", "I62", "I63", "I67", "I68", "I69", "I70")
TARGET_OK = {"I51_cond_write", "I51_summary", "I51_right_revert", "I51_both_call", "I53", *NEW}
ORDER_OK = {"C44_both"}


GLOB = {"block.coinbase", "msg.sig"}
IS_GLOBAL = re.compile(r"^((block|msg|tx)\.\w+|address\(this\)\.balance)$")
HIDDEN = re.compile(r"[^\[\].]*\x1e[^\[\]]*")          # 칸 이름 속 숨은 index `d␞7f2c.k0` (I70: 뒤의 기록은 그 값으로 적는다)
EXPECT = {"block.coinbase": ({"address({0})", "address(⊥)", "⊥"}, {"address(⊤)", "address(⊥)", "⊥"}),
          "msg.sig": ({"symbol_msg.sig", "None", "⊥"}, {"BytesSet(⊤, size=4)", "BytesSet(⊥, size=4)", "None", "⊥"})}


THIS = 0xf104d9013875ebcd124b5eda47022de8b004b8c5         # Domain.AddressSet.THIS_ADDRESS (I46) — 예전 엔진은 1
_IDS = re.compile(r"((?:AddressSet|address)\(\{)([\d, ]+)(\}\))|(symbolicAddress )(\d+)(?!\d)")


def read_self(text, old):
    """기록의 글(JSON)에서 address(this) 의 번호 old 를 THIS 로 바꾼 글. 뒤 기록의 1 은 실제 주소 1 이므로 뒤 기록에는 쓰지 않는다(--self-before, --self-after)."""
    if old == THIS:
        return text
    one = lambda n: THIS if int(n) == old else int(n)
    return _IDS.sub(lambda m: m[4] + str(one(m[5])) if m[4] else m[1] + ", ".join(map(str, sorted(map(one, m[2].split(","))))) + m[3], text)


def _name_maps(full):
    """변수 이름을 열쇠로 갖는 사전들 — 대상과 callee 의 노드 상태, 루프 출구의 상태, ⊤ 표시."""
    r = full["result"]
    for g in [r["cfg"], *r["callees"].values()]:
        for n in g["nodes"]:
            for k in ("state", "in_state"):
                if isinstance(n.get(k), dict):
                    yield n[k]
            ex = n.get("loop_exits")
            for x in (ex.values() if isinstance(ex, dict) else ex or []):
                if isinstance(x, dict):
                    yield x["state"] if isinstance(x.get("state"), dict) else x
    for x in full["tops"].values():
        for v in (x or {}).values():
            if isinstance(v, dict):
                yield v


def strip_globals(a, b):
    """두 기록에서 전역 값의 항목을 뗀다(제자리) → {이름: [앞의 값들, 뒤의 값들]} 가운데 달라진 것."""
    old = {k for m in _name_maps(a) for k in m if IS_GLOBAL.match(k)}
    drop = GLOB | {k for m in _name_maps(b) for k in m if IS_GLOBAL.match(k) and k not in old}
    seen = {k: (set(), set()) for k in drop}
    for i, f in enumerate((a, b)):
        for m in _name_maps(f):
            for k in drop & set(m):
                if not isinstance(m[k], bool):
                    seen[k][i].add(str(m[k]))
                del m[k]
        f["result"]["top_vars"] = [x for x in f["result"]["top_vars"] if x["var"] not in drop]
    return {k: [sorted(v[0]), sorted(v[1])] for k, v in seen.items() if v[0] != v[1]}


def same_names(a, b):
    """앞 기록의 숨은 이름이 든 칸과, 뒤 기록에서 그 자리를 값으로 적은 칸을 같은 이름으로 맞춘다(제자리) → 맞춘 수. 못 맞춘 것은 그대로 두어 차이로 걸린다."""
    n, x, y = 0, list(_name_maps(a)), list(_name_maps(b))
    if len(x) != len(y):
        return 0
    for ma, mb in zip(x, y):
        free = [k for k in mb if k not in ma]
        for ka in [k for k in ma if "\x1e" in k and k not in mb]:
            pat = re.compile(".+".join(re.escape(t) for t in HIDDEN.split(ka)))
            kb = next((k for k in free if pat.fullmatch(k) and mb[k] == ma[ka]), None)
            if kb is not None:
                free.remove(kb); mb[ka] = mb.pop(kb); n += 1
    return n


def canon(d):
    return M.canon_sha(d)


def bare(cfg):
    """호출 표시와 may_fail 을 뺀 CFG."""
    return {**cfg, "nodes": [{k: v for k, v in n.items() if k not in ("callees", "may_fail")} for n in cfg["nodes"]]}


def exit_of(full):
    c = full["result"]["cfg"]
    return next((n["state"] for n in c["nodes"] if n["id"] == c["exit"]), {})


def callee_paths(res):
    """({함수 이름 경로: [정규화한 callee CFG, …]}, {노드 경로: [호출 이름, …]}) — 대상에서 refs 를 따라간다. 옛 저장본은 같은 키가 여러 경로에 나온다.
    앞의 것은 순서를 뺀 내용(같은 이름끼리 정렬), 뒤의 것은 둘 이상인 노드의 순서."""
    out, order = collections.defaultdict(list), {}

    def walk(cfg, path):
        for n in cfg["nodes"]:
            names = [r["label"] for r in n.get("callees") or [] if r["enterable"]]
            if len(names) > 1:
                order.setdefault(" > ".join(path + ("L%s" % n["display_line"],)), []).append(names)
            for r in n.get("callees") or []:
                c = res["callees"].get(r["key"]) if r["enterable"] else None
                if c is not None and len(path) < 16:
                    p = path + ("L%s:%s" % (n["display_line"], r["label"]),)
                    out[" > ".join(p)].append((canon({"cfg": bare(c), "callees": {}}), canon({"cfg": {"nodes": [{"id": n["id"]} for n in c["nodes"]]},
                                              "callees": {}, "mf": [n.get("may_fail") for n in c["nodes"]]})))
                    walk(c, p)
    walk(res["cfg"], ())
    return {k: sorted(v) for k, v in out.items()}, order


def parts(full):
    r = full["result"]
    tops = {u: {k: dict(sorted((v or {}).items())) for k, v in x.items()} for u, x in full["tops"].items()}
    term = r.get("termination") or {}
    callees, order = callee_paths(r)
    return {"target": canon({"cfg": bare(r["cfg"]), "callees": {}, "top": r["top_vars"], "diag": r["diagnostics"], "cells": r["slotCells"],
                             "applied": r["appliedInputs"], "ret": full["ret"], "tops": tops}),
            "exit": canon({"cfg": {"nodes": []}, "callees": {}, "x": exit_of(full), "ret": full["ret"]}),
            "mayfail": canon({"cfg": {"nodes": [{"id": n["id"]} for n in r["cfg"]["nodes"]]}, "callees": {}, "mf": [n.get("may_fail") for n in r["cfg"]["nodes"]]}),
            "mode": term.get("mode"), "callees": callees, "order": order}


def marks():
    """definition_id → 정적 상한 표지."""
    out = collections.defaultdict(set)
    for r in json.loads((R / "I-2026-12-14-168/paths_rows.json").read_text(encoding="utf-8")):
        for k, name in (("clash", "I49_path"), ("loop2", "I52_loop"), ("over", "I52_overload"), ("mod", "I52_modifier")):
            if r.get(k):
                out[r["definition_id"]].add(name)
    for r in json.loads((R / "I-2026-12-14-170/cond_rows.json").read_text(encoding="utf-8")):
        if r["cond_call"]:
            out[r["definition_id"]].add("I52_cond_call")
        if r["cond_write"]:
            out[r["definition_id"]].add("I51_cond_write")
    for r in json.loads((R / "I-2026-12-14-174/shapes_rows.json").read_text(encoding="utf-8")):
        if any(s != "single" for s, *_ in r["cond"]):
            out[r["definition_id"]].add("I51_repeated")
    for r in json.loads((R / "I-2026-12-14-175/right_rows.json").read_text(encoding="utf-8")):
        out[r["definition_id"]] |= ({"I51_right_revert"} if r["right_revert"] else set()) | ({"I51_both_call"} if r["both_call"] else set())
    for r in json.loads((R / "I-2026-12-14-177/held_rows.json").read_text(encoding="utf-8")):
        if any(r[k] for k in ("index", "memcell", "memcell_tuple", "push", "push_ptr", "multi")):
            out[r["definition_id"]].add("I53")
    for r in json.loads((R / "I-2026-12-14-179/binary_rows.json").read_text(encoding="utf-8")):
        if r["both"]:
            out[r["definition_id"]].add("C44_both")
    for r in json.loads((R / "I-2026-12-14-176/summary_rows.json").read_text(encoding="utf-8")):
        out[r["definition_id"]].add("I51_summary")
    for r in json.loads((R / "I-2026-12-14-183/retref_rows.json").read_text(encoding="utf-8")):
        out[r["definition_id"]] |= ({"I57"} if r["write"] else set()) | ({"I58"} if r["tuple"] or r["tuple_cell"] else set())
    for f, k, name in (("memelem_rows", "elem", "I59"), ("text_cond_rows", "text", "I63"), ("member_rows", "member", "I69"), ("dead_refs_rows", "ref1", "I70")):
        for r in json.loads((R / "I-2026-12-14-184" / (f + ".json")).read_text(encoding="utf-8")):
            if r[k]:
                out[r["definition_id"]].add(name)
    for f, name in (("I-2026-12-14-184/tuple2_ids.txt", "I58"), ("V-2026-12-17-1/modtail_ids.txt", "I62"), ("V-2026-12-17-1/v17_may_change.txt", "I68")):
        for i in (R / f).read_text(encoding="utf-8").splitlines():
            if i.strip():
                out[i.strip()].add(name)
    for r in json.loads((R / "V-2026-12-17-1/selfsender_rows.json").read_text(encoding="utf-8")):
        if r["key"] or r["ind"]:
            out[r["definition_id"]].add("I67")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before"); ap.add_argument("after"); ap.add_argument("--out", required=True); ap.add_argument("--w", type=int, default=0)
    ap.add_argument("--self-before", type=int, default=1); ap.add_argument("--self-after", type=int, default=THIS)      # 그 기록을 뜬 엔진의 address(this) 번호
    a = ap.parse_args()

    def rows(d):
        return {r["case_id"]: r for r in map(json.loads, open(pathlib.Path(d) / "rows.jsonl", encoding="utf-8"))
                if r.get("case_id") and r["w"] == a.w and r["mode"] == "record"}

    def full(d, cid, old):
        with gzip.open(pathlib.Path(d) / "full" / M.out_name(cid, a.w), "rt", encoding="utf-8") as g:
            return json.loads(read_self(g.read(), old))
    A, B, mk = rows(a.before), rows(a.after), marks()
    c, out, times = collections.Counter(), [], []
    odd = collections.defaultdict(lambda: collections.defaultdict(list))
    for cid in sorted(set(A) & set(B)):
        x, y = A[cid], B[cid]
        if x.get("laps", {}).get("evaluate") and y.get("laps", {}).get("evaluate"):
            times.append((x["laps"]["evaluate"], y["laps"]["evaluate"]))
        if x["status"] != "ok" or y["status"] != "ok":
            same = x["status"] == y["status"] and x.get("error_type") == y.get("error_type") and x.get("error") == y.get("error")
            c["error_same" if same else "error_diff"] += 1
            if not same:
                out.append({"case_id": cid, "diff": ["status"], "before": [x["status"], x.get("error")], "after": [y["status"], y.get("error")], "marks": []})
            continue
        fa, fb = full(a.before, cid, a.self_before), full(a.after, cid, a.self_after)
        for k, v in strip_globals(fa, fb).items():
            c["globals_" + k] += 1
            e = EXPECT.get(k)
            if not (set(v[0]) <= e[0] and set(v[1]) <= e[1]) if e else v[0]:       # 새로 생긴 이름은 앞의 값이 없어야 한다
                odd[k][json.dumps(v, ensure_ascii=False)].append(cid)
        c["hidden_names"] += bool(same_names(fa, fb))
        pa, pb = parts(fa), parts(fb)
        diff = [k for k in ("target", "exit", "mayfail", "mode", "callees", "order") if pa[k] != pb[k]]
        c["compared"] += 1
        c["same"] += not diff
        if not diff:
            continue
        m = mk.get(M.load_case(x["file"])["definition_id"], set())
        bad = [k for k in diff if not (TARGET_OK & m if k in ("target", "exit", "mayfail") else ORDER_OK & m if k == "order" and pa["callees"] == pb["callees"] else m)]
        for k in diff:
            c["diff_" + k] += 1
        c["unexplained"] += bool(bad)
        if {"target", "exit", "mayfail"} & set(diff):       # 대상의 값이 달라진 함수 — 표지마다 따로(모두 하나씩 대조할 것). 앞 표지가 먼저
            why = next((k for k in ("I51_cond_write", "I51_summary", "I53", *NEW, "I51_right_revert", "I51_both_call") if k in m), "none")
            c["target_changed_" + why + ("_only" if why == "I51_both_call" else "")] += 1
        row = {"case_id": cid, "diff": diff, "unexplained": bad, "marks": sorted(m), "mode": [pa["mode"], pb["mode"]]}
        if "exit" in diff:
            ea, eb = exit_of(fa), exit_of(fb)
            row["exit"] = {k: [ea.get(k), eb.get(k)] for k in sorted(set(ea) | set(eb)) if ea.get(k) != eb.get(k)}
            row["ret"] = [fa["ret"], fb["ret"]] if fa["ret"] != fb["ret"] else None
        out.append(row)
    cap = {"after_recaptured": sum(bool(r.get("recaptured")) for r in B.values()),
           "after_cond_fixed": sum(bool(r.get("cond_fixed")) for r in B.values()),
           "callee_records": [sum(r.get("callee_records") or 0 for r in X.values()) for X in (A, B)]}
    med = lambda v: sorted(v)[len(v) // 2] if v else None
    s = {"before": len(A), "after": len(B), "only_before": len(set(A) - set(B)), "only_after": len(set(B) - set(A)), "counts": dict(sorted(c.items())),
         "mode_change": dict(collections.Counter("%s -> %s" % tuple(r["mode"]) for r in out if "mode" in r["diff"])),
         "globals_odd": {k: {v: [len(x), x[:3]] for v, x in d.items()} for k, d in odd.items()},
         "capture": cap, "cond_fixed_outside_16": sorted(k for k, r in B.items() if r.get("cond_fixed") and "I51_cond_write" not in
                                                            mk.get(M.load_case(r["file"])["definition_id"], set())), "recaptured_cases": sorted(k for k, r in B.items() if r.get("recaptured"))[:50],
         "evaluate_s": {"n": len(times), "sum": [round(sum(t[i] for t in times), 2) for i in (0, 1)], "median": [med([t[i] for t in times]) for i in (0, 1)]}}
    pathlib.Path(a.out).write_text(json.dumps({"summary": s, "rows": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
