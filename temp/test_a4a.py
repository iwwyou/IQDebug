# -*- coding: utf-8 -*-
"""(B-2026-12-15-361) A4 (a) 순수 python 시험 — 엔진·solc·생성기 실행·anvil·forge 없음(손으로 만든 solc AST 마디, 가짜 walk).
usage: .venv/Scripts/python.exe temp/test_a4a.py   — 본 폴더 evaluation/Dataset 의 생성기 판. (B-2026-12-15-400 에서 runlogs 로부터 temp/ 로 옮김 — 본 폴더 판만 시험한다. 옛 new|old 인자와 before/ 견줌은 runlogs 의 원본에 남는다.)
보는 것:
  1. z3_ast.Tr(typed=True) → ext_expr.Conv 가 삼항 cond·단항 ~·정수 → enum 형변환(uint8 + enum_size)·비트 연산(& | ^ << >>)·unchecked 단항 - 을
     설계 §3-6 꼴 expr 로 적는다(예전 판은 Unresolved → expr null).
  2. 값: 생성기 ext_expr.evaluate 와 baseline 하네스 case_v2.expr_eval 이 같은 입력에서 같은 값 또는 둘 다 되돌림(NoRow ↔ None).
     하네스 계산이 Solidity 0.8 규칙의 기준이다(B-312·313 에서 forge 로 맞춘 규칙).
  3. z3 단계(typed=False)의 나무: 삼항·enum 형변환은 z3 단계도 번역(B-2026-12-15-532), ~·비트는 그대로 opaque(다-중간, 고치지 않음).
     출처: 사용자 결정(검증 세션 전달 VERIFY_I 20:00:55, 원문 "1. 라랑 다-작음 정도 하고 다-중간, 다-큼은 별도로 인지해야될 이슈로 적어줘")·LOG_baseline B-532.
     새 기대의 마디 꼴은 typed 단계와 같은 설계 §3-6 의 cond·cast+enum_size(멤버 수 = 선언 차례 0..n−1).
화면에는 ok/FAIL 과 합만."""
import importlib.util, itertools, os, sys, types
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))                                 # 저장소 뿌리(IQDebug)
DS = os.path.join(ROOT, "evaluation", "Dataset")
SRC = DS
HARNESS = os.path.join(ROOT, "evaluation", "baselines", "harness")
sys.path[:0] = [ROOT, DS]


def load(name, fp):
    spec = importlib.util.spec_from_file_location(name, fp)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


# z3_ast 는 make_cases(엔진 모듈을 끌어옴)·z3_plan 을 import 한다 — 시험은 Tr 만 쓰므로 빈 대역으로 막는다(엔진을 불러오지 않는다)
sys.modules["make_cases"] = types.ModuleType("make_cases")
zp = types.ModuleType("z3_plan"); zp.Z3Plan = type("Z3Plan", (), {}); sys.modules["z3_plan"] = zp
load("ast_conds", os.path.join(DS, "ast_conds.py"))
Z3A = load("z3_ast_t", os.path.join(SRC, "z3_ast.py"))
EX = load("ext_expr_t", os.path.join(SRC, "ext_expr.py"))
sys.path.insert(0, HARNESS)
V = load("case_v2_t", os.path.join(HARNESS, "case_v2.py"))
ok = []


def check(name, cond):
    ok.append(bool(cond))
    print("ok  " if cond else "FAIL", name)


# ---- 손으로 만든 solc AST 마디 -------------------------------------------------
_id = itertools.count(1000)


def ty(ts):
    return {"typeDescriptions": {"typeString": ts}}


def ident(name, ts):
    return {"id": next(_id), "nodeType": "Identifier", "name": name, **ty(ts)}


def num(v, ts=None):
    return {"id": next(_id), "nodeType": "Literal", "kind": "number", "value": str(v), **ty(ts or "int_const %d" % v)}


def un(o, a, ts, unc=False):
    return {"id": next(_id), "nodeType": "UnaryOperation", "operator": o, "prefix": True, "subExpression": a, "_unc": unc, **ty(ts)}


def bn(o, l, r, ts, unc=False):
    return {"id": next(_id), "nodeType": "BinaryOperation", "operator": o, "leftExpression": l, "rightExpression": r, "_unc": unc, **ty(ts)}


def cond(c, a, b, ts):
    return {"id": next(_id), "nodeType": "Conditional", "condition": c, "trueExpression": a, "falseExpression": b, **ty(ts)}


ENUM_ID, ENUM_BAD = 77, 78
NODES = {ENUM_ID: {"id": ENUM_ID, "nodeType": "EnumDefinition", "name": "E", "members": [{"name": "A"}, {"name": "B"}, {"name": "C"}]}}


def enum_cast(a, decl=ENUM_ID):
    return {"id": next(_id), "nodeType": "FunctionCall", "kind": "typeConversion", "arguments": [a],
            "expression": {"id": next(_id), "nodeType": "Identifier", "name": "E", "referencedDeclaration": decl, **ty("type(enum C.E)")},
            **ty("enum C.E")}


class FakeAst:
    nodes = NODES

    def in_unchecked(self, n):
        return bool(n.get("_unc"))


class FakeWalk:
    ast = FakeAst()

    def const(self, n, sub):
        if n.get("nodeType") == "Literal" and n.get("kind") == "number":
            return ("int", int(n["value"]))
        return None

    def render(self, n, sub, *a):
        return n["name"] if n.get("nodeType") == "Identifier" else None


SNAP = {"loops": set(), "local_written": set()}


def to_expr(n, names, want=None, typed=True):
    tr = Z3A.Tr(FakeWalk(), lambda k: k in names, set(), typed=typed)
    t = tr.tree(n, {}, SNAP, set(), [])
    if not typed:
        return t
    return EX.Conv(lambda k: k in names).node(t, want)


def gen_val(e, env):
    v = EX.evaluate(e, lambda k: env[k])
    return None if v is None else int(v)


def harness_val(e, env, types_):
    case = {"addresses": {}, "params": [{"name": k, "type": types_[k], "value": v} for k, v in env.items()]}
    try:
        return int(V.expr_eval(e, case, None, None)[0])
    except V.NoRow:
        return None


def agree(name, n, types_, grid, want=None):
    """n 을 expr 로 적고, grid 의 모든 입력에서 생성기 값 == 하네스 값(둘 다 None = 되돌림 포함)."""
    try:
        e = to_expr(n, set(types_), want)
    except EX.Unresolved as u:
        check("%s: expr 로 적음 (Unresolved %s)" % (name, u), False)
        return None
    bad, rev = [], 0
    for vals in grid:
        env = dict(zip(types_, vals))
        try:
            g = gen_val(e, env)
        except EX.Unresolved as u:
            g = "Unresolved:%s" % u
        h = harness_val(e, env, types_)
        rev += g is None
        if g != h:
            bad.append((env, g, h))
    check("%s: %d 입력에서 생성기 = 하네스 (되돌림 %d)%s" % (name, len(grid), rev, "" if not bad else " 첫 다름 %r" % (bad[0],)), not bad)
    return e


U8 = [0, 1, 2, 127, 128, 254, 255]
I8 = [-128, -127, -1, 0, 1, 126, 127]

# 1. 삼항
c, x, y = ident("c", "bool"), ident("x", "uint8"), ident("y", "uint8")
e = agree("삼항 c ? x : y (uint8)", cond(c, x, y, "uint8"), {"c": "bool", "x": "uint8", "y": "uint8"},
          [(cv, a, b) for cv in (True, False) for a in U8 for b in (0, 255)])
check("삼항: cond·then·else 꼴", isinstance(e, dict) and set(e) == {"cond", "then", "else"})
e = agree("삼항 리터럴 갈래 c ? 1 : 300 (uint16)", cond(ident("c", "bool"), num(1), num(300), "uint16"), {"c": "bool"}, [(True,), (False,)])
check("삼항 리터럴 갈래의 const 타입 = 삼항식 타입 uint16", isinstance(e, dict) and e["then"].get("type") == "uint16" and e["else"].get("type") == "uint16")
agree("삼항 안 고른 갈래의 0 나눔은 되돌리지 않음 c ? x : x / y (uint256)",
      cond(ident("c", "bool"), ident("x", "uint256"), bn("/", ident("x", "uint256"), ident("y", "uint256"), "uint256"), "uint256"),
      {"c": "bool", "x": "uint256", "y": "uint256"}, [(cv, 7, yv) for cv in (True, False) for yv in (0, 2)])
agree("삼항 + 1 넘침 (c ? x : y) + 1 (uint8 checked)",
      bn("+", cond(ident("c", "bool"), ident("x", "uint8"), ident("y", "uint8"), "uint8"), num(1), "uint8"),
      {"c": "bool", "x": "uint8", "y": "uint8"}, [(cv, a, b) for cv in (True, False) for a in U8 for b in (0, 255)])
agree("조건이 비교인 삼항 x > y ? x - y : y - x (uint8)",
      cond(bn(">", ident("x", "uint8"), ident("y", "uint8"), "bool"), bn("-", ident("x", "uint8"), ident("y", "uint8"), "uint8"),
           bn("-", ident("y", "uint8"), ident("x", "uint8"), "uint8"), "uint8"),
      {"x": "uint8", "y": "uint8"}, [(a, b) for a in U8 for b in U8])

# 2. 단항 ~
agree("~x (uint8)", un("~", ident("x", "uint8"), "uint8"), {"x": "uint8"}, [(a,) for a in U8])
agree("~x (int8)", un("~", ident("x", "int8"), "int8"), {"x": "int8"}, [(a,) for a in I8])
agree("~x (uint256)", un("~", ident("x", "uint256"), "uint256"), {"x": "uint256"}, [(0,), (1,), (2 ** 256 - 1,), (2 ** 255,)])
agree("~x + 1 (uint8 unchecked)", bn("+", un("~", ident("x", "uint8"), "uint8"), num(1), "uint8", unc=True), {"x": "uint8"}, [(a,) for a in U8])

# 3. 정수 → enum 형변환
e = agree("E(x) (enum 3 멤버, x uint256)", enum_cast(ident("x", "uint256")), {"x": "uint256"}, [(a,) for a in (0, 1, 2, 3, 4, 255, 256)])
check("enum 형변환: cast uint8 + enum_size 3", isinstance(e, dict) and e.get("cast") == "uint8" and e.get("enum_size") == 3)
check("enum 형변환: 3 이상은 생성기 되돌림(None)", isinstance(e, dict) and gen_val(e, {"x": 3}) is None and gen_val(e, {"x": 256}) is None
      and gen_val(e, {"x": 2}) == 2)
agree("E(x + 1) (enum, x uint8 checked)", enum_cast(bn("+", ident("x", "uint8"), num(1), "uint8")), {"x": "uint8"}, [(a,) for a in U8])
agree("E(c ? 0 : 2) 리터럴 갈래", enum_cast(cond(ident("c", "bool"), num(0), num(2), "uint8")), {"c": "bool"}, [(True,), (False,)])
try:
    to_expr(enum_cast(ident("x", "uint256"), decl=ENUM_BAD), {"x"})
    check("선언을 모르는 enum 형변환은 Unresolved", False)
except EX.Unresolved as u:
    check("선언을 모르는 enum 형변환은 Unresolved(%s)" % u, str(u) in ("enum_size_unknown", "cast:enum"))

# 4. 비트 연산·시프트
for o in ("&", "|", "^"):
    agree("x %s y (uint8)" % o, bn(o, ident("x", "uint8"), ident("y", "uint8"), "uint8"), {"x": "uint8", "y": "uint8"}, [(a, b) for a in U8 for b in U8])
    agree("x %s y (int16)" % o, bn(o, ident("x", "int16"), ident("y", "int16"), "int16"), {"x": "int16", "y": "int16"},
          [(a, b) for a in (-32768, -1, 0, 5, 32767) for b in (-2, 0, 3, 32767)])
for o in ("<<", ">>"):
    agree("x %s s (uint8, s uint256)" % o, bn(o, ident("x", "uint8"), ident("s", "uint256"), "uint8"), {"x": "uint8", "s": "uint256"},
          [(a, s) for a in U8 for s in (0, 1, 7, 8, 300)])
    agree("x %s s (int16, s uint256)" % o, bn(o, ident("x", "int16"), ident("s", "uint256"), "int16"), {"x": "int16", "s": "uint256"},
          [(a, s) for a in (-32768, -3, -1, 0, 5, 16384, 32767) for s in (0, 1, 15, 16, 300)])
e = agree("x << 3 (uint8, 리터럴 오른쪽)", bn("<<", ident("x", "uint8"), num(3), "uint8"), {"x": "uint8"}, [(a,) for a in U8])
check("시프트 리터럴 오른쪽의 const 타입 = uint256(결과 타입 uint8 이 아님)", isinstance(e, dict) and e["r"].get("type") == "uint256")
e = agree("x >> 300 (uint8, 리터럴 300)", bn(">>", ident("x", "uint8"), num(300), "uint8"), {"x": "uint8"}, [(a,) for a in U8])

# 5. 단항 - 의 unchecked
agree("-x (int8 checked)", un("-", ident("x", "int8"), "int8"), {"x": "int8"}, [(a,) for a in I8])
e = agree("-x (int8 unchecked)", un("-", ident("x", "int8"), "int8", unc=True), {"x": "int8"}, [(a,) for a in I8])
check("unchecked 단항 -: -(-128) = -128(감김), checked 는 되돌림",
      isinstance(e, dict) and e.get("unchecked") is True and gen_val(e, {"x": -128}) == -128)

# 6. z3 단계(typed=False): ~·비트 연산은 그대로 opaque(다-중간) · (B-2026-12-15-532) 삼항·enum 형변환은 z3 단계도 옮긴다
for name, n, why in (("~", un("~", ident("x", "uint8"), "uint8"), "side_effect:~"),
                     ("&", bn("&", ident("x", "uint8"), ident("y", "uint8"), "uint8"), "bitop:&"),
                     ("<<", bn("<<", ident("x", "uint8"), num(1), "uint8"), "bitop:<<")):
    t = to_expr(n, {"c", "x", "y"}, typed=False)
    check("z3 단계 %s → opaque(%s) 그대로" % (name, why), t == {"t": "opaque", "why": why})
t = to_expr(cond(ident("c", "bool"), ident("x", "uint8"), ident("y", "uint8"), "uint8"), {"c", "x", "y"}, typed=False)
check("z3 단계 삼항 → cond 마디(조건·두 갈래 ref, B-532)",
      t == {"t": "cond", "c": {"t": "ref", "label": "c"}, "a": {"t": "ref", "label": "x"}, "b": {"t": "ref", "label": "y"}})
t = to_expr(enum_cast(ident("x", "uint256")), {"x"}, typed=False)
check("z3 단계 enum 형변환 → cast(enum_size 3, 멤버 수 = 선언 차례 0..2, B-532)",
      t == {"t": "cast", "type": "enum C.E", "a": {"t": "ref", "label": "x"}, "enum_size": 3})
t = to_expr(un("-", ident("x", "int8"), "int8", unc=True), {"x"}, typed=False)
check("z3 단계 단항 - 에 unc·ty 가 붙지 않음", t == {"t": "neg", "a": {"t": "ref", "label": "x"}})
print(sum(ok), "/", len(ok))
sys.exit(0 if all(ok) else 1)
