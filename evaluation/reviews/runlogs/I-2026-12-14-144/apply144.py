import sys
sys.path.insert(0, r"C:/Users/isjeon/AppData/Local/Temp/claude/s/148714511552/scratchpad")
from ed104a_lib import edit
old1 = """        out = {}
        unt = {}
        lost = set()
        for g in f.graph.nodes():"""
new1 = """        out = {}
        unt = {}
        lost = set()
        pend = []       # (2026-12-15, I-144) 오른쪽 뿌리가 다른 지역 포인터인 묶음 (포인터, 오른쪽, 그 포인터) — 아래에서 전이적으로
        for g in f.graph.nodes():"""
old2 = """                nm = st.var_name if t == "variableDeclaration" else st.left.identifier
                try:
                    lb = lab(rhs, frame)"""
new2 = """                nm = st.var_name if t == "variableDeclaration" else st.left.identifier
                r0 = _ap_spine(rhs)[0] if _ap_is_access(rhs) else rhs
                if _ap_is_ident(r0) and str(r0.identifier) in ptrs and str(r0.identifier) not in frame["sub"]:
                    pend.append((nm, rhs, str(r0.identifier)))
                    continue
                try:
                    lb = lab(rhs, frame)"""
old3 = """        # lost = 묶음 중 하나라도 칸으로 옮기지 못한(뿌리도 모르는) 포인터 — 다른 묶음이 옮겨져도 감사에 남긴다(scan 의 포인터 갈래)
        return ptrs,"""
new3 = """        # (2026-12-15 사용자 승인, LOG_impl I-143·I-144 — D2-30 (b) 를 전이적으로) 포인터를 다른 지역 포인터(의 접근)에 묶는 꼴
        #   (`P storage p = pm[id]; R storage r = p.rs[u];`) — p 의 묶음 b 마다 p := b 로 오른쪽을 다시 옮긴다(callee storage 파라미터의
        #   sub 치환과 같은 번역). 예전엔 깊이 0 에서는 라벨 뿌리가 지역 이름이라 classify 가 None, callee 에서는 옮길 수 없어 uroot 도
        #   None 이 되어 묶음이 빠졌고 r.v 는 칸 없이 ⊤ 로 읽혔다(GovernorAlpha/Bravo receipt.hasVoted, 감사 dropped_storage_ref,
        #   KNOWN_ISSUES I39). 옮길 수 없으면 뿌리 전체 칸(I-35 G2), p 가 옮길 수 없는 묶음이면 그 뿌리를 물려받고, p 가 lost 면 r 도 lost.
        #   서로 닿는 순환(`r = p; p = r;`)은 예전처럼 lost 로 둔다.
        deps = {}
        for nm, _rhs, q in pend:
            deps.setdefault(nm, set()).add(q)

        def reach(a):
            seen, todo = set(), list(deps.get(a, ()))
            while todo:
                d = todo.pop()
                if d not in seen:
                    seen.add(d)
                    todo += list(deps.get(d, ()))
            return seen
        cyc = {a for a in deps if a in reach(a)}
        for _ in range(len(pend) + 1):
            changed = False
            for nm, rhs, q in pend:
                if nm in cyc or q in cyc:
                    continue
                for b in sorted(out.get(q, ())):
                    fr = {**frame, "sub": {**frame["sub"], q: b}}
                    try:
                        x = (lab(rhs, fr), b[1])
                    except _Untranslatable:
                        ur = uroot_of(rhs, fr)
                        if ur is None:
                            changed |= nm not in lost
                            lost.add(nm)
                        elif ur not in unt.setdefault(nm, set()):
                            unt[nm].add(ur)
                            changed = True
                        continue
                    if x not in out.setdefault(nm, set()):
                        out[nm].add(x)
                        changed = True
                for u in sorted(unt.get(q, ())):
                    ur = uroot_of(rhs, {**frame, "sub": {**frame["sub"], q: (None, "StateVar")},
                                        "uroot": {**(frame.get("uroot") or {}), q: u}})
                    if ur is not None and ur not in unt.setdefault(nm, set()):
                        unt[nm].add(ur)
                        changed = True
                if q in lost and nm not in lost:
                    lost.add(nm)
                    changed = True
            if not changed:
                break
        for nm, _rhs, q in pend:
            if nm in cyc or (not out.get(q) and not unt.get(q)):
                lost.add(nm)
        out = {k: v for k, v in out.items() if v}
        unt = {k: v for k, v in unt.items() if v}
        # lost = 묶음 중 하나라도 칸으로 옮기지 못한(뿌리도 모르는) 포인터 — 다른 묶음이 옮겨져도 감사에 남긴다(scan 의 포인터 갈래)
        return ptrs,"""
edit("engine_api.py", [(old1, new1), (old2, new2), (old3, new3)])
print("ok")
