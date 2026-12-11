import sys, os, json
H = r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug\evaluation\baselines\harness"
sys.path.insert(0, H)
import case_v2 as V, run_exec_v2 as R
SLOTS = [0x9a2017b9a8a10fd4544a0d20f0db04e8c6f12570175c162a2f3afdf71ad19b82,
         0xe814ce2ebd717fad1576bfe54fa2c1e6e60fd18fc63da75c9964d4897b986199]
FILL = int("ab" * 32, 16)            # 256 비트 전부 0 아닌 값
orig = V.storage_words
mode = {"on": False}
def patched(case, addr, idx, extra_rows=()):
    words, unres, merged = orig(case, addr, idx, extra_rows)
    if mode["on"] and case["case_kind"] == "C0":
        have = {s for s, _, _ in words}
        assert not (have & set(SLOTS)), "slot already in case"
        words = list(words) + [(s, FILL, None) for s in SLOTS]
    return words, unres, merged
V.storage_words = patched
by_def = R.load_cases()
d = next(k for k, v in by_def.items() if v[0][1]["contract"] == "Tribe" and v[0][1]["sig"].startswith("transferFrom("))
items = by_def[d]; fp0 = items[0][0]
tid = os.path.basename(os.path.dirname(fp0)); key = os.path.basename(fp0).rsplit("__", 1)[0].replace(".", "_")
res = {}
for on in (False, True):
    mode["on"] = on
    r = next(x for x in V.run_function(tid, [c for _, c in items], key) if x["case_kind"] == "C0")
    ex = r["exit"]
    res[on] = r
    print("inject" if on else "base  ", ex["kind"], ex.get("return_data"), r["path_sig"], len(r["statements"]),
          "sloads", [(s["slot"][:10], s["in_case"], s["written_before"], s["value"][:18]) for s in r["sloads"] if int(s["slot"],16) in SLOTS])
a, b = res[False], res[True]
print("same exit/path/return/stmts:", a["exit"]["kind"]==b["exit"]["kind"], a["path_sig"]==b["path_sig"],
      a["exit"].get("return_data")==b["exit"].get("return_data"), a["statements"]==b["statements"])
