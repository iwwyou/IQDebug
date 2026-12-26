"""이름 맥락 Γ — 실행 도중 각 이름·자리의 지금 값이 될 수 있는 **시작 식들의 모음** (evaluation/SLOT_START_NAME_DESIGN.md 2·8 절).

사용자 결정(2026-12-22, 검증 세션 전달): 1층 "slot 이름은 함수가 시작할 때의 값을 뜻하고, 시작할 때 있는 이름과 상수만으로 적는다",
"둘다 제안한대로 가자" — Γ 의 값 = 시작 식들의 모음 | ⊤, 합치기 = 합집합, 반복 안에서 바뀌면 ⊤, 같은 열쇠 = 강한 갱신, 겹칠 수 있는
열쇠 = 약한 갱신, 들어가지 않는 호출·delegatecall·sstore 가 쓸 수 있는 이름 = ⊤. Start(x) 는 모음이 하나일 때만 그 식.
3층: 읽는 자리의 모음에 그 자리 자신(시작 값)이 있거나 ⊤ 이면 그 읽기는 입력이다.

이 모듈은 값 영역과 고정점만 맡는다(식의 글을 만드는 일은 부르는 쪽 — engine_api._derive_debug_slots — 이 넘기는 transfer 가 한다).

자리(path) = (뿌리 이름, 접근자, …) 튜플. 접근자 = ("m", 멤버) | ("k", 열쇠 글). 열쇠 글은 시작 식(Start)이다. 열쇠를 하나로
정할 수 없으면 ANY("?") — 어떤 열쇠와도 겹칠 수 있다. 글 꼴은 engine_api._join_label 과 같다(`m[a].f`).

Γ 에 없는 자리는 시작 값 그대로다 = 모음 {그 자리 자신의 글}. 그래서 "없음" 과 {자기} 는 같은 뜻이고, 합치기에서 빠진 쪽은 {자기} 로 본다.
"""
from __future__ import annotations

import contextvars
import re

ANY = "?"                     # 하나로 정할 수 없는 열쇠


class _Top:
    __slots__ = ()

    def __repr__(self):
        return "⊤"

    def __reduce__(self):
        return (_top, ())


def _top():
    return TOP


TOP = _Top()
MAX_SET = 8                   # 모음이 이보다 커지면 ★ 로 접는다(자기 시작 값은 남김 — fold, 설계 9 절 1·D2-55; 조합 폭발 방지 — 넓히는 쪽이라 건전)
STAR = "★"                    # 시작 식으로 적을 수 없는 값. 자기 시작 값은 남긴다(4층, 사용자 결정 2026-12-22 "셋 다 제안한대로 가자")


class Policy:
    """값 영역의 정책. star=True(기본, 사용자 결정 2026-12-22 "셋 다 제안한대로 가자"): 반복에서 자랄 때 넓히기·모르는 쓰기·들어가지
    않는 호출·delegatecall·sstore 뒤는 ★ 를 더하고 자기 시작 값은 남김(약한 쓰기), 입력 = 자기 시작 값이 모음에 있을 때만, 이름 = 모음이
    시작 식 하나(★ 아님)일 때만. star=False 는 앞 판(⊤)이며 시험에서만 쓴다.
    ★ 정책에서는 ⊤ 를 쓰지 않는다 — 모음이 MAX_SET 을 넘으면 넓히기와 같이 접는다(fold)."""
    star = True


POLICY = Policy()


def is_top(v):
    return v is TOP


def fold(v, self_text=None):
    """(검증 세션 2026-12-22) 모음이 상한을 넘으면 넓히기와 똑같이 접는다: 자기 시작 값이 있으면 남기고 나머지는 ★ 하나로.
    크기가 2 를 넘은 모음은 강한 쓰기 전에는 하나로 줄지 않고(합치기·약한 쓰기는 늘리기만), 입력 판정은 자기 시작 값만 보므로
    상한을 몇으로 잡든 이름·입력·조건의 결과는 같다 — 상한은 계산을 줄이는 숫자일 뿐이다. ⊤ 정책(시험용)에서는 ⊤."""
    if v is TOP or len(v) <= MAX_SET:
        return v
    if not POLICY.star:
        return TOP
    return frozenset({STAR}) | (frozenset({self_text}) & v if self_text is not None else frozenset())


def vjoin(a, b, self_text=None):
    if a is TOP or b is TOP:
        return TOP
    return fold(a | b, self_text)


def single(v):
    """Start: 모음이 시작 식 하나(★ 아님)면 그 글, 아니면 None(이름 없음)."""
    if v is TOP or len(v) != 1:
        return None
    x = next(iter(v))
    return None if x == STAR else x


# ── 자리 글 ─────────────────────────────────────────────────────────
def ptext(path) -> str:
    out = path[0]
    for k, x in path[1:]:
        out += f".{x}" if k == "m" else f"[{x}]"
    return out


_ID = re.compile(r"[A-Za-z_$][\w$]*")


def parse(text: str):
    """`m[a].f` → ("m", ("k","a"), ("m","f")). 못 읽으면 None. 호출 `()` 가 든 글은 자리가 아니다(None)."""
    t = (text or "").replace(" ", "")
    m = _ID.match(t)
    if not m:
        return None
    out, i = [m.group(0)], m.end()
    while i < len(t):
        c = t[i]
        if c == ".":
            m2 = _ID.match(t, i + 1)
            if not m2:
                return None
            out.append(("m", m2.group(0)))
            i = m2.end()
        elif c == "[":
            depth, j = 0, i
            while j < len(t):
                if t[j] in "[(":
                    depth += 1
                elif t[j] in "])":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if j >= len(t):
                return None
            out.append(("k", t[i + 1:j]))
            i = j + 1
        else:
            return None
    return tuple(out)


# ── 열쇠 겹침 ───────────────────────────────────────────────────────
_INT = re.compile(r"-?(0x[0-9a-fA-F]+|\d+)")
_CAST = re.compile(r"^(?:u?int\d*|address|bytes\d+|payable)\((.*)\)$")


def _const(k):
    """상수 열쇠의 값(정수·bool) 또는 None. 형변환은 벗긴다(`uint256(3)`, `address(0x…)`) — 값이 같은지만 본다."""
    s = k
    while True:
        m = _CAST.match(s)
        if not m:
            break
        s = m.group(1)
    if s in ("true", "false"):
        return s == "true"
    if _INT.fullmatch(s):
        try:
            return int(s.replace("_", ""), 0)
        except ValueError:
            return None
    return None


def keys_may_equal(a: str, b: str) -> bool:
    """두 열쇠 글이 같은 값일 수 있는가. 글이 같으면 참. 확실히 다름 = 서로 다른 상수뿐(SLOT_START_NAME_DESIGN 7 절 1 — 검증 동의)."""
    if a == ANY or b == ANY or a == b:
        return True
    ca, cb = _const(a), _const(b)
    if ca is not None and cb is not None:
        return ca == cb
    return True


def may_alias(p, q) -> bool:
    """같은 길이의 두 자리가 같은 칸일 수 있는가(뿌리 같음, 멤버 같음, 열쇠마다 겹칠 수 있음)."""
    if len(p) != len(q) or p[0] != q[0]:
        return False
    for (ka, xa), (kb, xb) in zip(p[1:], q[1:]):
        if ka != kb:
            return False
        if ka == "m" and xa != xb:
            return False
        if ka == "k" and not keys_may_equal(xa, xb):
            return False
    return True


def _prefix_may_alias(short, long_):
    return len(short) <= len(long_) and may_alias(short, long_[:len(short)])


# ── 출처(v23, 2026-12-23 검증 VERIFY_I-2026-12-22-218 25 절 — 열쇠 안 IReturn) ─────────────────────────
# 시작 식 글 → 그 글을 이루는 외부 반환값 칸 이름들(호출 부분 키 + 반환 접근 꼬리). 칸 도출이 열쇠 안의 IReturn 을 글에서 다시 찾지 않고
#   이 표로 안다. 표는 StartFlow 객체가 갖고(flow.prov) 그 흐름을 도는 동안만 이 문맥 변수에 건다 — 엔진 서버의 스레드·다른 흐름과 섞이지
#   않게(contextvars 는 스레드마다 따로다). 걸려 있지 않으면 적지 않는다(조건 옮기기 등 칸 도출 밖의 읽기).
#   규칙: IReturn 호출 결과의 글 = 자기 자신(note_self, 안쪽 키는 넣지 않는다 — 바깥 키만) / 조합한 글 = 원소 출처의 합 /
#   자리 글(ptext — 시작 값) = 열쇠 성분 출처의 합 / 멤버 접근만 붙인 글 = 원소가 IReturn 칸 이름 그 자체면 꼬리까지 붙은 칸 이름,
#   아니면 원소와 붙인 열쇠의 출처. 문자열 리터럴은 출처가 없다(그 안의 글은 들지 않는다).
PROV = contextvars.ContextVar("startnames_prov", default=None)
# (v23 결함 P2, 검증 46 절 — 안전 그물 1) 걷고 있는 문맥들(바깥부터)이 Γ 에서 읽거나 쓴 뿌리 모음. Gamma 의 읽기·쓰기가 path[0] 을 적는다.
#   join·widen 안의 읽기는 적지 않는다 — 두 쪽이 같은 들어갈 때 항목을 그대로 넘기는 부기이지 프로그램의 읽기가 아니다.
TOUCH = contextvars.ContextVar("startnames_touch", default=None)


def touch(r):
    fr = TOUCH.get()
    if fr:
        for s in fr:
            s.add(r)


def prov_get(*texts):
    d = PROV.get()
    out = frozenset()
    if d is None:
        return out
    for t in texts:
        out |= d.get(t, frozenset())
    return out


def note(r, srcs=(), access_src=None):
    """글 r 의 출처 = srcs 출처의 합. access_src 가 IReturn 칸 이름 그 자체면(출처 = 자기) r 도 칸 이름(멤버 꼬리를 붙인 것)."""
    d = PROV.get()
    if d is None:
        return
    if access_src is not None and d.get(access_src) == frozenset({access_src}):
        d[r] = frozenset({r})
        return
    p = frozenset()
    for t in srcs:
        p |= d.get(t, frozenset())
    if p:
        d[r] = d.get(r, frozenset()) | p


def note_self(r):
    d = PROV.get()
    if d is not None:
        d[r] = frozenset({r})


def note_path(path, t=None):
    """자리 글(시작 값)의 출처 = 열쇠 성분들의 출처."""
    if PROV.get() is None or len(path) < 2:
        return
    note(ptext(path) if t is None else t, [x for a, x in path[1:] if a == "k"])


def _ext(v, sub):
    """모음의 식마다 뒤에 접근자(자리 꼬리 sub)의 글을 붙인다(`s = t` 뒤 `s.f` → `t.f`). ★ 는 ★ 그대로(`★.f` 라는 이름을 만들지 않는다), ⊤ 는 ⊤.
    (v23 출처) 원소가 IReturn 칸 이름이면 꼬리의 앞 멤버 접근까지 붙인 글이 칸 이름이다(`tA.rd(a).idx`·`tA.rq(a).arr` — 칸 도출이 struct 반환을
    멤버 leaf 까지 펼친 칸). 그 뒤에 열쇠가 있으면 결과의 출처 = 그 칸 이름과 열쇠들의 출처(`tA.rq(a).arr[i]`, 2026-12-23 검증 29 절).
    원소가 칸 이름이 아니면 원소와 꼬리 열쇠의 출처."""
    if v is TOP:
        return TOP
    sub = tuple(sub)
    suf = ptext(("",) + sub)
    keys = [x for a, x in sub if a == "k"]
    mem = 0
    while mem < len(sub) and sub[mem][0] == "m":
        mem += 1
    d = PROV.get()
    out = set()
    for t in v:
        if t == STAR:
            out.add(t)
            continue
        r = t + suf
        if d is not None and d.get(t) == frozenset({t}):
            nm = t + ptext(("",) + sub[:mem])
            note_self(nm)
            if nm != r:
                note(r, [nm] + keys)
        else:
            note(r, [t] + keys)
        out.add(r)
    return frozenset(out)


def _partly(path):
    """아래 자리의 일부만 바뀐 뒤 통째 읽기 — 시작 식이 아니다. ★ 정책: 나머지 부분은 시작 값이므로 {자기, ★}(입력, 이름 없음).
    ⊤ 정책(시험용 앞 판): ⊤."""
    if not POLICY.star:
        return TOP
    note_path(path)
    return frozenset({ptext(path), STAR})


# ── Γ 의 항목 표 ─────────────────────────────────────────────────────
_STAR_SET = frozenset({STAR})
CHECK_INDEX = False           # (P4) 시험용 끄개 — 켜면 항목 표가 바뀔 때마다 뿌리별 색인을 항목에서 다시 만들어 대조한다


class RootDict(dict):
    """(P4, 2026-12-24 — 검증 53 절, LOG_impl 이어서 86) Γ.vals: 자리 → 모음. 뿌리별 색인(_idx: 뿌리 → 그 뿌리의 자리들 frozenset)을 dict 의 넣기·지우기
    자체에서 함께 고친다 — StartFlow 가 Γ.vals 를 바로 넣고 지우는 자리(bind_memory 748·749·756, 효과 적용 1295·1300)도 그대로 일관된다.
    쓰기·약한 쓰기·뿌리 ★·읽기·지역 지우기가 Γ 전체가 아니라 그 뿌리의 자리만 돈다(may_alias 는 뿌리가 다르면 거짓이므로 결과가 같다)."""
    __slots__ = ("_idx",)

    def __init__(self, src=None):
        super().__init__()
        self._idx = {}
        if isinstance(src, RootDict):
            dict.update(self, src)
            self._idx = dict(src._idx)          # (P4 다듬음) 뿌리별 모음은 frozenset 이라 얕게 복사한다(뿌리 수만큼) — Γ 복사가 잦다
        elif src:
            for k, v in src.items():
                self[k] = v
        _check_idx(self)

    def __reduce__(self):
        return (RootDict, (dict(self),))

    def __setitem__(self, k, v):
        if not dict.__contains__(self, k):
            self._idx[k[0]] = self._idx.get(k[0], frozenset()) | {k}     # 새 자리만 — 그 뿌리의 모음을 새로 만든다(복사본과 나눠 써도 안전)
        dict.__setitem__(self, k, v)
        _check_idx(self)

    def __delitem__(self, k):
        dict.__delitem__(self, k)
        s = self._idx.get(k[0], frozenset()) - {k}
        if s:
            self._idx[k[0]] = s
        else:
            self._idx.pop(k[0], None)
        _check_idx(self)

    def pop(self, k, *default):
        if dict.__contains__(self, k):
            v = dict.__getitem__(self, k)
            del self[k]
            return v
        if default:
            return default[0]
        raise KeyError(k)

    def popitem(self):
        k = next(reversed(self))
        return k, self.pop(k)

    def clear(self):
        dict.clear(self)
        self._idx.clear()

    def update(self, *a, **kw):
        for k, v in dict(*a, **kw).items():
            self[k] = v

    def setdefault(self, k, default=None):
        if not dict.__contains__(self, k):
            self[k] = default
        return dict.__getitem__(self, k)

    def copy(self):
        return RootDict(self)

    def keys_of(self, root):
        """그 뿌리의 자리들(살아 있는 모음 — 돌면서 바꿀 때는 list 로)."""
        return self._idx.get(root, ())


def _check_idx(d):
    if CHECK_INDEX:
        want = {}
        for k in dict.keys(d):
            want.setdefault(k[0], set()).add(k)
        assert d._idx == want, "RootDict 색인이 항목과 어긋난다"


# ── Γ ───────────────────────────────────────────────────────────────
class Gamma:
    """vals: 강한 항목 자리 → 모음|⊤. weak: 뿌리 → {(쓴 자리, 모음|⊤)} — 열쇠를 하나로 못 정한 쓰기·겹칠 수 있는 쓰기의 기록.
    all_state_top: 상태변수 전부가 ⊤(sstore·delegatecall·들어가지 않는 비-view 호출 뒤). is_state(뿌리) 는 부르는 쪽이 준다.
    ptr: storage 포인터 지역 → 가리킬 수 있는 자리들(모음) | ⊤."""
    __slots__ = ("vals", "weak", "all_state_top", "ptr", "fresh", "hcount")

    def __init__(self, vals=None, weak=None, all_state_top=False, ptr=None, fresh=None, hcount=0):
        self.vals = RootDict(vals or {})
        self.weak = {r: frozenset(s) for r, s in (weak or {}).items()}
        self.all_state_top = all_state_top
        self.ptr = dict(ptr or {})
        # (2026-12-25, 이어서 156 — 검증 VERIFY_I §114) fresh = 깃발(all_state_top) 뒤 강하게 쓴 자리 — read 가 깃발의 ★ 를 붙이지 않는다.
        #   hcount = 깃발을 세운 수(같음·memo 열쇠에는 넣지 않는다 — memo 를 다시 쓸 때 callee 가 깃발을 세웠는지만 본다)
        self.fresh = frozenset(fresh or ())
        self.hcount = hcount

    def copy(self):
        return Gamma(self.vals, self.weak, self.all_state_top, self.ptr, self.fresh, self.hcount)

    def __eq__(self, o):
        return isinstance(o, Gamma) and self.vals == o.vals and self.weak == o.weak \
            and self.all_state_top == o.all_state_top and self.ptr == o.ptr and self.fresh == o.fresh

    def _fresh_cover(self, path) -> bool:
        """자리 path 또는 그 앞부분을 깃발 뒤에 강하게 썼는가."""
        return bool(self.fresh) and any(tuple(path[:n]) in self.fresh for n in range(1, len(path) + 1))

    def __repr__(self):
        return f"Γ({ {ptext(k): v for k, v in self.vals.items()} }, weak={ {r: len(s) for r, s in self.weak.items()} }, top={self.all_state_top})"

    # 읽기 ------------------------------------------------------------
    def read(self, path, is_state=lambda r: True):
        """자리의 지금 값이 될 수 있는 시작 식들의 모음 | ⊤."""
        touch(path[0])
        star_all = self.all_state_top and is_state(path[0]) and not self._fresh_cover(path)
        if star_all and not POLICY.star:
            return TOP
        v = self._read(path)
        return vjoin(v, frozenset({STAR}), ptext(path)) if star_all and v is not TOP else v

    def _read(self, path):
        touch(path[0])
        if path in self.vals:
            return self.vals[path]
        # 더 짧은 자리를 통째로 쓴 강한 항목(`s = t` 뒤 `s.f`) — 가장 긴 것
        out = None
        for n in range(len(path) - 1, 0, -1):
            pre = path[:n]
            if pre in self.vals:
                v = self.vals[pre]
                if v is TOP:
                    return TOP
                out = _ext(v, path[n:])
                break
        if out is None:
            t0 = ptext(path)
            note_path(path, t0)
            out = frozenset({t0})
        # (2026-12-24 결정성 결함 — D2-42, 검증 44 절) 기여분을 모두 모은 뒤 합집합을 끝에서 한 번만 접는다. 예전엔 같은 뿌리의 약한 쓰기
        #   기록(frozenset — 문자열 해시 차례)을 돌며 vjoin(= fold(a ∪ b))을 잇따라 했는데, fold 는 결합 법칙이 서지 않아(큰 모음으로 접힌
        #   뒤 작은 모음을 더하면 접히지 않은 채 남는다) 값과 고정점 바퀴 수가 해시 시드에 따라 달랐다(FlashLoanLogic.executeFlashLoan 의
        #   enter 5,310–6,929, LOG_impl 이어서 80). TOP 도 다 모은 뒤에 본다 — 출처 적기(_ext·_partly)가 차례와 무관하게 늘 같다.
        parts = [out]
        # 약한 쓰기: 겹칠 수 있는 자리·그 위(통째)·그 아래(일부만 바뀜 → 통째 읽기는 ⊤)
        for q, v in self.weak.get(path[0], ()):
            if may_alias(q, path):
                parts.append(v)
            elif len(q) < len(path) and _prefix_may_alias(q, path):
                parts.append(TOP if v is TOP else _ext(v, path[len(q):]))
            elif len(q) > len(path) and _prefix_may_alias(path, q):
                parts.append(_partly(path))
        # 강한 항목 가운데 이 자리보다 긴 것(일부를 썼다) — 통째 읽기는 시작 값이 아니다
        if any(len(k) > len(path) and k[:len(path)] == path for k in self.vals.keys_of(path[0])):
            parts.append(_partly(path))
        if any(x is TOP for x in parts):
            return TOP
        if len(parts) == 1:
            return out                          # 합칠 것이 없으면 예전처럼 접지 않는다
        return fold(frozenset().union(*parts), ptext(path))

    def is_input(self, path, is_state=lambda r: True) -> bool:
        """3층: 읽는 자리의 모음에 그 자리 자신(시작 값)이 있으면 입력. (⊤ 는 ⊤ 정책 — 시험용 앞 판 — 에서만 나오며 입력으로 본다.)"""
        v = self.read(path, is_state)
        return v is TOP or ptext(path) in v

    # 쓰기 ------------------------------------------------------------
    def write(self, path, value):
        """`x = e` — 열쇠가 모두 하나로 정해졌으면(ANY 없음) 그 자리는 강한 갱신, 겹칠 수 있는 다른 강한 항목은 약한 갱신.
        ANY 열쇠가 있으면 약한 쓰기 기록만(어느 칸인지 모름)."""
        touch(path[0])
        exact = all(not (k == "k" and x == ANY) for k, x in path[1:])
        for k in list(self.vals.keys_of(path[0])):            # (P4) 같은 뿌리만 — may_alias·_prefix_may_alias 는 뿌리가 다르면 거짓
            if k == path:
                continue
            if k[:len(path)] == path and len(k) > len(path) and exact:
                del self.vals[k]                    # 통째로 다시 썼다 — 아래 자리의 앞 항목은 무효(위 자리에서 이어 읽는다)
            elif may_alias(k, path) or (len(k) > len(path) and _prefix_may_alias(path, k)):
                self.vals[k] = vjoin(self.vals[k], value if len(k) == len(path) else _ext(value, k[len(path):]), ptext(k))
        w = self.weak.get(path[0], frozenset())
        if exact:
            self.vals[path] = fold(value, ptext(path))
            w = frozenset(x for x in w if x[0][:len(path)] != path)   # 통째로(또는 같은 자리를) 다시 썼다 — 덮인 앞 기록은 지운다
            if self.all_state_top:
                self.fresh = self.fresh | {tuple(path)}            # (이어서 156) 깃발 뒤 강한 쓰기 — 그 자리의 값은 쓴 값이다
        self.weak[path[0]] = w | {(path, value)}

    def weak_write(self, path, value):
        """약한 쓰기 — 그 자리일 수도 아닐 수도 있는 쓰기. 열쇠가 정해진 자리라도 강하게 덮지 않고, 겹칠 수 있는 자리의 지금 모음에
        value 를 더한다(자기 시작 값은 남는다). (검증 세션 2026-12-22, 설계 2-2·2-7)
          · memory 별칭: `j = i; j.f = 1` 에서 `j.f` 는 강하게(write), 같은 객체일 수 있는 `i.f` 는 이것으로 — Γ(i.f) = {i.f, 1}.
            별칭이 확실해도 v23 에서는 약하게 둔다(옮겨 적는 것은 다음 판, 설계 2-7).
          · push·pop 의 원소: resize 가 부른다."""
        touch(path[0])
        if len(path) == 1 and POLICY.star and value == _STAR_SET:
            # (P4 (나), 검증 53 절) 뿌리 통째의 ★ 약한 쓰기(memory 뿌리기·모르는 쓰기)가 Γ 를 바꾸지 않으면 건너뛴다 — 정확히 멱등일 때만:
            #   (1) 그 뿌리의 약한 기록에 같은 ((r,), {★}) 가 이미 있고, (2) 그 뿌리의 모든 자리 값이 TOP 이거나 ★ 를 이미 담고 크기가 MAX_SET
            #   이하라 vjoin(v, {★}) = fold(v ∪ {★}) = v 다. 아래 자리의 값은 _ext({★}, 꼬리) = {★}(★ 에는 꼬리를 붙이지 않고 출처도 적지 않는다)
            #   이므로 같은 판정이다. 그러면 아래 고리의 결과·약한 기록 모두 지금과 같다(값이 같은 새 frozenset 이 생길 뿐)
            r0 = path[0]
            w = self.weak.get(r0)
            if w is not None and (path, value) in w and all(
                    (v is TOP) or (STAR in v and len(v) <= MAX_SET) for v in (self.vals[k] for k in self.vals.keys_of(r0))):
                return
        for k in list(self.vals.keys_of(path[0])):            # (P4) 같은 뿌리만
            if may_alias(k, path) or (len(k) > len(path) and _prefix_may_alias(path, k)):
                self.vals[k] = vjoin(self.vals[k], value if len(k) == len(path) else _ext(value, k[len(path):]), ptext(k))
        self.weak[path[0]] = self.weak.get(path[0], frozenset()) | {(path, value)}

    def resize(self, arr_path, length_value):
        """`arr.push(x)`·`arr.pop()` — 길이는 강한 쓰기(length_value, 보통 {★}), 원소는 모두 ★ 를 더하는 약한 쓰기.
        push 는 새 원소 하나, pop 은 마지막 원소 하나만 바꾸므로 다른 원소의 읽기는 여전히 입력이다. (`arr.length = n` 은 0.8 에서
        컴파일되지 않으므로 갈래가 없다.)"""
        self.write(tuple(arr_path) + (("m", "length"),), length_value)
        self.weak_write(tuple(arr_path) + (("k", ANY),), frozenset({STAR}) if POLICY.star else TOP)

    def havoc(self, path):
        """그 자리(와 아래)를 모르는 값으로 — 모르는 쓰기. ⊤(지금) | 약한 ★(4층 안)."""
        if not POLICY.star:
            any_path = tuple(path[:1]) + tuple(("k", ANY) if k == "k" else (k, x) for k, x in path[1:])
            self.write(any_path, TOP)
            return
        # (★) 약한 쓰기 — 그 자리의 지금 모음에 ★ 를 더한다(열쇠가 정해진 자리면 그 자리, 아니면 겹칠 수 있는 모든 자리)
        if all(not (k == "k" and x == ANY) for k, x in path[1:]):
            self.write(path, vjoin(self.read(path), frozenset({STAR}), ptext(path)))
        else:
            self.write(path, frozenset({STAR}))

    def havoc_root(self, root):
        touch(root)
        v = frozenset({STAR}) if POLICY.star else TOP
        self.weak[root] = self.weak.get(root, frozenset()) | {((root,), v)}
        for k in list(self.vals.keys_of(root)):                 # (P4) 그 뿌리만
            if k[0] == root:
                self.vals[k] = vjoin(self.vals[k], v, ptext(k)) if POLICY.star else TOP

    def havoc_all_state(self):
        self.all_state_top = True
        self.fresh = frozenset()                # (이어서 156) 앞서 강하게 쓴 자리도 이제 ★ 를 받는다
        self.hcount += 1

    def drop_local(self, root):
        """지역 이름이 범위를 벗어남 — 그 뿌리의 항목을 지운다."""
        for k in list(self.vals.keys_of(root)):                 # (P4) 그 뿌리만
            del self.vals[k]
        self.weak.pop(root, None)
        self.ptr.pop(root, None)
        if self.fresh:
            self.fresh = frozenset(p for p in self.fresh if p[0] != root)

    # 합치기 ------------------------------------------------------------
    @staticmethod
    def join(a: "Gamma", b: "Gamma") -> "Gamma":
        tok = TOUCH.set(None)                   # (P2) 합치기 안의 읽기는 그물에 적지 않는다
        try:
            return Gamma._join(a, b)
        finally:
            TOUCH.reset(tok)

    @staticmethod
    def _join(a: "Gamma", b: "Gamma") -> "Gamma":
        out = Gamma(all_state_top=a.all_state_top or b.all_state_top)
        # (이어서 156) 깃발 뒤 강한 쓰기 — 둘 다 깃발이면 두 쪽 모두 강하게 쓴 자리, 한쪽만 깃발이면 그쪽 것(다른 쪽은 깃발이 없어 그 자리를 정확히 안다)
        out.fresh = (a.fresh & b.fresh) if (a.all_state_top and b.all_state_top) else a.fresh if a.all_state_top \
            else b.fresh if b.all_state_top else frozenset()
        out.hcount = max(a.hcount, b.hcount)
        for k in set(a.vals) | set(b.vals):
            va = a.vals.get(k)
            vb = b.vals.get(k)
            # 한쪽에 없으면 그쪽은 그 자리의 지금 값을 read 로 구한다(위 자리·약한 쓰기 포함)
            va = va if va is not None else a.read(k)
            vb = vb if vb is not None else b.read(k)
            out.vals[k] = vjoin(va, vb, ptext(k))
        for r in set(a.weak) | set(b.weak):
            out.weak[r] = a.weak.get(r, frozenset()) | b.weak.get(r, frozenset())
        for p in set(a.ptr) | set(b.ptr):
            pa, pb = a.ptr.get(p), b.ptr.get(p)
            if pa is None or pb is None:
                out.ptr[p] = pa if pb is None else pb if pa is None else None
                if out.ptr[p] is None:
                    del out.ptr[p]
                continue
            out.ptr[p] = vjoin(pa, pb)
        return out

    @staticmethod
    def widen(old: "Gamma", new: "Gamma") -> "Gamma":
        """반복 머리: 앞 바퀴와 달라진 항목은 ⊤ ("반복 안에서 바뀌면 ⊤"). 약한 쓰기 기록이 늘었으면 그 뿌리 전체를 ⊤ 로 남긴다."""
        tok = TOUCH.set(None)                   # (P2) 넓히기 안의 읽기는 그물에 적지 않는다
        try:
            return Gamma._widen(old, new)
        finally:
            TOUCH.reset(tok)

    @staticmethod
    def _widen(old: "Gamma", new: "Gamma") -> "Gamma":
        out = new.copy()
        def mark(k, v, ov):
            if not POLICY.star or v is TOP or ov is TOP:
                return TOP
            # (4층 안) 자기 시작 값만 남기고 나머지는 ★ 하나로 — 바퀴마다 식이 늘지 않게(고정점이 선다)
            return frozenset({STAR}) | (frozenset({ptext(k)}) & (v | ov))
        for k, v in new.vals.items():
            ov = old.vals.get(k) if k in old.vals else old.read(k)
            if ov != v:
                out.vals[k] = mark(k, v, ov)
        for r, s in new.weak.items():
            if s != old.weak.get(r, frozenset()):
                out.weak[r] = s | {((r,), frozenset({STAR}) if POLICY.star else TOP)}
        for p, v in new.ptr.items():
            if old.ptr.get(p) != v:
                out.ptr[p] = TOP
        return out


# ── 고정점 ───────────────────────────────────────────────────────────
WIDEN_AFTER = 3              # 반복 머리에서 이만큼은 합치기만 한다 — 그 뒤에도 모음이 자랄 때만 넓힌다(검증 세션 메모 2026-12-22:
                             #   `owner = a; for(..) { owner = a; }` 는 머리에서 자라지 않으므로 반복 뒤에도 {a})


def run(graph, entry_node, entry: Gamma, transfer, loop_heads=(), max_rounds=50, node_fn=None):
    """CFG(networkx DiGraph, 노드에 statements) 위 앞으로 흐르는 고정점.
    transfer(node, idx, stmt, gamma) -> gamma(새 것). 반환: {(id(node), idx): 그 문장 직전의 Γ}, {id(node): 노드를 나갈 때의 Γ}.
    loop_heads 의 노드에서는 앞 판과 견주어 넓힌다(widen). 바퀴 수 상한을 넘으면 예외 — 조용히 멈추지 않는다.
    node_fn(node, gamma, before) 를 주면 노드 하나를 통째로 그것이 처리한다(문장·조건식·modifier 의 `_`, StartFlow).
    반환이 dict 면 간선마다 다른 Γ 다: {id(다음 노드): Γ, None: 그 밖의 다음 노드} — try 의 catch 쪽은 호출 전 Γ(설계 9 절 2)."""
    import collections
    before: dict = {}
    out_of: dict = {}
    in_of: dict = {}
    heads = {id(n) for n in loop_heads}
    work = collections.deque([entry_node])
    in_of[id(entry_node)] = entry
    seen_rounds: dict = collections.Counter()
    head_joins: dict = collections.Counter()

    def out_to(p, s):
        o = out_of[id(p)]
        return o.get(id(s), o[None]) if isinstance(o, dict) else o
    while work:
        n = work.popleft()
        seen_rounds[id(n)] += 1
        if seen_rounds[id(n)] > max_rounds:
            raise RuntimeError("StartNames.run: 고정점이 %d 바퀴 안에 서지 않음" % max_rounds)
        g = in_of[id(n)].copy()
        if node_fn is not None:
            g = node_fn(n, g, before)
        else:
            for i, st in enumerate(getattr(n, "statements", None) or []):
                before[(id(n), i)] = g.copy()
                g = transfer(n, i, st, g)
        if id(n) in out_of and out_of[id(n)] == g:
            continue
        out_of[id(n)] = g
        for s in graph.successors(n):
            prev = in_of.get(id(s))
            ins = [out_to(p, s) for p in graph.predecessors(s) if id(p) in out_of]
            new = ins[0].copy() if ins else g.copy()
            for x in ins[1:]:
                new = Gamma.join(new, x)
            if id(s) in heads and prev is not None:
                new = Gamma.join(prev, new)
                if new != prev:
                    head_joins[id(s)] += 1
                    if head_joins[id(s)] > WIDEN_AFTER:
                        new = Gamma.widen(prev, new)
            if prev != new:
                in_of[id(s)] = new
                work.append(s)
    return before, out_of, in_of
