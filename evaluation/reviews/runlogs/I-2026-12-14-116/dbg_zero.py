"""(I-116) 진단: zero_roots 결과와 `&&`·`||` 안 opaque 잎(사유·뿌리·0 대안)을 함수마다 찍는다. gen_cases 를 같은 프로세스에서 돌린다."""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import z3_ast as Z3A
_zr = Z3A.zero_roots
_build = Z3A.build
out = open(D / "dbg_zero.out", "w", encoding="utf-8")


def zr(b):
    r = _zr(b)
    out.write("FN %s zero_roots=%s placed_roots=%s unfilled=%s\n" % (b.f.get("name"), sorted(r), sorted({Z3A._root(k) for _s, k, _v in b.placed}),
              [(u["slot"], u["reason"][:30]) for u in b.unfilled]))
    return r


def build(walk, tr, vars_, fixed, addr_domain, rec):
    softs, _ar = Z3A.soft_list(walk, tr)
    for seq, kind, t, want, where, whys in softs:
        s = json.dumps(t, ensure_ascii=False)
        if '"&&"' in s or '"||"' in s:
            if '"opaque"' in s:
                ops = []
                st = [t]
                while st:
                    x = st.pop()
                    if isinstance(x, dict):
                        if x.get("t") == "opaque":
                            ops.append((x.get("why"), x.get("zroot")))
                        st += [v for v in x.values() if isinstance(v, (dict, list))]
                    elif isinstance(x, list):
                        st += x
                out.write("  %s line %s opaque=%s\n" % (kind, where.get("line"), ops))
    return _build(walk, tr, vars_, fixed, addr_domain, rec)


Z3A.zero_roots = zr
Z3A.build = build
import os, contextlib, io
import gen_cases
defs = [x for x in (D / "defs_dbg.txt").read_text(encoding="utf-8").split("\n") if x]
os.environ["IQDEBUG_GEN_DEFS"] = "\x1f".join(defs)
for tgt in sorted({x.split("|")[1] for x in defs}):
    with contextlib.redirect_stdout(io.StringIO()):
        gen_cases.worker(tgt, "dbg", False)
out.close()
