"""(LOG_impl I-163) Asset.markAsRedeemed 칸 덮기 감사(slot_audit). 엔진 1 프로세스."""
import contextlib, io, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], "none"]
import builtins
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "probe_asset.py"), encoding="utf-8").read().split("mode = sys.argv")[0]
exec(compile(_src, "probe_asset_head", "exec"))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    au = s.slot_audit()
print(json.dumps(au, default=str, ensure_ascii=False, indent=1)[:6000])
