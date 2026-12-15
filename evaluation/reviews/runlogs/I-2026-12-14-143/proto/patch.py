import sys
p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
old1 = """                nm = st.var_name if t == "variableDeclaration" else st.left.identifier
                try:
                    lb = lab(rhs, frame)"""
new1 = """                nm = st.var_name if t == "variableDeclaration" else st.left.identifier
                _r0 = _ap_spine(rhs)[0] if _ap_is_access(rhs) else rhs
                if _ap_is_ident(_r0) and str(_r0.identifier) in ptrs and str(_r0.identifier) not in frame["sub"]:
                    pend.append((nm, rhs, str(_r0.identifier)))     # PROTO: 포인터를 포인터(의 접근)에 묶음 — 아래에서 전이적으로
                    continue
                try:
                    lb = lab(rhs, frame)"""
old2 = """        # lost = 묶음 중 하나라도 칸으로 옮기지 못한(뿌리도 모르는) 포인터 — 다른 묶음이 옮겨져도 감사에 남긴다(scan 의 포인터 갈래)
        return ptrs,"""
new2 = """        # PROTO: 전이 합성 — q 의 묶음 b 마다 rhs 를 q := b 로 옮긴다. 순환(자기 자신에 닿음)은 lost 그대로.
        deps = {}
        for _nm, _rhs, _q in pend:
            deps.setdefault(_nm, set()).add(_q)
        def _reach(a, seen=()):
            for d in deps.get(a, ()):
                if d in seen:
                    continue
                yield d
                yield from _reach(d, seen + (d,))
        cyc = {a for a in deps if a in set(_reach(a))}
        for _it in range(len(pend) + 2):
            ch = False
            for _nm, _rhs, _q in pend:
                if _nm in cyc or _q in cyc:
                    continue
                for b in sorted(out.get(_q, ())):
                    fr = {**frame, "sub": {**frame["sub"], _q: b}}
                    try:
                        x = (lab(_rhs, fr), b[1])
                        if x not in out.setdefault(_nm, set()):
                            out[_nm].add(x); ch = True
                    except _Untranslatable:
                        ur = uroot_of(_rhs, fr)
                        if ur is None:
                            if _nm not in lost:
                                lost.add(_nm); ch = True
                        elif ur not in unt.setdefault(_nm, set()):
                            unt[_nm].add(ur); ch = True
                for u in sorted(unt.get(_q, ())):
                    fr = {**frame, "sub": {**frame["sub"], _q: (None, "StateVar")}, "uroot": {**(frame.get("uroot") or {}), _q: u}}
                    ur = uroot_of(_rhs, fr)
                    if ur is not None and ur not in unt.setdefault(_nm, set()):
                        unt[_nm].add(ur); ch = True
                if _q in lost and _nm not in lost:
                    lost.add(_nm); ch = True
            if not ch:
                break
        for _nm, _rhs, _q in pend:
            if _nm in cyc or (_q not in out and _q not in unt):
                lost.add(_nm)
        out = {k: v for k, v in out.items() if v}
        unt = {k: v for k, v in unt.items() if v}
        # lost = 묶음 중 하나라도 칸으로 옮기지 못한(뿌리도 모르는) 포인터 — 다른 묶음이 옮겨져도 감사에 남긴다(scan 의 포인터 갈래)
        return ptrs,"""
old3 = """        out = {}
        unt = {}
        lost = set()
        for g in f.graph.nodes():"""
new3 = """        out = {}
        unt = {}
        lost = set()
        pend = []
        for g in f.graph.nodes():"""
for o, n in ((old1, new1), (old2, new2), (old3, new3)):
    assert s.count(o) == 1, o[:60]
    s = s.replace(o, n)
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))
print("patched")
