"""(LOG_impl I-163) tv9 Asset.markAsRedeemed 진단 — 칸 도출과 해석(ownerOf dispatch, owner 읽기). 엔진 1 프로세스."""
import contextlib, io, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "evaluation", "Dataset")]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import f0_measure as F
import engine_api
TSUB = "QuillAudits-Amplify Smart Contract/contracts-d8af5f11f3b6ab59d09a56ebc229012900dc1cc8/protocol/contracts/Asset/Asset.sol"
info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][TSUB]
root = F.DEPS / info["deps"]
source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
def sess():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
        s.analyze_source(source)
        s.set_target_param_types(["uint256"])
        st = s.structure(contract="Asset", func="markAsRedeemed")
    return s, st
s, st = sess()
print("slots:", [(d.kind, d.key, d.valueKind) for d in st.debug_slots])
print("resolution:", s.target_resolution())
mode = sys.argv[1] if len(sys.argv) > 1 else "case"
vals = {"tokenId": {"t": "interval", "lo": "10", "hi": "10"},
        "msg.sender": {"t": "address", "id": 1390849295786071768276380950238675083608645509734},
        "owner": {"t": "address", "id": 65537}, "_tokens[tokenId].redeemed": {"t": "bool", "v": "true"}}
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    ev = s.evaluate(vals, contract="Asset", func="markAsRedeemed")
print("diag:", [(d.message if hasattr(d, "message") else d) for d in ev.diagnostics])
print("callees:", list(ev.callees))
for k, c in ev.callees.items():
    for n in c.nodes:
        stt = getattr(n, "state", None)
        if stt and any(x in json.dumps(stt, default=str) for x in ("owner", "_owners")):
            print(" ", k, getattr(n, "id", None), getattr(n, "src_line", None), json.dumps(stt, default=str, ensure_ascii=False)[:400])
print("--- owner/_owners per node")
for k, c in list(ev.callees.items()) + [("TARGET", ev.cfg)]:
    for n in c.nodes:
        stt = getattr(n, "state", None) or {}
        sel = {x: stt[x] for x in stt if x in ("owner", "_owners[10]", "_owners", "tokenId") or x.startswith("_owners")}
        print(" ", k[-16:], getattr(n, "id", None), getattr(n, "src_line", None), getattr(n, "label", getattr(n, "kind", None)), json.dumps(sel, default=str, ensure_ascii=False)[:300])
print("top_vars:", [(t.name if hasattr(t, "name") else t) for t in ev.top_vars][:20])
