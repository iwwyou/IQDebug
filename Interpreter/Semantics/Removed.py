"""배열에서 빠진 칸(길이 밖의 칸) — 2026-12-19 사용자 승인, KNOWN_ISSUES I90.

storage 배열의 칸은 pop·delete·짧은 대입으로 길이 밖이 되어도 자리가 남고, 묶어 둔 참조로 계속 읽고 쓸 수 있다. 다음 push() 는 그 자리에 남은
값을 그대로 원소로 드러낸다(forge 확인). 그래서 칸 k 의 값을 두 경우로 나눠 든다.

  elements[k] · summary : k 가 길이 **안**일 때의 값 (Domain/Variable.py — 화면·기록은 이것만 본다)
  gone[k]               : k 가 길이 **밖**일 때의 값
  loose                 : gone 에 없는 길이 밖의 칸이 모름인가. 거짓이면 0 이다(안의 mapping 은 모름)
  shrunk                : 이 배열이 짧아진 적이 있을 수 있는가 — 거짓이면 묶인 참조의 index 는 늘 길이 안이다
  inside                : 마지막으로 짧아졌을 수 있는 때보다 **뒤에** 묶은 참조의 index 이름들. 묶을 때 길이를 검사하므로 그 index 는 길이 안이다.
                          "이 배열이 그 참조가 가리키는 배열이면" 이라는 뜻이라, 묶을 때 같은 뿌리의 배열 모두에 적어도 맞다(Storage._note_bound)
  out[글]               : 묶인 참조의 선택자 칸(sym_cells[글])이 길이 **밖**일 때의 값. sym_cells 와 같은 표(sym)를 쓰고 함께 버려진다
  sym[글]["in"]         : 선택자 칸(arr[i])에 썼고 그 뒤로 짧아졌을 수 없다 — 쓸 때 길이를 검사하므로 그 칸은 길이 안이고 다음 push 의 새 원소가 아니다

mapping 과 배열의 wild 는 아직 만들지 않은 칸의 이야기다. 모르는 코드(본문 없는 함수, 재귀)가 바꿨을 수 있는 자리면 그 기본값 안의 배열들도 짧아졌을
수 있다. 칸을 미리 만들지 않고 표시만 해 두었다가(값 = 그 배열들의 inside) 칸을 만들 때 적는다. 미리 만들면 건드리지 않은 자리가 화면과 기록에 나타난다.

빠졌을 수도 있는 참조로 쓰면 안일 때의 칸과 밖일 때의 칸을 **둘 다 새 값으로** 바꾼다. 둘은 서로 다른 경우의 값이고 어느 경우든 그 칸에 쓴 것이기 때문이다.

함수가 시작할 때 길이 밖의 칸은 0 이라고 본다(DECISIONS D2-49). gone 의 칸이 기본값과 같으면 지운다 — 떠 있는 참조를 쓰지 않으면 늘 비어 있다.
"""
from Domain.Variable import (ArrayVariable, EnumVariable, MappingVariable, StructVariable, Variables, array_length, rename_tree)


def _copy(v):
    from Utils.Helper import VariableEnv
    return VariableEnv.copy_single_variable(v)


def _join(a, b, mode="join"):
    from Utils.Helper import VariableEnv
    return _copy(VariableEnv._merge_values(a, b, mode))


def _same(a, b) -> bool:
    from Utils.Helper import VariableEnv
    return VariableEnv._single_equal(a, b)


def flat(t) -> bool:
    """타입 t 의 값을 지우면 남는 것이 없는가(안에 동적 배열도 mapping 도 없다)."""
    cat = getattr(t, "typeCategory", None)
    if cat == "array":
        return not t.isDynamicArray and flat(t.arrayBaseType)
    if cat == "struct":
        return t.structDef is not None and all(flat(m) for m in t.structDef.members.values())
    return cat != "mapping"


def bounds(c) -> tuple:
    """(a, b) — 길이의 최솟값과 최댓값. 칸 k 는 k < b 면 안일 수 있고 k ≥ a 면 밖일 수 있다."""
    n = array_length(c)
    return (0, 0) if n.is_bottom() else (n.min_value, n.max_value)


def arrays(v):
    """v 안의 동적 배열(자신 포함). mapping 안은 보지 않는다 — 지워도 그대로다."""
    if isinstance(v, StructVariable):
        for m in v.members.values():
            yield from arrays(m)
    elif isinstance(v, ArrayVariable):
        if v.typeInfo.isDynamicArray:
            yield v
        for e in [*v.elements.values(), *v.sym_cells.values(), *([v.summary] if v.summary is not None else []), *v.gone.values(), *v.out.values()]:
            yield from arrays(e)


def _unsure(c) -> None:
    """짧아졌을 수 있다 — 길이 안이던 선택자 칸이 이제는 아닐 수 있다."""
    for m in c.sym.values():
        m.pop("in", None)


def mark(v, loose, inside=frozenset()):
    """길이 밖의 칸을 새로 만들었다 — 그 안의 동적 배열도 짧아진 것이고, loose 면 그 밖의 칸도 모름이다. 정적 배열의 기본 원소는 표시를 들 칸을 만든다.
    inside = 그 배열들이 짧아진 뒤에 묶은 참조들."""
    if isinstance(v, StructVariable):
        for m in v.members.values():
            mark(m, loose, inside)
    elif isinstance(v, ArrayVariable):
        if v.typeInfo.isDynamicArray:
            v.shrunk, v.loose, v.inside, v.out = True, v.loose or loose, inside, {}
            _unsure(v)
        if not flat(v.typeInfo.arrayBaseType):
            if v.summary is None:
                if loose:
                    v.wild = inside
                elif not v.typeInfo.isDynamicArray:
                    v.summary = v.fresh_default()
            for e in [*v.elements.values(), *([v.summary] if v.summary is not None else [])]:
                mark(e, loose, inside)
    elif isinstance(v, MappingVariable) and loose:
        unknown(v, inside)


def unknown(c, inside=frozenset()) -> None:
    """모르는 코드가 바꿨을 수 있는 배열·mapping c(값은 이미 모름) — 안의 배열들도 길이 밖이 모름이다. 구체화하지 않은 칸은 표시만 한다(wild)."""
    if isinstance(c, ArrayVariable) and c.typeInfo.isDynamicArray:
        c.gone, c.out, c.loose, c.shrunk, c.inside = {}, {}, True, True, inside
        _unsure(c)
    t = c.typeInfo.mappingValueType if isinstance(c, MappingVariable) else c.typeInfo.arrayBaseType
    if c.summary is None and not flat(t):
        c.wild = inside


def _meet_names(a, b):
    """None = 모든 이름(짧아진 적 없음)."""
    return b if a is None else a if b is None else a & b


def merged_wild(v1, v2, mode):
    return v2.wild if mode == "narrow" else _meet_names(v1.wild, v2.wild)


def outside(c, k):
    """길이 밖의 칸 k 의 값(사본이거나 새로 만든 것). k 가 정해지지 않았으면 "*" — 구체화하지 않은 칸의 기본값."""
    if k in c.gone:
        return c.gone[k]
    from Interpreter.Engine import Engine
    v = c._create_new_array_element(k)
    if not c.loose:
        Engine.zero_init(v)
    mark(v, c.loose)
    return v


def put(c, k, cell) -> None:
    """gone[k] := cell. 기본값과 같으면 두지 않는다."""
    c.gone.pop(k, None)
    if not _same(cell, outside(c, k)):
        rename_tree(cell, f"{c.identifier}[{k}]")
        c.gone[k] = cell


def clear(v) -> None:
    """storage 의 값 v 를 지운다(제자리) — `delete`, 그리고 pop 이 빼는 칸. 값은 0, 동적 배열은 길이 0 이고 그 칸들은 길이 밖으로 간다. mapping 은 그대로."""
    from Interpreter.Engine import Engine
    if isinstance(v, MappingVariable):
        return
    if isinstance(v, StructVariable):
        for m in v.members.values():
            clear(m)
    elif isinstance(v, ArrayVariable) and v.typeInfo.isDynamicArray:
        v.gone, v.loose = emptied(v)
        loose, gone = v.loose, v.gone
        Engine._delete_composite(v)
        v.gone, v.out, v.loose, v.shrunk, v.inside, v.wild = gone, {}, loose, True, frozenset(), None
    elif isinstance(v, ArrayVariable) and not flat(v.typeInfo.arrayBaseType):
        v.sym_cells.clear()
        v.sym.clear()
        if v.summary is None:
            v.summary = v.fresh_default()
        for e in [*v.elements.values(), v.summary]:
            clear(e)
    else:
        Engine.zero_init(v)


def emptied(c) -> tuple:
    """동적 배열 c 의 칸을 모두 지우면 길이 밖의 칸이 갖는 값 — (gone, loose)."""
    a, b = bounds(c)
    plain, loose, out = flat(c.typeInfo.arrayBaseType), c.loose, {}
    if not plain and c.summary is not None:
        rest = _copy(c.summary)
        clear(rest)
        probe = _shell(c)
        probe.loose = False
        loose = loose or not _same(rest, outside(probe, "*"))       # 구체화하지 않은 칸에 남는 것이 있다
    elif not plain and c.wild is not None:
        loose = True
    res = _shell(c)
    res.loose = loose
    #   지워진 원소가 기본값과 같을 것이 분명하면(안에 남을 것이 없고 기본값이 0) 보지 않는다
    for k in sorted({*c.gone, *(() if plain and not loose else c.elements)}):
        parts = []
        if k < b:                                                   # 안이었으면 지워진다
            e = _copy(c.read_element(k))
            clear(e)
            parts.append(e)
        if k >= a:                                                  # 밖이었으면 그대로다
            parts.append(_copy(outside(c, k)))
        put(res, k, parts[0] if len(parts) == 1 else _join(*parts))
    return res.gone, loose


def _shell(c):
    """c 와 이름·타입이 같고 칸이 없는 배열."""
    import copy
    s = copy.copy(c)
    s.elements, s.sym_cells, s.sym, s.summary, s.gone, s.out, s.wild = {}, {}, {}, None, {}, {}, None
    return s


def popped(c) -> None:
    """마지막 칸을 뺀다(길이를 줄이는 것까지). 빈 배열이 아님은 부른 쪽이 본다."""
    from Domain.Interval import UnsignedIntegerInterval
    a, b = bounds(c)
    plain = flat(c.typeInfo.arrayBaseType)
    if not plain and a != b and c.summary is not None:
        rest = _copy(c.summary)
        clear(rest)
        c.loose = c.loose or not _same(rest, outside(_shell(c), "*"))
    elif not plain and a != b and c.wild is not None:
        c.loose = True
    keys = [a - 1] if a == b else [k for k in {*c.gone, *c.elements} if max(a, 1) - 1 <= k <= b - 1]
    new = {}
    for k in keys:
        e = _copy(c.read_element(k))
        clear(e)
        new[k] = _join(e, outside(c, k)) if k >= a else e           # 이미 밖이던 칸일 수도 있다
    if a == b:
        c.elements = {k: v for k, v in c.elements.items() if k < a - 1}
    c.length = UnsignedIntegerInterval(max(a, 1) - 1, b - 1, 256)
    c.shrunk, c.inside, c.out = True, frozenset(), {}
    _unsure(c)
    for k, e in new.items():
        put(c, k, e)


def forget(v) -> None:
    """길이 밖의 칸을 모른 체한다 — memory 로 복사한 값(memory 배열은 짧아지지 않는다)."""
    for c in list(arrays(v)):
        c.gone, c.out, c.loose, c.shrunk, c.inside = {}, {}, False, False, frozenset()
    _tame(v)


def _tame(v) -> None:
    if isinstance(v, StructVariable):
        for m in v.members.values():
            _tame(m)
    elif isinstance(v, ArrayVariable):
        v.wild = None
        if not flat(v.typeInfo.arrayBaseType):
            for e in [*v.elements.values(), *v.sym_cells.values(), *([v.summary] if v.summary is not None else [])]:
                _tame(e)


def before(dst):
    """통째 대입 전의 dst 에서 남겨야 할 것 — 없으면 None."""
    if flat(dst.typeInfo):
        return None
    if isinstance(dst, ArrayVariable) and dst.typeInfo.isDynamicArray and flat(dst.typeInfo.arrayBaseType):
        s = _shell(dst)
        s.gone = dst.gone
        if dst.loose:
            s.elements = dst.elements
        return s
    return _copy(dst)


def inherit(new, old) -> None:
    """storage 의 값 old 자리에 new 를 대입했다 — 동적 배열마다 새 길이 밖의 칸은 옛 칸을 지운 것이다. new 가 어디서 왔든 그쪽의 길이 밖은 옮기지 않는다."""
    if isinstance(new, StructVariable):
        for m, v in new.members.items():
            if m in old.members:
                inherit(v, old.members[m])
        return
    if not isinstance(new, ArrayVariable):
        return
    deep = not flat(new.typeInfo.arrayBaseType)
    if new.typeInfo.isDynamicArray:
        a, _b = bounds(new)
        new.gone, new.out, new.loose, new.shrunk, new.inside = {}, {}, False, False, frozenset()
        if not old.typeInfo.isDynamicArray:
            return
        gone, loose = emptied(old)
        shorter = bounds(old)[1] > a
        new.loose, new.shrunk = loose, old.shrunk or shorter
        new.inside = frozenset() if shorter else old.inside
        for k, v in gone.items():
            if k >= a:
                put(new, k, v)
    if not deep:
        return
    dirty = old.wild is not None or any(c.gone or c.loose or c.wild is not None for c in arrays(old))
    oa, ob = bounds(old)
    for k, e in new.elements.items():
        parts = ([_copy(old.read_element(k))] if k < ob else []) + ([_copy(outside(old, k))] if k >= oa else [])
        inherit(e, parts[0] if len(parts) == 1 else _join(*parts))
    for e in new.sym_cells.values():
        forget(e)
        mark(e, dirty)
    new.wild = frozenset() if dirty and new.summary is None else None
    if new.summary is not None:
        forget(new.summary)
        mark(new.summary, dirty)


def merge(v1, v2, new, mode) -> None:
    """합류 — new 는 elements·길이를 이미 합친 배열."""
    if new is v1:                                                   # 제자리 합류 — 왼쪽의 자리를 남겨 두고 읽는다
        import copy
        v1 = copy.copy(v1)
    if not (v1.shrunk or v2.shrunk or v1.gone or v2.gone or v1.loose or v2.loose):
        new.gone, new.out, new.inside = {}, {}, frozenset()
        return
    if mode == "narrow":                                            # 좁히기의 오른쪽은 그 자체로 맞는 값이다
        new.gone, new.loose, new.shrunk, new.inside = {k: _copy(v) for k, v in v2.gone.items()}, v2.loose, v2.shrunk, v2.inside
        new.out = {k: _copy(v) for k, v in v2.out.items() if k in new.sym}
        return
    new.gone, new.loose, new.shrunk = {}, v1.loose or v2.loose, v1.shrunk or v2.shrunk
    new.inside = _meet_names(*(v.inside if v.shrunk else None for v in (v1, v2))) or frozenset()
    new.out = {}
    for k in sorted({*v1.out, *v2.out}):                            # 짧아진 적 없는 쪽에는 "밖" 인 경우가 없다
        parts = [_copy(v.out[k]) for v in (v1, v2) if k in v.out]
        if k in new.sym and all(k in v.out or not v.shrunk for v in (v1, v2)):
            new.out[k] = parts[0] if len(parts) == 1 else _join(*parts, mode)
    for k in sorted({*v1.gone, *v2.gone}):
        parts = [_copy(outside(v, k)) for v in (v1, v2) if k >= bounds(v)[0]]       # 확실히 안인 쪽은 보태지 않는다
        if parts:
            put(new, k, parts[0] if len(parts) == 1 else _join(*parts, mode))


def equal(v1, v2) -> bool:
    if (v1.loose, v1.shrunk, v1.inside, v1.out.keys()) != (v2.loose, v2.shrunk, v2.inside, v2.out.keys()):
        return False
    if not all(_same(v1.out[k], v2.out[k]) for k in v1.out):
        return False
    return all(_same(outside(v1, k), outside(v2, k)) for k in {*v1.gone, *v2.gone})
