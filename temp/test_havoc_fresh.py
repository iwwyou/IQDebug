# -*- coding: utf-8 -*-
"""(2026-12-25, LOG_impl I-2026-12-24-218 이어서 156, 검증 VERIFY_I §114) Γ 의 깃발(havoc_all_state) 뒤 강한 쓰기 — 엔진 없음(StartNames 값 영역만).
깃발 뒤 강하게 쓴 자리(또는 그 앞부분)는 읽을 때 깃발의 ★ 를 받지 않는다. 깃발은 앞서 쓴 자리에도 ★ 를 준다. 합치기: 둘 다 깃발이면 교집합,
한쪽만 깃발이면 그쪽의 모음, 깃발이 없으면 비움. hcount 는 같음에 들지 않는다. 실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_havoc_fresh.py (1 초)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from Analyzer.StartNames import Gamma, STAR, parse as P, POLICY

fails = []


def check(name, cond, info=None):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {info}"))
    if not cond:
        fails.append(name)


assert POLICY.star is True
S = lambda *xs: frozenset(xs)
ST = lambda r: True                       # 모든 뿌리가 상태

g = Gamma(); g.havoc_all_state(); g.write(P("x"), S("p"))
check("깃발 뒤 강한 쓰기는 ★ 없이 쓴 값", g.read(P("x"), ST) == S("p"), g.read(P("x"), ST))
check("깃발 뒤 쓰지 않은 자리는 ★", STAR in g.read(P("y"), ST), g.read(P("y"), ST))
g = Gamma(); g.write(P("x"), S("p")); g.havoc_all_state()
check("쓴 뒤 깃발이면 ★ 를 받는다", STAR in g.read(P("x"), ST) and "p" in g.read(P("x"), ST), g.read(P("x"), ST))
g = Gamma(); g.havoc_all_state(); g.write(P("x"), S("p")); g.havoc_all_state()
check("깃발 → 쓰기 → 깃발이면 다시 ★", STAR in g.read(P("x"), ST), g.read(P("x"), ST))
g = Gamma(); g.havoc_all_state(); g.write(P("s"), S("t"))
check("앞부분을 깃발 뒤에 통째로 쓰면 아래 자리도 ★ 없음", STAR not in g.read(P("s.f"), ST), g.read(P("s.f"), ST))
g = Gamma(); g.havoc_all_state(); g.write(P("m[k]"), S("1"))
check("깃발 뒤 m[k] 만 쓰면 m[j] 는 ★", STAR in g.read(P("m[j]"), ST) and STAR not in g.read(P("m[k]"), ST),
      (g.read(P("m[j]"), ST), g.read(P("m[k]"), ST)))
g = Gamma(); g.havoc_all_state(); g.write(P("m[?]"), S("1"))
check("열쇠를 모르는 쓰기는 fresh 가 아니다", STAR in g.read(P("m[a]"), ST), g.read(P("m[a]"), ST))
g = Gamma(); g.havoc_all_state(); g.write(P("u"), S("p"))
check("지역(상태 아님)은 깃발과 무관", g.read(P("u"), lambda r: False) == S("p"))

# 합치기
a = Gamma(); a.havoc_all_state(); a.write(P("x"), S("p"))
b = Gamma(); b.havoc_all_state(); b.write(P("x"), S("q"))
j = Gamma.join(a, b)
check("둘 다 깃발·둘 다 강하게 씀 → ★ 없음", j.read(P("x"), ST) == S("p", "q"), j.read(P("x"), ST))
a = Gamma(); a.havoc_all_state(); a.write(P("x"), S("p"))
b = Gamma(); b.havoc_all_state()
j = Gamma.join(a, b)
check("둘 다 깃발·한쪽만 씀 → ★", STAR in j.read(P("x"), ST), j.read(P("x"), ST))
a = Gamma(); a.write(P("x"), S("p"))
b = Gamma(); b.havoc_all_state(); b.write(P("x"), S("q"))
j = Gamma.join(a, b)
check("한쪽만 깃발·그쪽이 씀 → ★ 없음(다른 쪽은 정확)", j.read(P("x"), ST) == S("p", "q"), j.read(P("x"), ST))
check("한쪽만 깃발 → 쓰지 않은 자리는 ★", STAR in j.read(P("y"), ST), j.read(P("y"), ST))
a = Gamma(); b = Gamma(); b.havoc_all_state(); b.write(P("x"), S("q"))
j = Gamma.join(a, b)
check("한쪽만 깃발·다른 쪽은 시작 값 → 시작 값과 쓴 값", j.read(P("x"), ST) == S("x", "q"), j.read(P("x"), ST))
a = Gamma(); a.write(P("x"), S("p")); b = Gamma(); b.write(P("x"), S("q"))
check("깃발이 없으면 fresh 는 비어 있다", Gamma.join(a, b).fresh == frozenset())

# 같음·복사·지역 지우기
a = Gamma(); a.havoc_all_state(); a.write(P("x"), S("p"))
b = Gamma(); b.havoc_all_state(); b.havoc_all_state(); b.write(P("x"), S("p"))
check("hcount 는 같음에 들지 않는다", a == b and a.hcount != b.hcount, (a.hcount, b.hcount))
c = a.copy(); c.write(P("y"), S("r"))
check("복사본의 쓰기는 원본 fresh 를 바꾸지 않는다", P("y") not in a.fresh and P("y") in c.fresh)
a.drop_local("x")
check("drop_local 은 그 뿌리의 fresh 를 지운다", all(p[0] != "x" for p in a.fresh))

print("FAILS", len(fails), fails)
sys.exit(1 if fails else 0)
