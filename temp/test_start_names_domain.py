"""Analyzer/StartNames — Γ 의 값 영역과 고정점만(엔진 없음). evaluation/SLOT_START_NAME_DESIGN.md 2·8 절."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import networkx as nx
from Analyzer.StartNames import Gamma, TOP, ANY, parse, ptext, single, keys_may_equal, run, POLICY, STAR

fails = []
check0 = POLICY.star is True                 # 기본 = ★ (사용자 결정 2026-12-22)
POLICY.star = False                          # 아래 앞부분은 ⊤ 정책(앞 판)으로 값 영역을 본다 — 끝에서 ★ 정책을 따로 본다



def check(name, cond, info=None):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {info}"))
    if not cond:
        fails.append(name)


check("기본 정책 = ★", check0)
P = parse
S = lambda *xs: frozenset(xs)

# 글 ↔ 자리
check("parse·ptext 왕복", ptext(P("m[a].f[b+1]")) == "m[a].f[b+1]" and P("m[a](x)") is None)
# 열쇠 겹침: 상수끼리만 확실히 다름
check("서로 다른 상수 = 겹치지 않음", not keys_may_equal("1", "2") and not keys_may_equal("uint256(1)", "0x2"))
check("같은 상수(형변환) = 겹침", keys_may_equal("uint256(1)", "0x1"))
check("이름·식 = 겹칠 수 있음", keys_may_equal("a", "b") and keys_may_equal("a", "1") and keys_may_equal("a+1", "a+2"))

# (나) owner = a; balances[owner] → Start(owner) = a
g = Gamma()
check("없는 자리 = 시작 값 {자기}", g.read(P("owner")) == S("owner"))
g.write(P("owner"), S("a"))
check("(나) 강한 갱신 뒤 Start(owner) = a", single(g.read(P("owner"))) == "a")
check("3층: 쓴 뒤 읽기는 입력 아님", not g.is_input(P("owner")))

# (가) old = owner; owner = a → Γ(old) = {owner}, Γ(owner) = {a}
g = Gamma()
g.write(P("old"), g.read(P("owner")))
g.write(P("owner"), S("a"))
check("(가) 담아 둔 지역변수 = 시작의 owner", single(g.read(P("old"))) == "owner" and single(g.read(P("owner"))) == "a")

# (다) 같은 열쇠 = 강한, 겹칠 수 있는 열쇠 = 약한, 다른 상수 = 그대로
g = Gamma()
g.write(P("m[a]"), S("5"))
check("같은 열쇠 읽기 = 강한 값", g.read(P("m[a]")) == S("5") and not g.is_input(P("m[a]")))
v = g.read(P("m[b]"))
check("겹칠 수 있는 열쇠 읽기 = {자기, 쓴 값} (약한)", v == S("m[b]", "5") and g.is_input(P("m[b]")) and single(v) is None)
g2 = Gamma(); g2.write(P("m[1]"), S("5"))
check("다른 상수 열쇠는 그대로", g2.read(P("m[2]")) == S("m[2]"))
g.write(P("m[b]"), S("7"))
check("뒤의 겹칠 수 있는 쓰기는 앞 강한 항목에 약하게 더함", g.read(P("m[a]")) == S("5", "7") and g.read(P("m[b]")) == S("7"))

# 열쇠를 모르는 쓰기
g = Gamma(); g.write(P("m[?]"), S("9"))
check("ANY 열쇠 쓰기 = 모든 항목에 약하게", g.read(P("m[x]")) == S("m[x]", "9") and g.read(P("m[1]")) == S("m[1]", "9"))
check("ANY 쓰기는 다른 뿌리와 무관", g.read(P("n[x]")) == S("n[x]"))

# 통째 쓰기와 아래 자리
g = Gamma(); g.write(P("s"), S("t"))
check("통째로 쓴 뒤 멤버 = 시작 식의 멤버", g.read(P("s.f")) == S("t.f"))
g = Gamma(); g.write(P("s.f"), S("1"))
check("멤버만 쓴 뒤 통째 읽기 = ⊤", g.read(P("s")) is TOP and g.read(P("s.g")) == S("s.g"))
g = Gamma(); g.write(P("s.f"), S("1")); g.write(P("s"), S("t"))
check("멤버 쓴 뒤 통째로 다시 쓰면 멤버 항목은 무효", g.read(P("s.f")) == S("t.f"))

# ⊤ 들
g = Gamma(); g.havoc_all_state()
check("sstore·delegatecall 뒤 상태 = ⊤, 지역은 그대로",
      g.read(P("x"), is_state=lambda r: r == "x") is TOP and g.read(P("u"), is_state=lambda r: r == "x") == S("u"))
g = Gamma(); g.havoc_root("m")
check("뿌리 ⊤", g.read(P("m[k].f")) is TOP and g.is_input(P("m[k]")))

# 합치기 = 합집합, 빠진 쪽은 자기
a = Gamma(); a.write(P("x"), S("1"))
b = Gamma()
j = Gamma.join(a, b)
check("갈래 합치기: {1} ∪ {x}", j.read(P("x")) == S("1", "x") and j.is_input(P("x")))
b.write(P("x"), S("2"))
check("갈래 합치기: {1} ∪ {2} — Start 없음, 입력 아님", Gamma.join(a, b).read(P("x")) == S("1", "2")
      and single(Gamma.join(a, b).read(P("x"))) is None and not Gamma.join(a, b).is_input(P("x")))

# 대입은 모음 전체를 넘긴다(검증 세션 메모 2026-12-22): Γ(y) = {a, b} 이면 x = y 뒤 Γ(x) = {a, b}
g = Gamma(); g.write(P("y"), S("a", "b")); g.write(P("x"), g.read(P("y")))
check("대입은 모음 전체를 넘긴다 — Start 는 하나일 때만", g.read(P("x")) == S("a", "b") and single(g.read(P("x"))) is None)

# 고정점: 반복 안에서 바뀌면 ⊤
class N:
    def __init__(self, name, sts):
        self.name, self.statements = name, sts

    def __repr__(self):
        return self.name


e, h, body, ex = N("entry", ["x=0"]), N("head", []), N("body", ["x=x+1"]), N("exit", ["read"])
G = nx.DiGraph(); G.add_edges_from([(e, h), (h, body), (body, h), (h, ex)])


def tr(n, i, st, g):
    g = g.copy()
    if st == "x=0":
        g.write(P("x"), S("0"))
    elif st == "x=x+1":
        v = g.read(P("x"))
        g.write(P("x"), TOP if v is TOP else frozenset(t + "+1" for t in v))
    return g


before, out, _ = run(G, e, Gamma(), tr, loop_heads=[h])
check("반복 안에서 바뀐 이름 = ⊤ (반복 뒤)", before[(id(ex), 0)].read(P("x")) is TOP)
check("반복 앞은 그대로", before[(id(e), 0)].read(P("x")) == S("x"))

# 반복 안에서 바뀌지 않는 이름은 그대로
e2, h2, b2, x2 = N("entry", ["y=a"]), N("head", []), N("body", ["noop"]), N("exit", ["read"])
G2 = nx.DiGraph(); G2.add_edges_from([(e2, h2), (h2, b2), (b2, h2), (h2, x2)])


def tr2(n, i, st, g):
    g = g.copy()
    if st == "y=a":
        g.write(P("y"), S("a"))
    return g


before2, _, _ = run(G2, e2, Gamma(), tr2, loop_heads=[h2])
check("반복 안에서 바뀌지 않으면 그대로", before2[(id(x2), 0)].read(P("y")) == S("a"))

# 넓히기는 자랄 때만(검증 세션 메모): owner = a; for(..) { owner = a; } → 반복 뒤에도 {a}
e5, h5, b5, x5 = N("entry", ["o=a"]), N("head", []), N("body", ["o=a"]), N("exit", ["read"])
G5 = nx.DiGraph(); G5.add_edges_from([(e5, h5), (h5, b5), (b5, h5), (h5, x5)])


def tr5(n, i, st, g):
    g = g.copy()
    if st == "o=a":
        g.write(P("owner"), S("a"))
    elif st == "f=true":
        g.write(P("flag"), S("true"))
    elif st == "f=false":
        g.write(P("flag"), S("false"))
    return g


b5_, _, _ = run(G5, e5, Gamma(), tr5, loop_heads=[h5])
check("반복 안에서 같은 값을 다시 써도 자라지 않으면 그대로 {a}", single(b5_[(id(x5), 0)].read(P("owner"))) == "a",
      b5_[(id(x5), 0)].read(P("owner")))
e6, h6, b6, x6 = N("entry", ["f=false"]), N("head", []), N("body", ["f=true"]), N("exit", ["read"])
G6 = nx.DiGraph(); G6.add_edges_from([(e6, h6), (h6, b6), (b6, h6), (h6, x6)])
b6_, _, _ = run(G6, e6, Gamma(), tr5, loop_heads=[h6])
check("유한하게 자라면 합집합에서 선다 {false, true} — 입력 아님", b6_[(id(x6), 0)].read(P("flag")) == S("false", "true")
      and not b6_[(id(x6), 0)].is_input(P("flag")), b6_[(id(x6), 0)].read(P("flag")))

# (4층 안, 미정) ★ 정책: `total = 0; for(..) total += x;` 의 total 은 입력이 아니다, 반복에서 쓰지 않은 갈래의 자기 값은 남는다
from Analyzer.StartNames import POLICY, STAR
POLICY.star = True
try:
    e3, h3, b3, x3 = N("entry", ["t=0"]), N("head", []), N("body", ["t+=x"]), N("exit", ["read"])
    G3 = nx.DiGraph(); G3.add_edges_from([(e3, h3), (h3, b3), (b3, h3), (h3, x3)])

    def tr3(n, i, st, g):
        g = g.copy()
        if st == "t=0":
            g.write(P("t"), S("0"))
        elif st == "t+=x":
            v = g.read(P("t"))
            g.write(P("t"), TOP if v is TOP else frozenset(STAR if STAR in s else s + "+x" for s in v))
        return g

    b3_, _, _ = run(G3, e3, Gamma(), tr3, loop_heads=[h3])
    v3 = b3_[(id(x3), 0)].read(P("t"))
    check("★: total = 0 뒤 반복 += → {★}, 입력 아님", v3 == S(STAR) and not b3_[(id(x3), 0)].is_input(P("t")), v3)
    e4, h4, b4, x4 = N("entry", []), N("head", []), N("body", ["t+=x"]), N("exit", ["read"])
    G4 = nx.DiGraph(); G4.add_edges_from([(e4, h4), (h4, b4), (b4, h4), (h4, x4)])
    b4_, _, _ = run(G4, e4, Gamma(), tr3, loop_heads=[h4])
    v4 = b4_[(id(x4), 0)].read(P("t"))
    check("★: 시작 값에서 반복 += → {t, ★}, 입력", v4 == S("t", STAR) and b4_[(id(x4), 0)].is_input(P("t")), v4)
    g = Gamma(); g.havoc_all_state()
    check("★: 모르는 비-view 호출 뒤 상태 = {자기, ★}", g.read(P("x")) == S("x", STAR) and g.is_input(P("x")))
    check("★: 이름은 시작 식 하나일 때만 — {★} 는 이름 없음", single(S(STAR)) is None and single(S("a")) == "a")
    b5s, _, _ = run(G5, e5, Gamma(), tr5, loop_heads=[h5])
    check("★: 자라지 않는 반복 뒤 {a} 그대로", single(b5s[(id(x5), 0)].read(P("owner"))) == "a")
    gx = Gamma(); gx.write(P("x"), S("1")); gx.havoc(P("x"))
    check("★: 모르는 쓰기는 약한 쓰기 — 앞 값과 ★", gx.read(P("x")) == S("1", STAR) and not gx.is_input(P("x")), gx.read(P("x")))
    # 상한을 넘으면 접는다(검증 세션): 상한 2 와 8 의 이름·입력 결과가 같다
    import Analyzer.StartNames as SN

    def scenario():
        out = []
        base = Gamma()
        bs = []
        for i in range(10):                          # 갈래 열 개가 x 에 서로 다른 값을 쓰고, 한 갈래는 쓰지 않음
            g = Gamma(); g.write(P("x"), S("c%d" % i)); bs.append(g)
        bs.append(Gamma())
        j = bs[0]
        for g in bs[1:]:
            j = Gamma.join(j, g)
        out.append(("x", single(j.read(P("x"))), j.is_input(P("x"))))
        k = bs[0]
        for g in bs[1:-1]:
            k = Gamma.join(k, g)                     # 모든 갈래가 썼다 — 자기 시작 값 없음
        out.append(("x-all", single(k.read(P("x"))), k.is_input(P("x"))))
        m = Gamma()
        for i in range(10):
            m.write(P("m[k%d]" % i), S("v%d" % i))   # 겹칠 수 있는 열쇠 열 번
        out.append(("m[q]", single(m.read(P("m[q]"))), m.is_input(P("m[q]"))))
        out.append(("m[k9]", single(m.read(P("m[k9]"))), m.is_input(P("m[k9]"))))
        s1 = Gamma(); s1.write(P("y"), S("a"))
        out.append(("y", single(s1.read(P("y"))), s1.is_input(P("y"))))
        tops = [j.read(P("x")), k.read(P("x")), m.read(P("m[q]"))]
        return out, any(v is TOP for v in tops)

    old = SN.MAX_SET
    try:
        SN.MAX_SET = 2; r2, top2 = scenario()
        SN.MAX_SET = 8; r8, top8 = scenario()
    finally:
        SN.MAX_SET = old
    check("★: 상한 2 와 8 의 이름·입력 결과가 같고 ⊤ 가 나오지 않는다", r2 == r8 and not top2 and not top8, (r2, r8))
    check("★: 접어도 자기 시작 값은 남는다(입력), 모든 갈래가 쓰면 입력 아님",
          dict((a, (b, c)) for a, b, c in r2)["x"] == (None, True) and dict((a, (b, c)) for a, b, c in r2)["x-all"] == (None, False))
finally:
    POLICY.star = False

# ── 약한 쓰기 (검증 세션 2026-12-22, 설계 2-2·2-7): push·pop 의 원소, memory 별칭 ──
POLICY.star = True
try:
    # push·pop: 길이는 강하게 {★}, 원소는 모두 ★ 를 더한다 — `arr.push(x); y = arr[0];` 에서 arr[0] 은 입력
    for op in ("push", "pop"):
        g = Gamma(); g.resize(P("arr"), S(STAR))
        v = g.read(P("arr[0]"))
        check(f"★ {op}: 다른 원소 arr[0] 은 입력, 이름 없음", v == S("arr[0]", STAR) and g.is_input(P("arr[0]")) and single(v) is None, v)
        check(f"★ {op}: 길이는 강하게 {{★}} — 입력 아님, 이름 없음",
              g.read(P("arr.length")) == S(STAR) and not g.is_input(P("arr.length")))
        check(f"★ {op}: 배열 통째 읽기 = {{arr, ★}}(입력)", g.read(P("arr")) == S("arr", STAR) and g.is_input(P("arr")))
        check(f"★ {op}: 원소 안 멤버도 입력 (★.f 를 만들지 않음)", g.read(P("arr[i].f")) == S("arr[i].f", STAR))
        check(f"★ {op}: 다른 뿌리는 그대로", g.read(P("brr[0]")) == S("brr[0]"))
    g = Gamma(); g.write(P("arr[0]"), S("5")); g.resize(P("arr"), S(STAR))
    check("★ push: 앞에서 강하게 쓴 원소에는 ★ 를 더한다(덮지 않음)", g.read(P("arr[0]")) == S("5", STAR))

    # memory 별칭: j = i (i 는 memory 파라미터); j.f = 1; y = i.f → Γ(i.f) = {i.f, 1}, 입력, 이름 없음
    g = Gamma()
    g.write(P("j"), g.read(P("i")))
    g.write(P("j.f"), S("1"))                 # 쓴 경로 자신은 강하게
    g.weak_write(P("i.f"), S("1"))            # 같은 객체일 수 있는 경로는 약하게 (확실한 별칭도 v23 에서는 약하게, 설계 2-7)
    v = g.read(P("i.f"))
    check("★ 별칭: i.f = {i.f, 1}, 입력, 이름 없음", v == S("i.f", "1") and g.is_input(P("i.f")) and single(v) is None, v)
    check("★ 별칭: 쓴 경로 j.f = {1}", g.read(P("j.f")) == S("1") and single(g.read(P("j.f"))) == "1")
    check("★ 별칭: 쓰지 않은 필드는 그대로 (i.g, j.g = 시작의 i.g)",
          g.read(P("i.g")) == S("i.g") and single(g.read(P("j.g"))) == "i.g")
    check("★ 별칭: 통째 i 읽기 = {i, ★}(일부가 바뀜, 입력)", g.read(P("i")) == S("i", STAR) and g.is_input(P("i")))
    g = Gamma(); g.write(P("i.f"), S("7")); g.weak_write(P("i.f"), S("1"))
    check("★ 약한 쓰기는 강한 항목에 더한다 {7, 1}", g.read(P("i.f")) == S("7", "1"))
    g = Gamma(); g.weak_write(P("t"), S("u"))
    check("★ 통째 약한 쓰기 뒤 멤버 = {t.f, u.f}", g.read(P("t.f")) == S("t.f", "u.f"))

    # ★ 가 접근자를 달고 이름이 되지 않는다(앞 판의 결함: `★.f`)
    g = Gamma(); g.write(P("s"), S(STAR, "a"))
    check("★ 통째 {★, a} 뒤 s.f = {★, a.f} — ★.f 없음", g.read(P("s.f")) == S(STAR, "a.f"))
    g = Gamma(); g.write(P("s"), S(STAR))
    check("★ 통째 {★} 뒤 s.f 는 이름 없음", single(g.read(P("s.f"))) is None and g.read(P("s.f")) == S(STAR))
    # 일부만 쓴 뒤 통째 읽기: ★ 정책에서는 ⊤ 가 아니라 {자기, ★}
    g = Gamma(); g.write(P("s.f"), S("1"))
    check("★ 멤버만 쓴 뒤 통째 읽기 = {s, ★}(⊤ 아님)", g.read(P("s")) == S("s", STAR) and g.is_input(P("s")))
finally:
    POLICY.star = False

print("\n%d 실패" % len(fails) if fails else "\n모두 통과")
sys.exit(1 if fails else 0)
