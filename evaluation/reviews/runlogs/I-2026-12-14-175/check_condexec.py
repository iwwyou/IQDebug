"""CondExec 의 논리 점검 — 엔진을 돌리지 않는다. 평가·정제·가능성 검사는 구간 두 변수만 아는 가짜다. 사용: check_condexec.py <고친 코드 폴더>"""
import contextlib, sys
sys.path.insert(0, sys.argv[1])
from types import SimpleNamespace as NS
from Domain.Interval import BoolInterval as B, UnsignedIntegerInterval as U
from Domain.IR import Expression as E
from Domain.Variable import Variables
from Utils.Helper import VariableEnv as VE
from Interpreter.Semantics.CondExec import CondExec, strip_tmps, is_tmp
I = lambda n: E(identifier=n, context="IdentifierExpContext")
L = lambda v: E(literal=str(v), context="LiteralExpContext")
C = lambda f, *a: E(function=I(f), arguments=list(a), operator="()", context="FunctionCallContext")
O = lambda l, op, r: E(left=l, operator=op, right=r, context="Op")
LOG = []


class Fake:
    def __init__(self):
        self._write_log, self.cap = None, True
        self.eval, self.ref, self.an = self, self, NS(storage=NS(HEAP="@heap", REF_SEP="\x1e"))
    def _is_bottom_env(self, e): return VE.is_bottom_env(e)
    @contextlib.contextmanager
    def _no_callee_capture(self):
        o, self.cap = self.cap, False
        try: yield
        finally: self.cap = o
    def call(self, f, args, env):
        if self.cap: LOG.append(f)
        t = env["t"].value
        def w():
            if self._write_log is not None: self._write_log.add("t")
        M = 2 ** 256 - 1
        if f == "inc": w(); env["t"].value = U(0, M, 256) if t.max_value == M else U(t.min_value + 1, t.max_value + 1, 256); return B(1, 1)
        if f == "dec": w(); env["t"].value = U(t.min_value - 1, t.max_value - 1, 256); return env["t"].value.copy()
        if f == "add":
            if t.max_value == 0: w(); env["t"].value = U(1, 1, 256); return B(1, 1)
            return B(0, 0)
        if f == "fail": env["t"].value = t.bottom(256); return None
        if f == "id": return args[0].copy()
    def evaluate_expression(self, e, env, a=None, b=None):
        if e.context == "IdentifierExpContext": return env[e.identifier].value
        if e.context == "LiteralExpContext": return U(int(e.literal), int(e.literal), 256)
        if e.context == "FunctionCallContext": return self.call(e.function.identifier, [self.evaluate_expression(x, env) for x in e.arguments], env)
        l, r, op = self.evaluate_expression(e.left, env), self.evaluate_expression(e.right, env), e.operator
        if l is None or r is None: return B(0, 1)
        if op == "&&": return B(min(l.min_value, r.min_value), min(l.max_value, r.max_value))
        if op == "||": return B(max(l.min_value, r.min_value), max(l.max_value, r.max_value))
        if op == ">": return B(int(l.min_value > r.max_value), int(l.max_value > r.min_value))
        if op == "==": return B(int(l.min_value == l.max_value == r.min_value == r.max_value), int(l.max_value >= r.min_value and r.max_value >= l.min_value))
    def update_variables_with_condition(self, env, c, want):
        with self._no_callee_capture():
            if c.operator == "==" and want and c.left.context == "IdentifierExpContext":
                v, k = env[c.left.identifier].value, int(c.right.literal); env[c.left.identifier].value = U(k, k, 256) if v.min_value <= k <= v.max_value else v.bottom(256)
    def _branch_feasible(self, env, c, want):
        if VE.is_bottom_env(env): return False
        with self._no_callee_capture():
            r = self.evaluate_expression(c, VE.copy_variables(env)); return (r.max_value == 1) if want else (r.min_value == 0)


def run(c, x, t, last=True):
    LOG.clear(); f = Fake()
    env = {n: Variables(identifier=n, value=U(a, b, 256), scope="state") for n, (a, b) in (("x", x), ("t", t))}
    e2, out = CondExec(f).execute(c, env)
    log = list(LOG)
    r = f.evaluate_expression(e2, VE.copy_variables(out)) if last and not VE.is_bottom_env(out) else None
    v = out["t"].value
    return (None if v.is_bottom() else (v.min_value, v.max_value)), (None if r is None else (r.min_value, r.max_value)), log, e2 is c and out is env, \
        all(not is_tmp(k) for k in strip_tmps(dict(out)))


CASES = [  # 이름, 조건, x, t, 기대(t, 조건값, 기록된 호출, 그대로인가)
    ("id(x) > 0 그대로", O(C("id", I("x")), ">", L(0)), (0, 10), (0, 0), ((0, 0), (0, 1), ["id"], True)),
    ("inc()", C("inc"), (1, 1), (0, 0), ((1, 1), (1, 1), ["inc"], False)),
    ("add()", C("add"), (1, 1), (0, 0), ((1, 1), (1, 1), ["add"], False)),
    ("inc() && inc()", O(C("inc"), "&&", C("inc")), (1, 1), (0, 0), ((2, 2), (1, 1), ["inc", "inc"], False)),
    ("inc() && t == 1", O(C("inc"), "&&", O(I("t"), "==", L(1))), (1, 1), (0, 0), ((1, 1), (1, 1), ["inc"], False)),
    ("t == 0 && inc()", O(O(I("t"), "==", L(0)), "&&", C("inc")), (1, 1), (0, 0), ((1, 1), (1, 1), ["inc"], False)),
    ("x > 5 && inc(), x=1", O(O(I("x"), ">", L(5)), "&&", C("inc")), (1, 1), (0, 0), ((0, 0), (0, 0), [], False)),
    ("x == 1 || inc(), x=1", O(O(I("x"), "==", L(1)), "||", C("inc")), (1, 1), (0, 0), ((0, 0), (1, 1), [], False)),
    ("dec() > 0", O(C("dec"), ">", L(0)), (1, 1), (3, 3), ((2, 2), (1, 1), ["dec"], False)),
    ("x > 5 && inc(), x=[0,10]", O(O(I("x"), ">", L(5)), "&&", C("inc")), (0, 10), (0, 0), ((0, 1), (0, 1), ["inc"], False)),
    ("x == 0 || fail(), x=[0,10]", O(O(I("x"), "==", L(0)), "||", C("fail")), (0, 10), (0, 0), ((0, 0), (1, 1), ["fail"], False)),
    ("x > 5 && fail(), x=1", O(O(I("x"), ">", L(5)), "&&", C("fail")), (1, 1), (0, 0), ((0, 0), (0, 0), [], False)),
    ("inc() && t == 5, t = 모름 — 값이 안 변해도 쓰기는 쓰기", O(C("inc"), "&&", O(I("t"), "==", L(5))), (1, 1), (0, 2 ** 256 - 1), ((0, 2 ** 256 - 1), (0, 1), ["inc"], False)),
    ("fail() > inc() — 왼쪽이 늘 revert 면 오른쪽은 실행하지 않는다", O(C("fail"), ">", C("inc")), (1, 1), (0, 0), ((0, 0), None, ["fail"], True)),
    ("(inc() && t == 1) && inc()", O(O(C("inc"), "&&", O(I("t"), "==", L(1))), "&&", C("inc")), (1, 1), (0, 0), ((2, 2), (1, 1), ["inc", "inc"], False)),
    ("id(t) == 0 && inc() — 왼쪽 호출이 읽은 값도 떠 둔다", O(O(C("id", I("t")), "==", L(0)), "&&", C("inc")), (1, 1), (0, 0), ((1, 1), (1, 1), ["id", "inc"], False)),
    ("add() == add() — 둘째는 거짓", O(C("add"), "==", C("add")), (1, 1), (0, 0), ((1, 1), None, ["add", "add"], False)),
    ("fail() 그대로", C("fail"), (1, 1), (0, 0), ((0, 0), None, ["fail"], True)),
    ("(inc()) 괄호", E(elements=[C("inc")], context="TupleExpressionContext"), (1, 1), (0, 0), None),
]
bad = 0
for nm, c, x, t, want in CASES:
    try:
        if want is None:
            f = Fake(); env = {n: Variables(identifier=n, value=U(0, 0, 256), scope="state") for n in "xt"}
            e2, out = CondExec(f).execute(c, env); ok = out["t"].value.max_value == 1 and is_tmp(e2.elements[0].identifier); got = e2
        else:
            got = run(c, x, t, want[1] is not None); ok = got[:4] == (want[0], got[1] if want[1] is None else want[1], want[2], want[3]) and got[4]
    except Exception as ex:                          # noqa: BLE001
        import traceback; traceback.print_exc(); ok, got = False, repr(ex)
    bad += not ok
    print("PASS" if ok else "FAIL", nm, "" if ok else "got %s want %s" % (got, want))
print("ALL PASSED" if not bad else "FAILED %d" % bad)
