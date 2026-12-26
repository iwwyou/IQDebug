"""판 사이 L2 차이를 묶음으로 나눈다(B-2026-12-13-109, VERIFY_B-2026-12-13-108 3) — 측정 도구.

shadow_run.l2 는 행마다 경로를 20 개까지만 저장한다. 여기서는 두 실행의 행을 처음부터 다시 비교해 **모든** 경로를 묶음에 넣고,
묶이지 않은 경로 수를 낸다(0 이어야 "모든 차이가 설명된 묶음 안" 이다).

묶음(생성자 건너뛰기 판 b5_ga100c 대 옛 판 b4_ga100 기준, B-2026-12-13-108 5):
  ctor_new      옛 판에서 ctor_revert 로 실행이 없던 행 — 실행 필드 전체가 새 결과다(행 단위 묶음)
  new_fields    deploy·prep·immutable_unprovided·옛 ctor_args·libraries_linked·ctor_storage_cleared
  coinbase      prestate 0 주소(coinbase) 잔고 — 옛 판 배포 tx 의 수수료
  immutables    materialize.immutables(새 필드 declared_in·fixed, immutable_fixed 패치)
  addr_rows     옛 판에서 alias·one 으로 배포돼 대상 주소가 바뀐 행의 주소 관련 경로(sloads.address·sstore_seq 주소·계획의
                target·tx.to·prestate 주소 키·블록 번호). 그 행의 E1·E2·exit 가 같은지도 따로 확인한다.
  code_unprov   계획 prestate 대상 코드 — 다른 바이트가 모두 케이스가 주지 않은 immutable 자리 안일 때만
  env           벽시계 timestamp·prevrandao(shadow_run.ENV_FIELDS) — 묶음이 아니라 따로 센다
사용: .venv/Scripts/python.exe evaluation/baselines/harness/l2_buckets.py --new b5_ga100c --old b4_ga100 --out b5c_vs_b4.buckets
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shadow_run as S      # noqa: E402

EXEC = S.EXEC
NEW_FIELDS = ("/deploy", "/prep", "/immutable_unprovided", "/ctor_args", "/libraries_linked", "/ctor_storage_cleared")
COINBASE = "/inject_plan_content/prestate/0x0000000000000000000000000000000000000000/balance"
ADDR_KEYS = ("/sloads", "/sstore_seq", "/inject_plan_content/target", "/inject_plan_content/tx/to",
             "/inject_plan_content/prestate/0x", "/inject_plan_content/exec_env/block.number",
             "/inject_plan_content/latest_block/number", "/inject_plan_content/reference/sstore_seq")


def load(n):
    with open(os.path.join(EXEC, n + ".jsonl"), encoding="utf-8") as f:
        return {json.loads(l)["case_id"]: json.loads(l) for l in f}


def plan(r):
    f = (r.get("inject_plan") or {}).get("file")
    if not f:
        return None, {}
    with open(os.path.join(EXEC, f), encoding="utf-8") as fp:
        d = json.load(fp)
    env = {}
    for sec, key in S.ENV_FIELDS:
        if key in (d.get(sec) or {}):
            env[f"{sec}.{key}"] = d[sec].pop(key)
    return d, env


def code_only_unprovided(a, pa, pb):
    """대상 코드 차이가 케이스가 주지 않은 immutable 자리 안에만 있는가."""
    t = pa["target"]
    ca = bytes.fromhex(((pa["prestate"].get(t) or {}).get("code") or "0x")[2:])
    cb = bytes.fromhex(((pb["prestate"].get(t) or {}).get("code") or "0x")[2:])
    if len(ca) != len(cb):
        return False, None
    spans = set()
    for u in a.get("immutable_unprovided") or []:
        for st in u["refs"]:
            spans.update(range(st, st + 32))
    diff = [i for i in range(len(ca)) if ca[i] != cb[i]]
    return all(i in spans for i in diff), len(diff)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--new", required=True)
    ap.add_argument("--old", required=True)
    ap.add_argument("--out", required=True)
    a_ = ap.parse_args()
    new, old = load(a_.new), load(a_.old)
    ctor_rows = {k for k, r in old.items() if any(not v["ok"] and v["reason"] == "ctor_revert" for v in r["H"].values())}
    addr_rows = {k for k, r in old.items() if r.get("ctor_args") in ("alias", "one")}
    res = {"new": a_.new, "old": a_.old, "rows": {}, "totals": collections.Counter(), "unclassified_total": 0,
           "only_new": sorted(set(new) - set(old)), "only_old": sorted(set(old) - set(new))}
    for k in sorted(set(new) & set(old)):
        a, b = new[k], old[k]
        pa, ea = plan(a)
        pb, eb = plan(b)
        paths = S._diff_paths(S._norm(a), S._norm(b)) + ["/inject_plan_content" + x for x in S._diff_paths(pa, pb)]
        row = {"n_paths": len(paths), "buckets": collections.Counter(), "unclassified": [],
               "env_differs": sorted(x for x in set(ea) | set(eb) if ea.get(x) != eb.get(x))}
        if k in ctor_rows:
            row["buckets"]["ctor_new"] = len(paths)
        else:
            code_ok = None
            for p in paths:
                if p.startswith(NEW_FIELDS):
                    row["buckets"]["new_fields"] += 1
                elif p.startswith(COINBASE):
                    row["buckets"]["coinbase"] += 1
                elif p.startswith("/materialize/immutables"):
                    row["buckets"]["immutables"] += 1
                elif k in addr_rows and p.startswith(ADDR_KEYS):
                    row["buckets"]["addr_rows"] += 1
                elif pa and pb and p == f"/inject_plan_content/prestate/{pa['target']}/code":
                    if code_ok is None:
                        code_ok, nbytes = code_only_unprovided(a, pa, pb)
                        row["code_diff_bytes"] = nbytes
                    if code_ok:
                        row["buckets"]["code_unprov"] += 1
                    else:
                        row["unclassified"].append(p)
                else:
                    row["unclassified"].append(p)
            if k in addr_rows:
                row["addr_row_exec_same"] = all(a.get(f) == b.get(f) for f in ("E1", "E2")) and \
                    (a.get("exit") or {}).get("kind") == (b.get("exit") or {}).get("kind") and \
                    (a.get("exit") or {}).get("return_data") == (b.get("exit") or {}).get("return_data")
        res["totals"].update(row["buckets"])
        res["unclassified_total"] += len(row["unclassified"])
        row["buckets"] = dict(row["buckets"])
        res["rows"][k] = row
    res["totals"] = dict(res["totals"])
    res["rows_with_unclassified"] = [k for k, r in res["rows"].items() if r["unclassified"]]
    res["ctor_rows"] = sorted(ctor_rows)
    res["addr_rows"] = sorted(addr_rows)
    with open(os.path.join(EXEC, a_.out + ".json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: res[k] for k in ("totals", "unclassified_total", "rows_with_unclassified", "only_new", "only_old")},
                     ensure_ascii=False))
    print("addr rows exec same:", {k.split("::")[-1][:40]: res["rows"][k].get("addr_row_exec_same") for k in addr_rows})
    print("rows:", len(res["rows"]), "ctor_rows:", len(ctor_rows), "addr_rows:", len(addr_rows))


if __name__ == "__main__":
    main()
