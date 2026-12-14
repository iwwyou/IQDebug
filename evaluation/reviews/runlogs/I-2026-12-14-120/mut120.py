"""(I-120) d2-b.14 회귀의 돌연변이 확인 — 조건 하나를 끈 코드로 test_gen_cases 의 해당 부분을 돌려 어떤 단언이 깨지는지 본다.
calldata_read(27-62, calldata_part):
  final(그대로 — 모두 ok) | novis(visibility 조건 끔 → extOffs·pubCallsInternal 음성이 깨져야) | nothis(this.f() 조건 끔 → _viaThis 음성이 깨져야)
  | noyul(Yul calldataload·calldatasize 기록 끔 → _offs·_viaHelper 양성이 깨져야) | nosig(msg.sig 기록 끔 → _sigOf 양성이 깨져야)
(A)·(B)(callsite_part):
  finalAB(그대로 — 모두 ok) | noA(호출 자리 치환으로 다시 묶지 않음 → burnFrom 양성이 깨져야)
  | noB(bool 조건 사슬을 알아보지 않음 → draw·drawRev·drawClosed 양성이 깨져야) | noBskip(사슬 if 를 검사로 적음 → peek 음성이 깨져야)
사용: mut120.py <mode>"""
import sys, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "evaluation", "Dataset"), os.path.join(ROOT, "temp")]
mode = sys.argv[1]
sys.argv = ["x"]
import ast_conds as AC
if mode == "novis":
    AC.Walk._calldata_scope = lambda self: not self._this_ctx
elif mode == "nothis":
    AC.Walk._calldata_scope = lambda self: self.fn.get("visibility") in ("internal", "private")
elif mode == "noyul":
    AC.CALLDATA_READ = set()
elif mode == "nosig":
    _orig_walk = AC.Walk._walk
    def _walk(self, n, *a, **k):
        if isinstance(n, dict) and n.get("nodeType") == "MemberAccess" and n.get("memberName") == "sig":
            n = dict(n, memberName="sig_off")
        return _orig_walk(self, n, *a, **k)
    AC.Walk._walk = _walk
elif mode == "noA":
    AC.Walk.call_ret = lambda self, n, sub: self._call_ret.get(id(n))
    AC.Walk.rebind = staticmethod(lambda n, s, sub: s)
elif mode == "noB":
    AC._bool_selector = lambda cd: None
elif mode == "noBskip":
    _orig_init = AC.Walk.__init__
    class _NoAdd(set):
        def __ior__(self, other):
            return self
    _orig_ds = AC.Walk._descend
    def _descend(self, *a, **k):
        if not isinstance(self._sel_ifs, _NoAdd):
            self._sel_ifs = _NoAdd()
        return _orig_ds(self, *a, **k)
    AC.Walk._descend = _descend
import test_gen_cases as T
if mode in ("finalAB", "noA", "noB", "noBskip"):
    T.callsite_part()
else:
    T.calldata_part()
print("mode=%s fails=%d" % (mode, T.fails))
