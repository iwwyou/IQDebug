# -*- coding: utf-8 -*-
"""준비 작업을 세려고 기존 도구의 파일을 만든다(정의 baselines/PREPARATION_DEFINITION.md 1 절). 케이스, 정규화한 소스의 AST 와 storage layout, 기준 실행의 기록에서만 만들고 난수·시각을 쓰지 않는다.
길(way):
  D0   대상을 그대로 배포하고 값은 바깥에서 넣는다(읽는 함수가 있으면 stdstore, 없으면 자리를 계산해 vm.store)
  D1   시험 계약이 대상을 상속하고 시험 함수 안에서 이름으로 넣는다. 라이브러리 함수는 시험 계약에서 바로 부른다
  D2   대상을 상속한 계약 H 를 따로 쓰고 그 안의 함수에서 이름으로 넣는다(이름으로 못 넣는 private 은 D0 처럼 바깥에서)
  끝의 k  생성자의 인자를 0 대신 0 이 아닌 작은 값으로 준다(0 을 거부하는 생성자가 많다). 생성자의 인자가 없으면 만들지 않는다
  끝의 c  k 이고, 생성자가 부르는 외부 계약의 응답을 배포하기 전에 정한다(vm.mockCall). 시험 계약이 상속하는 D1 에는 없다(생성자가 시험보다 먼저 돈다)
  D0e·D2e  같은 것이되 생성자를 돌리지 않고 실행 코드만 놓는다(vm.etch + vm.getDeployedCode)
만들 수 없으면 Cannot(까닭). 실제로 되는지는 run.py 가 컴파일하고 실행해서 정한다."""
import collections, re
from values import B, E, V, SP, SENDER, Cannot, Cells, Target, hexaddr, is_bytesn, is_contract, key_type, plain, text, walk, zero      # noqa: F401
WAYS = ("D0", "D0k", "D0c", "D0e", "D1", "D1k", "D2", "D2k", "D2c", "D2e")
ENV = (({"TIMESTAMP"}, "vm.warp(%d);", "block.timestamp"), ({"NUMBER", "BLOCKHASH"}, "vm.roll(%d);", "block.number"), ({"CHAINID"}, "vm.chainId(%d);", "block.chainid"),
       ({"COINBASE"}, "vm.coinbase(address(%d));", "block.coinbase"), ({"BASEFEE"}, "vm.fee(%d);", "block.basefee"), ({"PREVRANDAO", "DIFFICULTY"}, "vm.prevrandao(bytes32(uint256(%d)));", "block.prevrandao"))


class Fn(Cells):
    """함수 하나. ref = {opcodes, exec_env, mocks: {주소: {selector: [word …]}}} (기준 실행에서)."""
    def __init__(self, T, case, ref):
        super().__init__(T, case)
        self.ref, self.rel = ref, case["file"].split("/", 2)[2]
        self.d = T.tops[self.rel, case["contract"]]
        self.lib, self.lin = self.d["contractKind"] == "library", [T.by[i] for i in self.d["linearizedBaseContracts"]]
        st, ln, _ = case["definition_id"].split("|")[-1].split(":")
        hit = [n for c in self.lin for n in c["nodes"] if n["nodeType"] == "FunctionDefinition" and n["src"].startswith(f"{st}:{ln}:")]
        if len(hit) != 1:
            raise Cannot("대상 함수를 AST 에서 하나로 정하지 못함")
        self.fd, self.vars = hit[0], {}
        for c in self.lin:
            for n in c["nodes"]:
                if n["nodeType"] == "VariableDeclaration":
                    self.vars.setdefault(n["name"], n)
        self.pub = self.fd["visibility"] in ("public", "external")
        self.ops, self.own = set().union(*(set(x) for x in ref["opcodes"].values())), set(ref["opcodes"].get("target") or {})
        self.lay = None if self.lib else T.u.layout(case["contract"])[0]

    def rows(self):
        out = []
        for s in self.c["state"]:
            if "immutable" in s:
                continue
            nm = V._path_segments(s["path"])[0][1]
            if nm not in self.vars:
                raise Cannot("상태변수를 못 찾음")
            v = self.vars[nm]
            r = self.row(s["path"], v["typeName"], s.get("value"), int(s["length"]) if "length" in s and "value" not in s else None, s.get("storage"), nm, v["visibility"])
            if self.needed(r) and r["path"] not in [x["path"] for x in out]:      # 같은 칸이 케이스에 두 줄이면(다른 이름) 한 번만
                out.append(r)
        return out

    # ── 바깥에서 넣기 ──
    def getter(self, r):
        """값을 그대로 돌려주는 바깥 함수 → (sig, [(열쇠 형식, 열쇠 글)], struct 안의 몇 번째인가). 없으면 None."""
        if r["len"] is not None:
            return None
        abi = lambda t: "address" if t.startswith("address") or is_contract(t) else "uint8" if t.startswith("enum ") else t
        keys, tn, mems = [], r["root"], []
        for k, x in r["segs"][1:]:
            if k == "idx":
                keys.append((key_type(tn), x))
            else:
                mems.append((tn, x))
            tn = self.T.step(tn, x if k == "mem" else None)
        if r["vis"] == "public" and len(mems) <= 1 and (not mems or r["segs"][-1][0] == "mem"):
            dep = None
            if mems:
                ms = [m for m in self.T.struct(mems[0][0])["members"] if m["typeName"]["nodeType"] not in ("Mapping", "ArrayTypeName")]
                if any(self.T.struct(m["typeName"]) for m in ms) or mems[0][1] not in [m["name"] for m in ms]:
                    return None
                dep = [m["name"] for m in ms].index(mems[0][1])
            return f"{r['name']}({','.join(abi(t) for t, _ in keys)})", keys, dep
        for c in self.lin:
            for f in c["nodes"]:
                b = (f.get("body") or {}).get("statements") or []
                if f["nodeType"] != "FunctionDefinition" or f["visibility"] not in ("public", "external") or f["stateMutability"] != "view" or f.get("modifiers") or len(b) != 1 or b[0]["nodeType"] != "Return":
                    continue
                e, at, ok = b[0].get("expression"), [], True
                for k, x in reversed(r["segs"][1:]):
                    if e and k == "idx" and e["nodeType"] == "IndexAccess" and (e.get("indexExpression") or {}).get("nodeType") == "Identifier":
                        at.append((e["indexExpression"]["referencedDeclaration"], x))
                        e = e["baseExpression"]
                    elif e and k == "mem" and e["nodeType"] == "MemberAccess" and e["memberName"] == x:
                        e = e["expression"]
                    else:
                        ok = False
                        break
                P = f["parameters"]["parameters"]
                if ok and e and e["nodeType"] == "Identifier" and e.get("referencedDeclaration") == self.vars[r["name"]]["id"] and sorted(p["id"] for p in P) == sorted(i for i, _ in at):
                    m = dict(at)
                    return f"{f['name']}({','.join(abi(text(p['typeName'])) for p in P)})", [(text(p["typeName"]), m[p["id"]]) for p in P], None
        return None

    def slot_expr(self, r, me):
        """저장 자리를 손으로 적는 식 → (식, 해시의 수, 자리 더하기의 수). storage layout 의 시작 번호에서 열쇠마다 해시한다."""
        L = next(x for x in self.lay["storage"] if x["label"] == r["name"])
        types, e, num, nh, add = self.lay["types"], None, int(L["slot"]), 0, 0
        t = types[L["type"]]
        for k, x in r["segs"][1:]:
            cur = f"uint256({num})" if e is None else f"uint256({e})" + (f" + {num}" if num else "")
            if k == "mem":
                m = next(m for m in t["members"] if m["label"] == x)
                num += int(m["slot"])
                add, t = add + (int(m["slot"]) > 0), types[m["type"]]
            elif t["encoding"] == "mapping":
                kt = types[t["key"]]["label"]
                e = f"keccak256(abi.{'encodePacked' if kt in ('string', 'bytes') else 'encode'}({self.key(x, kt, me)}, {cur}))"
                num, nh, t = 0, nh + 1, types[t["value"]]
            else:
                b, i = types[t["base"]], int(x)
                nb = int(b["numberOfBytes"])
                off = i // (32 // nb) if nb <= 16 else i * ((nb + 31) // 32)
                if t["encoding"] == "dynamic_array":
                    e, num, nh = f"keccak256(abi.encode({cur}))", off, nh + 1
                else:
                    num += off
                add, t = add + (off > 0), b
        return f"bytes32(uint256({num}))" if e is None else f"bytes32(uint256({e}) + {num})" if num else e, nh, add

    def as_uint(self, r, me):
        if r["len"] is not None:
            return str(r["len"])
        t, v = r["t"], self.lit(r["v"], r["t"], me)
        if t in ("string", "bytes"):
            raise Cannot("문자열을 저장 자리에 손으로 채워야 함")
        if t.startswith("address") or is_contract(t):
            return f"uint256(uint160(address({v})))"
        if t == "bool":
            return "1"
        if t.startswith("enum "):
            return f"uint256(uint8({v}))"
        if t.startswith("int"):
            return f"uint256(uint{t[3:] or 256}({t}({v})))"
        return f"uint256(uint{8 * int(t[5:])}({v}))" if is_bytesn(t) else v

    def outside(self, rows, me, hand):
        """한 값 또는 한 slot 에 한 문장. hand 에 도구가 찾은 것과 손으로 계산한 것을 센다."""
        out, slots = [], collections.OrderedDict()
        for r in rows:
            g = self.getter(r)
            if not g:
                if not r["st"]:
                    raise Cannot("저장 자리를 풀지 못함")
                slots.setdefault(r["st"]["slot"], []).append(r)
                continue
            sig, keys, dep = g
            s = "stdstore" + (".enable_packed_slots()" if int(r["st"]["bytes"]) < 32 else "") + f'.target(address({me})).sig("{sig}")'
            for t, k in keys:
                x = self.key(k, t, me)
                s += f".with_key({x if t.startswith('address') else f'address({x})' if is_contract(t) else f'uint256({x})' if t.startswith('uint') else f'uint256(int256({x}))' if t.startswith('int') else f'uint256(uint8({x}))' if t.startswith('enum ') else f'bytes32({x})'})"
            t, v = r["t"], self.lit(r["v"], r["t"], me)
            w = v if t == "bool" else f"address({v})" if t.startswith("address") or is_contract(t) else f"int256({v})" if t.startswith("int") else f"bytes32({v})" if is_bytesn(t) else f"uint256({self.as_uint(r, me)})" if t not in ("string", "bytes") else None
            if w is None:
                raise Cannot("문자열은 stdstore 로 넣을 수 없음")
            out.append(s + (f".depth({dep})" if dep is not None else "") + f".checked_write({w});")
            hand["도구가 찾은 값"] += 1
        for g in slots.values():
            e, nh, add = self.slot_expr(g[0], me)
            off = lambda r: 8 * int(r["st"].get("offset") or 0)
            ps = [f"({self.as_uint(r, me)} << {off(r)})" if off(r) else self.as_uint(r, me) for r in g]
            hand.update({"자리를 계산한 값": len(g), "해시": nh, "자리 더하기": add, "나눠 쓰는 값의 합치기": sum(off(r) > 0 for r in g)})
            out.append(f"vm.store(address({me}), {e}, bytes32(uint256({' | '.join(ps)})));")
        return out

    # ── 환경, 외부 계약, 인자, 생성자 ──
    def env(self, me):
        x = self.ref["exec_env"]
        out = [f % int(x[k]) for op, f, k in ENV if op & self.ops]
        b = self.c["context"].get("address(this).balance")
        return out + ([f"vm.deal(address({me}), {int(b)});"] if b else [])

    def mocks(self, info):
        """실제로 불린 (주소, selector)마다 vm.mockCall 한 문장. 값은 기준 실행의 대역이 돌려준 것이다."""
        out = []
        for a, st in sorted(self.ref["mocks"].items()):
            if not st and "EXTCODESIZE" in self.ops and a in self.ref["sized"]:      # 부르지 않았지만 코드가 있는지 보는 주소
                out.append(f'vm.etch(address({hexaddr(int(a, 16))}), hex"00");')
                info["코드만 놓는 주소"] += 1
            for sel, words in sorted(st.items()):
                fs = self.T.sel.get(sel)
                if not fs and sel in self.T.low:
                    w = list(words) or [1]
                    out.append(f"vm.mockCall(address({hexaddr(int(a, 16))}), abi.encodeWithSelector({self.T.low[sel]}), abi.encode({', '.join(f'uint256({x})' for x in w)}));")
                    info.update({"외부 함수": 1, "정한 반환값": len(w)})
                    continue
                if not fs:
                    raise Cannot("불린 외부 함수의 선언이 소스에 없음")
                words_of = lambda x: sum((V._type_words(self.T, t)[0] or 1) for t in V._decl_returns(self.T, x))
                fs = [x for x in fs if x["id"] in self.T.called] or fs      # 같은 이름의 함수가 대상에도 있으면 호출식이 가리키는 쪽
                fs = [x for x in fs if words_of(x) == max(map(words_of, fs))]
                seen = set(self.T.u.out["sources"][self.rel]["ast"].get("exportedSymbols") or {})      # 대상 파일을 import 하면 보이는 이름
                f = next((x for x in fs if self.T.owner[x["id"]]["name"] in seen and self.T.owner[x["id"]]["contractKind"] != "library" and x["nodeType"] == "FunctionDefinition"), fs[0])
                own = self.T.owner[f["id"]]
                kinds = [V._dyn_kind(self.T, t) for t in V._decl_returns(self.T, f)]
                if any(k[0] == "unenc" for k in kinds):
                    raise Cannot("외부 함수의 반환 형식을 적을 수 없음")
                if any(k[0] == "dyn" for k in kinds):
                    w = words or []
                    if not w:
                        raise Cannot("동적 반환의 값이 기록에 없음")
                else:
                    n = sum(k[1] for k in kinds)
                    w = (list(words) + [1] * n)[:n]
                data = f"abi.encode({', '.join(f'uint256({x})' for x in w)})" if w else '""'
                uniq = own["name"] in seen and own["contractKind"] != "library" and f["nodeType"] == "FunctionDefinition" and sum(n.get("name") == f["name"] for n in own["nodes"]) == 1
                s = f"{own['name']}.{f['name']}.selector" if uniq else f"bytes4(0x{f['functionSelector']})"
                out.append(f"vm.mockCall(address({hexaddr(int(a, 16))}), abi.encodeWithSelector({s}), {data});")
                info.update({"외부 함수": 1, "정한 반환값": sum(k[1] if k[0] == "static" else 1 for k in kinds)})
        info["외부 계약"] = sum(bool(st) for st in self.ref["mocks"].values())
        return out

    def arg(self, tn, path, vals, lens, me, pre, nm):
        """인자 하나의 식. 한 식으로 못 적는 배열은 pre 에 문장을 더한다."""
        t, d = text(tn), self.T.struct(tn)
        if tn["nodeType"] == "ArrayTypeName":
            fixed, b = re.search(r"\[(\d+)\]$", t), tn["baseType"]
            n = int(fixed[1]) if fixed else lens.get(path, 0)
            if n > 64:
                raise Cannot("원소가 64 를 넘는 배열 인자")
            el = [self.arg(b, f"{path}[{i}]", vals, lens, me, pre, f"{nm}_{i}") for i in range(n)]
            if fixed:
                if n and re.fullmatch(r"u?int\d*", text(b)):
                    el[0] = f"{text(b)}({el[0]})"
                return f"[{', '.join(el)}]"
            if not n:
                return f"new {plain(t)}(0)"
            pre.append(f"{plain(t)} memory {nm} = new {plain(t)}({n});")
            z = None if d or self.T.struct(b) or b["nodeType"] == "ArrayTypeName" else zero(text(b))
            pre += [f"{nm}[{i}] = {x};" for i, x in enumerate(el) if x != z]
            return nm
        if d:
            return f"{d['canonicalName']}({', '.join(self.arg(m['typeName'], path + '.' + m['name'], vals, lens, me, pre, nm + '_' + m['name']) for m in d['members'])})"
        if t.startswith("function ") or tn["nodeType"] == "Mapping":
            raise Cannot("함수 형식이나 mapping 인자")
        return self.lit(vals.get(path), t, me) or zero(t)

    def ctor(self, c):
        """생성자의 인자. 본문이 `변수 = 인자` 로 넣으면 케이스가 그 변수(immutable 포함)에 준 값을, 아니면 0 에 해당하는 값을 준다. 배열은 memory 변수를 쓸 수 없어 빈 배열만."""
        f = V._ctor_of(self.T, c["id"])
        if not f:
            return []
        want = {(s["immutable"].get("name") if "immutable" in s else s["path"]): s.get("value") for s in self.c["state"]}
        feed = {}
        for n in walk(f.get("body") or {}):
            if n["nodeType"] == "Assignment" and n["leftHandSide"]["nodeType"] == "Identifier":
                r = n["rightHandSide"]
                while r["nodeType"] == "FunctionCall" and r.get("kind") == "typeConversion":
                    r = r["arguments"][0]
                if r["nodeType"] == "Identifier":
                    feed[r.get("referencedDeclaration")] = n["leftHandSide"]["name"]
        out = []
        for p in f["parameters"]["parameters"]:
            v = want.get(feed.get(p["id"]))
            x = self.arg(p["typeName"], "p", {} if v is None else {"p": v}, {}, "this", [], "c")
            out.append(self.one(text(p["typeName"]), len(out)) or x if v is None and self.ones else x)
        return out

    def ctor_mocks(self, info):
        """생성자들이 부르는 외부 함수마다 응답을 정하는 문장. 응답이 케이스의 변수(immutable 포함)로 들어가면 케이스의 값을, 아니면 0 이 아닌 작은 값을 돌려준다."""
        T, val, out, made = self.T, {}, [], set()         # val = 인자·지역변수·상태변수의 선언 번호 → 그 값을 적은 글
        want = {(s["immutable"].get("name") if "immutable" in s else s["path"]): s.get("value") for s in self.c["state"]}
        un = {cid for cid, _ in V._unprovided_ctors(T, self.d)}
        strip = lambda e: strip(e["arguments"][0]) if e["nodeType"] == "FunctionCall" and e.get("kind") == "typeConversion" else e["components"][0] if e["nodeType"] == "TupleExpression" and len(e["components"]) == 1 else e

        def known(e):
            e = strip(e)
            if e["nodeType"] == "Identifier":
                return val.get(e.get("referencedDeclaration"))
            return "address(this)" if e["nodeType"] == "MemberAccess" and e["memberName"] == "sender" and (e["expression"].get("name") == "msg") else None
        for c in self.lin:                                  # 파생된 계약부터: 부모에게 주는 인자를 안다
            f = V._ctor_of(T, c["id"])
            if f and c["id"] in un:
                val.update({p["id"]: a for p, a in zip(f["parameters"]["parameters"], self.ctor(c))})
            for nm, xs in [(m["modifierName"], m.get("arguments") or []) for m in (f or {}).get("modifiers", [])] + [(b["baseName"], b.get("arguments") or []) for b in c["baseContracts"]]:
                g = V._ctor_of(T, nm.get("referencedDeclaration")) if T.by.get(nm.get("referencedDeclaration"), {}).get("nodeType") == "ContractDefinition" else None
                if g and xs:
                    val.update({p["id"]: known(x) for p, x in zip(g["parameters"]["parameters"], xs) if known(x)})
        for c in reversed(self.lin):                        # 부모의 생성자부터 돈다
            f = V._ctor_of(T, c["id"])
            sts = [n for n in walk((f or {}).get("body") or {}) if n["nodeType"] in ("VariableDeclarationStatement", "ExpressionStatement")]
            into_, names = collections.defaultdict(list), {v["id"]: v["name"] for v in self.vars.values()}      # 값이 그대로 흘러가는 곳(형 변환은 벗김)
            for n in walk((f or {}).get("body") or {}):
                if n["nodeType"] == "Assignment" and n["leftHandSide"]["nodeType"] == "Identifier" and strip(n["rightHandSide"])["nodeType"] == "Identifier":
                    into_[strip(n["rightHandSide"]).get("referencedDeclaration")].append(n["leftHandSide"].get("referencedDeclaration"))
                if n["nodeType"] == "VariableDeclarationStatement" and len(n["declarations"]) == 1 and n["declarations"][0] and strip(n.get("initialValue") or {"nodeType": ""})["nodeType"] == "Identifier":
                    into_[strip(n["initialValue"]).get("referencedDeclaration")].append(n["declarations"][0]["id"])

            def goes(d, seen=()):
                """지역변수가 흘러 들어가는, 케이스가 값을 준 상태변수의 이름."""
                for q in into_.get(d, []):
                    if q in names and want.get(names[q]) is not None:
                        return names[q]
                    if q not in seen and (x := goes(q, (*seen, d))):
                        return x
            for n in sts:
                for a in walk(n):
                    if a["nodeType"] == "Assignment" and a["leftHandSide"]["nodeType"] == "Identifier" and known(a["rightHandSide"]):
                        val[a["leftHandSide"]["referencedDeclaration"]] = known(a["rightHandSide"])
                if n["nodeType"] == "VariableDeclarationStatement" and len(n["declarations"]) == 1 and n["declarations"][0] and n.get("initialValue") and known(n["initialValue"]):
                    val[n["declarations"][0]["id"]] = known(n["initialValue"])
                for e in walk(n):
                    g = e.get("expression") or {}
                    if e["nodeType"] != "FunctionCall" or e.get("kind") != "functionCall" or "external" not in (g.get("typeDescriptions", {}).get("typeIdentifier") or "") or g["nodeType"] != "MemberAccess":
                        continue
                    h = T.by.get(g.get("referencedDeclaration")) or {}
                    to = known(g["expression"])
                    if not h.get("functionSelector") or to is None:
                        raise Cannot("생성자가 부르는 외부 계약의 주소나 함수를 알 수 없음")
                    rs = [m for r in V._decl_returns(T, h) for m in [r]]
                    if any(V._dyn_kind(T, r)[0] != "static" and text(r) not in ("string", "bytes") for r in rs):
                        raise Cannot("생성자가 부르는 함수의 반환이 길이가 변함")
                    into = [None] * len(rs)
                    if n["nodeType"] == "VariableDeclarationStatement" and strip(n.get("initialValue") or {"nodeType": ""}) is e:
                        into = [(d and (d["id"], goes(d["id"]))) for d in n["declarations"]]
                    else:
                        for a in walk(n):
                            if a["nodeType"] == "Assignment" and strip(a["rightHandSide"]) is e:
                                L = a["leftHandSide"]
                                into = [x and x["nodeType"] == "Identifier" and (x["referencedDeclaration"], x["name"] if want.get(x["name"]) is not None else goes(x["referencedDeclaration"])) for x in (L["components"] if L["nodeType"] == "TupleExpression" else [L])]
                    ws = []
                    for i, r in enumerate(rs):
                        d, name = (into[i] if i < len(into) and into[i] else (None, None))
                        t = text(r)
                        x = (self.lit(want[name], t, "this") or zero(t)) if name in want and want[name] is not None else self.one(t, 16 + len(val) + i) or zero(t)
                        if d:
                            val[d] = re.sub(r"^\w[\w.]*\(payable\((.*)\)\)$", r"\1", x)
                        ws.append(x)
                    own = T.owner[h["id"]]
                    s = f"vm.mockCall({to if to.startswith('address') or to == SENDER else f'address({to})'}, abi.encodeWithSelector(bytes4(0x{h['functionSelector']})), abi.encode({', '.join(ws)}));" if ws else f"vm.mockCall({to}, abi.encodeWithSelector(bytes4(0x{h['functionSelector']})), \"\");"
                    if s not in made:
                        made.add(s)
                        out.append(s)
                        info.update({"생성자를 위한 외부 함수": 1, "생성자를 위한 반환값": len(ws)})
        if not out:
            raise Cannot("생성자가 외부 계약을 부르지 않음")
        return out

    @staticmethod
    def one(t, i):
        """0 이 아닌 작은 값(끝의 k)."""
        a = f"address(0x{0x2001 + i:x})"
        return "1" if re.fullmatch(r"u?int\d*", t) else a if t == "address" else f"payable({a})" if t == "address payable" else f"{plain(t)}(payable({a}))" if is_contract(t) else '"a"' if t == "string" else "true" if t == "bool" else None

    # ── 파일 한 벌 ──
    def build(self, way, solc, src, host):
        """→ {"test": 글, "host": 글|None, "info": 셈, "patch": private 을 열어야 하는가}. src = 대상 파일의 import 글, host = H 파일의 import 글."""
        T, fd, d, name, info = self.T, self.fd, self.d, self.d["name"], collections.Counter()
        base, etch, self.ones = way[:2], way.endswith("e"), way[2:] in ("k", "c")
        if way.endswith("k") and not any(p for c in self.lin for f in [V._ctor_of(T, c["id"])] if f for p in f["parameters"]["parameters"]):
            raise Cannot("생성자의 인자가 없음")
        abstract = d.get("abstract") or not d["fullyImplemented"]
        if d["contractKind"] == "interface":
            raise Cannot("interface")
        if self.lib and base != "D1":
            raise Cannot("라이브러리는 시험 계약에서 바로 부름(D1)")
        if base == "D0" and not self.pub:
            raise Cannot("바깥에서 부를 수 없는 함수")
        if base == "D0" and abstract:
            raise Cannot("추상 계약은 배포할 수 없음")
        if etch and any("immutable" in s for s in self.c["state"]):
            raise Cannot("실행 코드만 놓으면 immutable 이 비어 있음")
        me = "this" if base == "D1" else "c"
        rows = [] if self.lib else self.rows()
        inside = [r for r in rows if base != "D0" and r["vis"] != "private"]
        rest = [r for r in rows if r not in inside]
        if base == "D1" and rest:
            raise Cannot("private 변수(시험 계약이 상속하면 저장 자리가 밀리고 stdstore 가 자신과 섞임)")
        if base == "D2" and not inside and self.pub and not abstract:
            raise Cannot("이름으로 넣을 값이 없어 D0 과 같음")
        sv, spre, pre = [], [], []

        def sref(i, p, q):
            """storage 참조 인자 → 시험 계약의 상태변수에 케이스의 필드를 이름으로 넣고 그것을 넘긴다."""
            if not self.lib:
                raise Cannot("계약 함수의 storage 참조 인자")
            n = f"s{i}"
            sv.append(f"    {plain(text(q['typeName']))} internal {n};")
            rs = [self.row(f["path"], q["typeName"], f.get("value"), int(f["length"]) if "length" in f and "value" not in f else None, None, n, "internal") for f in p.get("fields") or []]
            rs = [r for r in rs if self.needed(r)]
            ss = self.named(rs, "this")
            spre.extend(ss)
            info.update({"값": len(rs), "이름으로 넣은 값": len(rs), "값을 넣는 문장": len(ss)})
            return n
        inner_me = "this" if base != "D0" and not self.pub else me
        args = []
        for i, (p, q) in enumerate(zip(self.c["params"], fd["parameters"]["parameters"])):
            if q.get("storageLocation") == "storage" or q["typeName"]["nodeType"] == "Mapping":
                args.append(sref(i, p, q))
                continue
            vals = {p["name"]: p["value"]} if "value" in p else {}
            vals.update({f["path"]: f["value"] for f in p.get("fields") or [] if "value" in f})
            lens = {f["path"]: int(f["length"]) for f in p.get("fields") or [] if "length" in f and "value" not in f}
            args.append(self.arg(q["typeName"], p["name"], vals, lens, inner_me, pre, f"x{i}"))
        call = f"({', '.join(args)})"
        val = int(self.c["value"] or 0) or int(self.c["context"].get("msg.value") or 0)
        opt = f"{{value: {val}}}" if val else ""
        need = bool({"CALLER", "ORIGIN"} & (self.own | ({"ORIGIN"} & self.ops))) or val > 0      # 보낸 사람이나 보낸 값이 필요한가
        direct = f"{name}.{fd['name']}{call};" if self.lib else f"{fd['name']}{call};"
        cd = {} if self.pub or self.lib else {i: q for i, q in enumerate(fd["parameters"]["parameters"]) if q.get("storageLocation") == "calldata"}      # 안에서는 만들 수 없는 calldata 인자: 바깥에서 받아 넘긴다
        inner = f"{fd['name']}({', '.join(f'y{i}' if i in cd else x for i, x in enumerate(args))});" if cd else direct
        gp, ga = ", ".join(f"{plain(text(q['typeName']))} calldata y{i}" for i, q in cd.items()), ", ".join(args[i] for i in cd)
        go = lambda ss: f"\n    function go({gp}) external{' payable' if val else ''} {{\n" + "".join(f"        {s}\n" for s in ss + [inner]) + "    }\n"
        n_in = self.named(inside, "this")
        hand = collections.Counter()
        out = self.outside(rest, me, hand) if rest else []
        info.update({"값": len(rows), "이름으로 넣은 값": len(inside), "값을 넣는 문장": len(n_in) + len(out)})
        info.update(hand)
        bases = [] if self.lib else [(T.by[cid]["name"], ", ".join(self.ctor(T.by[cid]))) for cid, _ in V._unprovided_ctors(T, d)]
        stub = "" if self.lib or base == "D0" or d["fullyImplemented"] else V._unimplemented_stubs(T, d, solc)
        stub = re.sub(r'\{ revert\("[^"]*"\); \}', "{}", stub)      # 부르지 않는 함수의 빈 몸
        head, ext, htext = f"pragma solidity {solc};\n\n", "", None
        cm = self.ctor_mocks(info) if way.endswith("c") else []
        if base == "D1":
            isa = "Test" if self.lib else "Test, " + ", ".join([name + next((f"({a})" for b, a in bases if b == name), "")] + [f"{b}({a})" for b, a in bases if b != name])
            body = spre + n_in
            if self.pub and not self.lib:
                body, inv = body + pre, f"this.{fd['name']}{opt}{call};"
            elif need or cd:
                ext, inv, body = go([] if cd else pre), f"this.go{opt}({ga});", body + (pre if cd else [])
            else:
                body, inv = body + pre, direct
            imports = src
        else:
            K = name if base == "D0" else "H"
            if etch:
                first = [f"{K} c = {K}(payable(address({hexaddr(int(self.ref['target'], 16))})));",      # 기준 실행과 같은 주소
                         f'vm.etch(address(c), vm.getDeployedCode("{self.rel.rsplit("/", 1)[-1] if base == "D0" else host.rsplit("/", 1)[-1]}:{K}"));']
            else:
                first = [f"{K} c = new {K}({', '.join(self.ctor(d)) if base == 'D0' else ''});"]
            fs, isa, imports = "", "Test", src
            if base == "D2":
                imports = src + f'import {{H}} from "{host}";\n'
                if n_in:
                    fs += "\n    function set() external {\n" + "".join(f"        {s}\n" for s in n_in) + "    }\n"
                    first.append("c.set();")
                if not self.pub:
                    fs += go([] if cd else pre)
                ct = f"    constructor() {' '.join(f'{b}({a})' for b, a in bases)} {{}}\n" if bases else ""
                htext = head + "@SRC@" + f"\ncontract H is {name} {{\n{ct}{fs}{chr(10) + stub if stub else ''}}}\n"
            self_go = base == "D2" and not self.pub
            body, inv = cm + first + out + ([] if self_go and not cd else pre), f"c.go{opt}({ga});" if self_go else f"c.{fd['name']}{opt}{call};"
        envs, mk = self.env(me), self.mocks(info)
        who = [f"{'hoax' if val else 'vm.prank'}({SENDER}{', ' + SENDER if 'ORIGIN' in self.ops else ''});"] if need else []
        std = hand["도구가 찾은 값"] > 0
        tx = head + f'import {{Test{", stdStorage, StdStorage" if std else ""}}} from "forge-std/Test.sol";\n' + imports + f"\ncontract PrepTest is {isa} {{\n"
        tx += ("    using stdStorage for StdStorage;\n" if std else "") + "".join(s + "\n" for s in sv) + ("\n" if std or sv else "")
        tx += "    function test_debug() public {\n" + "".join(f"        {s}\n" for s in body + envs + mk + who + [inv]) + "    }\n" + ext + ("\n" + stub if base == "D1" and stub else "") + "}\n"
        info.update({"환경을 맞추는 문장": len(envs) + len(who)})
        return {"test": tx, "host": htext, "info": dict(info), "patch": fd["visibility"] == "private"}
