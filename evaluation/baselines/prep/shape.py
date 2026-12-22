# -*- coding: utf-8 -*-
"""값마다의 꼴(정의 2 절 6)과, 이름으로 바로 넣을 수 없는 값을 계약의 다른 함수로 넣을 수 있는가(4 절 1). AST 와 storage layout 만 쓴다."""
from gen import V, Cannot, text, walk
NAMES = {"": "단순 변수", "M": "mapping", "S": "struct", "MS": "mapping 안의 struct", "SM": "struct 안의 mapping", "A": "동적 배열", "AS": "struct 의 배열", "F": "정적 배열"}


def shape(fn, r):
    """값 하나 → (꼴의 이름, 지나온 차례, 표지). 차례: M mapping, S struct 의 멤버, A 동적 배열, F 정적 배열."""
    tn, seq, flags = r["root"], "", []
    for k, x in r["segs"][1:]:
        seq += "S" if k == "mem" else "M" if tn["nodeType"] == "Mapping" else "A" if tn.get("length") is None else "F"
        tn = fn.T.step(tn, x if k == "mem" else None)
    if r["len"] is not None:
        flags.append("배열의 길이")
        seq += "A"
    if r["t"] in ("string", "bytes"):
        flags.append("string·bytes")
    if shares(fn, r):
        flags.append("한 칸을 나눠 씀")
    return NAMES.get(seq) or ("겹친 mapping" if set(seq) == {"M"} else "그 밖"), seq, flags


def shares(fn, r):
    """이 값이 놓이는 slot 에 다른 변수나 멤버가 함께 놓이는가."""
    if fn.lib or r["len"] is not None:
        return False
    L = next((x for x in fn.lay["storage"] if x["label"] == r["name"]), None)
    if not L:
        return False
    types, near, me, t = fn.lay["types"], fn.lay["storage"], L, fn.lay["types"][L["type"]]
    for k, x in r["segs"][1:]:
        if k == "mem":
            near = t["members"]
            me = next(m for m in near if m["label"] == x)
            t = types[me["type"]]
        else:
            t = types[t["value"] if t["encoding"] == "mapping" else t["base"]]
            near = me = None
            if t["encoding"] == "inplace" and "members" not in t and int(t["numberOfBytes"]) <= 16 and tn_array(fn, r, k):
                return True
    return bool(me) and "members" not in t and sum(m["slot"] == me["slot"] for m in near) > 1


def tn_array(fn, r, k):
    """마지막 걸음이 배열의 원소인가(작은 원소는 한 칸을 나눠 쓴다)."""
    tn = r["root"]
    for k, x in r["segs"][1:-1]:
        tn = fn.T.step(tn, x if k == "mem" else None)
    return r["segs"][-1][0] == "idx" and tn["nodeType"] == "ArrayTypeName"


def writers(fn):
    """상태변수의 이름 → 그것에 쓰는 함수의 갈래("함수": 생성자 아닌 internal·public·external 함수, "생성자"). private 함수가 쓰면 그것을 부르는 함수로 올라간다."""
    T, ids = fn.T, {v["id"]: n for n, v in fn.vars.items()}
    fs = [n for c in fn.lin for n in c["nodes"] if n["nodeType"] == "FunctionDefinition" and n.get("body")]
    hit, call = {}, {}

    def root(e, al):
        while e and e["nodeType"] in ("IndexAccess", "MemberAccess", "TupleExpression"):
            e = e.get("baseExpression") or e.get("expression") or (e["components"][0] if len(e.get("components") or []) == 1 else None)
        d = e.get("referencedDeclaration") if e and e["nodeType"] == "Identifier" else None
        return al.get(d, ids.get(d))
    for f in fs:
        al, w = {}, set()
        for n in walk(f["body"]):                       # 지역 storage 포인터는 가리키는 상태변수로 본다
            if n["nodeType"] == "VariableDeclarationStatement" and len(n["declarations"]) == 1 and n["declarations"][0] and n["declarations"][0].get("storageLocation") == "storage" and n.get("initialValue"):
                al[n["declarations"][0]["id"]] = root(n["initialValue"], al)
        for n in walk([f["body"], f.get("modifiers") or []]):
            t = n["nodeType"]
            if t == "Assignment":
                for x in n["leftHandSide"]["components"] if n["leftHandSide"]["nodeType"] == "TupleExpression" else [n["leftHandSide"]]:
                    w.add(root(x, al))
            elif t == "UnaryOperation" and n["operator"] in ("++", "--", "delete"):
                w.add(root(n["subExpression"], al))
            elif t == "FunctionCall" and n.get("kind") == "functionCall":
                g = n["expression"]
                d = T.by.get(g.get("referencedDeclaration")) or {}
                if d.get("nodeType") == "FunctionDefinition":
                    call.setdefault(f["id"], set()).add(d["id"])
                    if d.get("stateMutability") not in ("view", "pure"):      # storage 참조를 받는 함수(라이브러리 등)에 넘김
                        for p, a in zip(d["parameters"]["parameters"][-len(n["arguments"]):] if n["arguments"] else [], n["arguments"]):
                            if p.get("storageLocation") == "storage":
                                w.add(root(a, al))
                        if g["nodeType"] == "MemberAccess" and (T.by.get(d.get("scope")) or {}).get("contractKind") == "library":
                            w.add(root(g["expression"], al))
                elif g["nodeType"] == "MemberAccess" and g["memberName"] in ("push", "pop"):
                    w.add(root(g["expression"], al))
        hit[f["id"]] = w - {None}
    by = {f["id"]: f for f in fs}
    grow = True
    while grow:                                         # private 함수의 쓰기는 부르는 쪽의 것
        grow = False
        for f in fs:
            for g in call.get(f["id"], ()):
                if g in by and by[g]["visibility"] == "private" and not hit[g] <= hit[f["id"]]:
                    hit[f["id"]] |= hit[g]
                    grow = True
    out = {}
    for f in fs:
        for v in hit[f["id"]]:
            if f["kind"] == "constructor":
                out.setdefault(v, "생성자만")
            elif f["visibility"] != "private":
                out[v] = "함수"
    return out


def values(fn):
    """케이스의 저장 값마다 {경로, 꼴, 차례, 표지, 넣음(0 이 아님), 읽음}."""
    out, keep = [], fn.drop
    fn.drop = set()
    try:
        rows = [] if fn.lib else fn.rows()
        if fn.lib:
            for i, (p, q) in enumerate(zip(fn.c["params"], fn.fd["parameters"]["parameters"])):
                if q.get("storageLocation") == "storage" or q["typeName"]["nodeType"] == "Mapping":
                    rs = [fn.row(f["path"], q["typeName"], f.get("value"), int(f["length"]) if "length" in f and "value" not in f else None, None, p["name"], "internal") for f in p.get("fields") or []]
                    rows += [r for r in rs if fn.needed(r)]
        for r in rows:
            n, s, fl = shape(fn, r)
            out.append({"경로": r["path"], "꼴": n, "차례": s, "표지": fl, "읽음": fn.lib or not r["st"] or int(r["st"]["slot"], 16) in fn.ref["read"]})
    except Cannot:
        pass
    finally:
        fn.drop = keep
    return out


def args(fn):
    """인자로 넘기는 struct 와 배열의 꼴."""
    out = []
    for p, q in zip(fn.c["params"], fn.fd["parameters"]["parameters"]):
        tn, s = q["typeName"], ""
        while True:
            if tn["nodeType"] == "Mapping":
                s, tn = s + "M", tn["valueType"]
            elif tn["nodeType"] == "ArrayTypeName":
                s, tn = s + ("A" if tn.get("length") is None else "F"), tn["baseType"]
            else:
                break
        s += "S" if fn.T.struct(tn) else ""
        if s:
            out.append({"이름": p["name"], "차례": s, "꼴": {"S": "struct", "A": "동적 배열", "AS": "struct 의 배열", "F": "정적 배열", "FS": "struct 의 정적 배열"}.get(s, "그 밖"), "넣는 값": len(p.get("fields") or [])})
    return out


def ours(fn):
    """우리 도구에서 적는 칸의 수와, 칸으로 적을 수 없는 값(도구 때문)."""
    c = fn.c
    n = {"인자": sum(len(p["fields"]) if p.get("fields") else 1 for p in c["params"]), "상태": len({s["path"] for s in c["state"]}), "환경": len(c["context"]), "보낸 주소": int(fn.needs_sender()), "외부 반환": len(c["externals"])}
    return {"칸": n, "모두": sum(n.values()), "칸으로 적을 수 없는 것(도구 때문)": sum(u.get("by") == "tool" for u in c["unfilled"])}
