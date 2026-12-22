# -*- coding: utf-8 -*-
"""입력 하나를 바꿔 다시 볼 때 고칠 곳의 수(정의 baselines/PREPARATION_DEFINITION.md 2 절 5). 같은 생성기를 바꾼 케이스로 다시 돌려 두 글을 견준다. 문장(명령)마다 한 줄이므로 줄로 견준다.
- 리터럴: 값을 그 자리에 바로 적은 글에서 달라진 줄의 수.
- 변수: 두 줄 넘게 고쳐야 하는 입력을 모두 파일 맨 위의 constant(명령 목록에서는 sh 의 변수)로 뺀 글에서 달라진 줄의 수. 늘어난 선언의 수를 함께 낸다."""
import collections
from gen import Cannot


def lines(x):
    t = "\n".join([x.get("test") or "", x["sol"] or "" if "sol" in x else x.get("host") or "", *(x.get("vars") or []), *(x.get("cmds") or [])])
    return collections.Counter(l.strip() for l in t.split("\n") if l.strip())


def moved(a, b):
    a, b = lines(a), lines(b)
    return max(sum((a - b).values()), sum((b - a).values()))


def marks(fn, cells):
    return {c: f"A_{c[1]}" if c[0] == "addr" else f"V_{i}" for i, c in enumerate(fn.ints) if c in cells} | {c: f"A_{c[1]}" for c in cells if c[0] == "addr"}


def study(fn, make):
    """make(fn) = 고른 길로 만든 글. → (입력마다의 행, 변수로 뺀 글 또는 None)."""
    base, rows, gs = make(fn), [], {}
    for cell, kind in fn.inputs():
        row = {"입력": ".".join(cell), "갈래": kind, "우리 칸": fn.cells_of(cell)}
        rows.append((cell, row))
        try:
            gs[cell] = fn.vary(cell)
            row["리터럴"] = moved(base, make(gs[cell]))
        except Cannot as e:
            row["못 바꿈"] = str(e)
            gs.pop(cell, None)
    M = marks(fn, [c for c, r in rows if r.get("리터럴", 0) >= 2])
    if not M:
        for _, r in rows:
            if "리터럴" in r:
                r["변수"] = r["리터럴"]
        return [r for _, r in rows], None
    fn.mark = M
    try:
        out = make(fn)
        for c, r in rows:
            if c in gs:
                gs[c].mark = M
                r["변수"] = moved(out, make(gs[c]))
    finally:
        fn.mark = {}
    return [r for _, r in rows], out
