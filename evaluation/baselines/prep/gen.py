# -*- coding: utf-8 -*-
"""준비 작업을 세려고 기존 도구의 파일을 만든다(정의 baselines/PREPARATION_DEFINITION.md 1 절). 케이스, 정규화한 소스의 AST 와 storage layout, 기준 실행의 기록에서만 만들고 난수·시각을 쓰지 않는다.
길(way) = 갈래 + 끝 글자. 갈래:
  D0   대상을 그대로 배포하고 값은 바깥에서 넣는다(읽는 함수가 있으면 stdstore, 없으면 자리를 계산해 vm.store)
  D1   시험 계약이 대상을 상속하고 시험 함수 안에서 이름으로 넣는다. 라이브러리 함수는 시험 계약에서 바로 부른다
  D2   대상을 상속한 계약 H 를 따로 쓰고 그 생성자의 본문에서 이름으로 넣는다(이름으로 못 넣는 private 은 D0 처럼 바깥에서)
  C0·C2  cast call 디버거(W2)의 같은 것(cast.py). 파일은 Solidity 하나(없을 수 있음)와 명령의 목록
끝 글자:
  k  생성자의 인자를 0 대신 0 이 아닌 작은 값으로 준다(0 을 거부하는 생성자가 많다). 생성자의 인자가 없으면 만들지 않는다
  c  k 이고, 생성자가 부르는 외부 계약의 응답을 배포하기 전에 정한다. 시험 계약이 상속하는 D1 에는 없다(생성자가 시험보다 먼저 돈다)
  e  생성자를 돌리지 않고 실행 코드만 놓는다(값은 따로 부르는 set() 에서 넣는다)
  s  D2·C2 에서 값을 생성자 대신 따로 부르는 set() 에서 넣는다. 문장이 하나 많으므로 생성자의 길이 안 될 때만 해 본다
만들 수 없으면 Cannot(까닭). 실제로 되는지는 run.py 가 컴파일하고 실행해서 정한다."""
import collections, copy, re
from values import B, E, V, SP, SENDER, Cannot, Cells, Target, hexaddr, is_bytesn, is_contract, key_type, plain, tag, text, walk, zero      # noqa: F401
WAYS = ("D0", "D0k", "D0c", "D0e", "D1", "D1k", "D2", "D2k", "D2c", "D2e")
LATE = ("D2s", "D2ks", "D2cs")                          # 생성자의 본문으로는 안 될 때만
ENV = (({"TIMESTAMP"}, "vm.warp(%s);", "block.timestamp"), ({"NUMBER", "BLOCKHASH"}, "vm.roll(%s);", "block.number"), ({"CHAINID"}, "vm.chainId(%s);", "block.chainid"),
       ({"COINBASE"}, "vm.coinbase(address(%s));", "block.coinbase"), ({"BASEFEE"}, "vm.fee(%s);", "block.basefee"), ({"PREVRANDAO", "DIFFICULTY"}, "vm.prevrandao(bytes32(uint256(%s)));", "block.prevrandao"))
strip = lambda e: strip(e["arguments"][0]) if e["nodeType"] == "FunctionCall" and e.get("kind") == "typeConversion" else e["components"][0] if e["nodeType"] == "TupleExpression" and len(e["components"]) == 1 else e


def abi(t):
    """값 형식의 ABI 이름."""
    return "address" if t.startswith("address") or is_contract(t) else "uint8" if t.startswith("enum ") else t


def how(q, fn, getter):
    """값마다 넣은 법 {경로: 이름 | 도구가 찾음 | 자리를 적음 | 이름(같은 칸에 합침)}."""
    own, rest = {r["path"] for r in q["own"]}, {r["path"]: r for r in q["rest"]}
    return {**{r["path"]: "이름" for r in q["inside"]}, **{p: "자리를 적음" if p in own else "도구가 찾음" if getter and r["st"] and not any(o["st"]["slot"] == r["st"]["slot"] for o in q["own"]) else "이웃과 합침" for p, r in rest.items()}}


class Fn(Cells):
    """함수 하나. ref = {opcodes, exec_env, mocks: {주소: {selector: [word …]}}} (기준 실행에서)."""
    def __init__(self, T, case, ref):
        case = copy.deepcopy(case)
        super().__init__(T, case)
        self.note, self.items = False, []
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
        self.tag_inputs()

    # ── 입력 ──
    def tag_inputs(self):
        """케이스의 정수마다 어느 입력인지 표지를 달고(self.ints: 입력 → 형식), 경로의 열쇠가 어느 입력의 값인지 정한다(self.links: 경로 → [입력|None …]).
        열쇠의 식(케이스의 slot 글)이 파라미터의 이름이나 다른 칸의 글과 똑같고 값도 같을 때만 잇는다. 식으로 계산되는 열쇠(예: id + 1)는 self.calc 에 적기만 한다."""
        c, self.ints, self.links, self.calc, ex = self.c, collections.OrderedDict(), {}, set(), {}

        def put(d, cell, t, names):
            v = d.get("value")
            cell = getattr(v, "cell", None) or cell    # 입력을 바꾼 케이스에서는 처음의 이름을 지킨다(경로의 열쇠가 바뀌어도)
            if isinstance(v, int) and type(v) is not bool and re.fullmatch(r"u?int\d*", t or ""):
                d["value"] = tag(v, cell)
                self.ints.setdefault(cell, t)
                for n in names:
                    ex.setdefault(n, (cell, v))
        rootless = lambda p: p in [x["name"] for x in c["params"]]
        for p, q in zip(c["params"], self.fd["parameters"]["parameters"]):
            put(p, ("p", p["name"]), p["type"], [p["name"]])
            for f in p.get("fields") or []:
                try:
                    tn = q["typeName"]
                    for k, x in V._path_segments(f["path"])[1:]:
                        tn = self.T.step(tn, x if k == "mem" else None)
                    put(f, ("p", f["path"]), text(tn), [f["path"], f.get("slot")])
                except Cannot:
                    pass
        for s in c["state"]:
            nm = V._path_segments(s["path"])[0][1]
            if nm in self.vars:
                try:
                    tn = self.vars[nm]["typeName"]
                    for k, x in V._path_segments(s["path"])[1:]:
                        tn = self.T.step(tn, x if k == "mem" else None)
                    put(s, ("s", s["path"]), text(tn), [] if rootless(s["path"]) else [s.get("slot"), s["path"]])
                except Cannot:
                    pass
        for k, v in c["context"].items():
            if k == "address(this).balance":
                c["context"][k] = tag(int(v), ("ctx", k))
                self.ints.setdefault(("ctx", k), "uint256")
        for _, _, k in ENV:
            if k in c["context"]:
                self.ints.setdefault(("ctx", k), "uint256")
        if int(c["value"] or 0) or "msg.value" in c["context"]:
            self.ints.setdefault(("ctx", "msg.value"), "uint256")
        for x in [*c["state"], *(f for p in c["params"] for f in p.get("fields") or [])]:
            a, b = V._path_segments(x["path"]), V._path_segments(x.get("slot") or "")
            L = []
            for (k, v), (k2, e) in zip(a, b if len(a) == len(b) else a):
                if k != "idx":
                    continue
                e = " ".join(str(e).split())
                hit = ex.get(e)
                L.append(hit[0] if len(a) == len(b) and hit and str(hit[1]) == v else None)
                if L[-1] is None and re.fullmatch(r"-?\d+", v) and any(re.search(rf"(?<![\w.]){re.escape(n)}(?![\w])", e) for n in ex if n):
                    self.calc.add(x["path"])
            self.links[x["path"]] = L

    def inputs(self):
        """바꿔 볼 입력 [(입력, 갈래)]: 정수(열쇠로 쓰임 / 안 쓰임)와 주소(별칭 하나가 입력 하나)."""
        keyed = {k for L in self.links.values() for k in L}
        return [(c, "정수, 열쇠로도 쓰임" if c in keyed else "정수") for c in self.ints] + [(("addr", a), "주소") for a in self.alias.values()]

    def cells_of(self, cell):
        """우리 도구에서 고칠 칸의 수: 정수는 하나, 주소는 그 주소를 값으로 가진 칸."""
        if cell[0] != "addr":
            return 1
        same = lambda v: isinstance(v, str) and v in self.c["addresses"] and self.num(v) == self.num(cell[1])
        return sum(same(x.get("value")) for x in [*self.c["state"], *self.c["params"], *(f for p in self.c["params"] for f in p.get("fields") or []), *self.c["externals"]]) + (self.num(cell[1]) == self.snd and self.needs_sender())

    def needs_sender(self):
        return bool({"CALLER", "ORIGIN"} & self.ops)

    def vary(self, cell):
        """입력 하나를 바꾼 (케이스, 기준) → 새 Fn. 정수는 1 크게(그 형식의 최댓값이면 1 작게), 주소는 쓰지 않는 다른 주소로. 그 입력을 열쇠로 쓰는 경로도 함께 바꾼다."""
        c, ref = copy.deepcopy(self.c), copy.deepcopy(self.ref)
        if cell[0] == "addr":
            old = self.num(cell[1])
            new = old ^ 0x700000 if old < 1 << 159 else old - 1
            for x in c["addresses"].values():
                if x["hex"] != "deployed" and int(x["hex"], 16) == old:
                    x["hex"] = f"0x{new:040x}"
            go = lambda a: f"0x{new:040x}" if int(a, 16) == old else a
            cdk = lambda k: k.replace(f"{old:064x}", f"{new:064x}") if k.startswith("cd:") else k      # (B-2026-12-15-302) 인자에 든 주소도 따라 바꿈
            ref["mocks"] = {go(a): {cdk(k): [new if w == old and w > 0xffff else w for w in ws] for k, ws in st.items()} for a, st in ref["mocks"].items()}
            ref["sized"] = {go(a) for a in ref["sized"]}
            g = Fn(self.T, c, ref)
            g.drop = {(x[0], new, x[2].replace(f"{old:064x}", f"{new:064x}")) if x[0] == "mock" and x[1] == old else x for x in self.drop}
            return g
        t = self.ints[cell]
        top = (1 << (int(re.sub(r"\D", "", t) or 256) - t.startswith("int"))) - 1
        move = lambda v: v + 1 if v < top else v - 1
        if cell[0] == "ctx":
            k = cell[1]
            if k == "msg.value":
                c["value"] = move(int(c["value"] or 0) or int(c["context"].get(k) or 0))
            if k in c["context"]:
                c["context"][k] = move(int(c["context"][k]))
            if k in ref["exec_env"]:
                ref["exec_env"][k] = move(int(ref["exec_env"][k]))
            g = Fn(self.T, c, ref)
            g.drop = set(self.drop)
            return g
        went = {}                                       # 열쇠가 바뀐 경로
        for x in [*c["state"], *c["params"], *(f for p in c["params"] for f in p.get("fields") or [])]:
            v = x.get("value")
            if getattr(v, "cell", None) == cell:
                x["value"] = tag(move(int(v)), cell)
            L = self.links.get(x.get("path")) or []
            if cell in L:
                it, old = iter(L), x["path"]
                x["path"] = "".join(y if k == "name" else "." + y if k == "mem" else f"[{move(int(y)) if next(it) == cell else y}]" for k, y in V._path_segments(old))
                went[old] = x["path"]
        g = Fn(self.T, c, ref)
        g.drop = {("v", went.get(x[1], x[1])) if x[0] == "v" else x for x in self.drop}
        return g

    def rows(self):
        out = []
        for s in self.c["state"]:
            if "immutable" in s:
                continue
            nm = V._path_segments(s["path"])[0][1]
            if nm not in self.vars:
                raise Cannot("상태변수를 못 찾음")
            v = self.vars[nm]
            r = self.row(s["path"], v["typeName"], s.get("value"), int(s["length"]) if "length" in s and "value" not in s else None, s.get("storage"), nm, v["visibility"], self.links.get(s["path"], ()))
            if self.needed(r) and ("v", r["path"]) not in self.drop and r["path"] not in [x["path"] for x in out]:      # 같은 칸이 케이스에 두 줄이면(다른 이름) 한 번만
                out.append(r)
        return out

    # ── 바깥에서 넣기 ──
    def getter(self, r):
        """값을 그대로 돌려주는 바깥 함수 → (sig, [(열쇠 형식, 열쇠 글)], struct 안의 몇 번째인가). 없으면 None."""
        if r["len"] is not None:
            return None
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
            n = len(self.raw(r["v"]))
            if n > 31:
                raise Cannot("31 바이트를 넘는 문자열을 저장 자리에 손으로 채워야 함")
            return f"(uint256(bytes32({v})) | {2 * n})"
        if t.startswith("address") or is_contract(t):
            return f"uint256(uint160(address({v})))"
        if t == "bool":
            return "1"
        if t.startswith("enum "):
            return f"uint256(uint8({v}))"
        if t.startswith("int"):
            return f"uint256(uint{t[3:] or 256}({t}({v})))"
        return f"uint256(uint{8 * int(t[5:])}({v}))" if is_bytesn(t) else v

    @staticmethod
    def raw(v):
        """string·bytes 의 값 → 바이트."""
        return bytes.fromhex(v[2:]) if str(v).startswith("0x") else v.encode()

    def slot_of(self, r):
        if not r["st"]:
            raise Cannot("저장 자리를 풀지 못함")
        return r["st"]["slot"]

    def by_hand(self, rows, inside, getter=True):
        """자리를 손으로 적어야 하는 slot 의 모음. inside = 이름으로 넣을 수 있는 값. slot 을 통째로 쓰므로 같은 slot 을 나눠 쓰는 다른 값도 함께 적어야 한다."""
        return {self.slot_of(r) for r in rows if r not in inside and not (getter and self.getter(r))}

    def outside(self, rows, me, hand, own):
        """한 값 또는 한 slot 에 한 문장. own = 이름으로도 stdstore 로도 못 넣는 값(자리를 계산한 값으로 셀 것). hand 에 도구가 찾은 것과 손으로 계산한 것을 센다."""
        out, slots, mine = [], collections.OrderedDict(), {self.slot_of(r) for r in own}
        for r in rows:
            if r["st"] and r["st"]["slot"] in mine:
                slots.setdefault(r["st"]["slot"], []).append(r)
                continue
            g = self.getter(r)
            sig, keys, dep = g
            s = "stdstore" + (".enable_packed_slots()" if int((r["st"] or {}).get("bytes", 0)) < 32 else "") + f'.target(address({me})).sig("{sig}")'
            for t, k in keys:
                x = self.key(k, t, me)
                s += f".with_key({x if t.startswith('address') else f'address({x})' if is_contract(t) else f'uint256({x})' if t.startswith('uint') else f'uint256(int256({x}))' if t.startswith('int') else f'uint256(uint8({x}))' if t.startswith('enum ') else f'bytes32({x})'})"
            t, v = r["t"], self.lit(r["v"], r["t"], me)
            w = v if t == "bool" else f"address({v})" if t.startswith("address") or is_contract(t) else f"int256({v})" if t.startswith("int") else f"bytes32({v})" if is_bytesn(t) else f"uint256({self.as_uint(r, me)})" if t not in ("string", "bytes") else None
            if w is None:
                raise Cannot("문자열은 stdstore 로 넣을 수 없음")
            out += self.when([("v", r["path"])], [s + (f".depth({dep})" if dep is not None else "") + f".checked_write({w});"])
            hand["도구가 찾은 값"] += 1
        for g in slots.values():
            e, nh, add = self.slot_expr(g[0], me)
            off = lambda r: 8 * int(r["st"].get("offset") or 0)
            ps = [f"({self.as_uint(r, me)} << {off(r)})" if off(r) else self.as_uint(r, me) for r in g]
            if self.guard:
                ps = [f"({c} ? uint256({p}) : 0)" if (c := self.on([("v", r["path"])])) else p for p, r in zip(ps, g)]
            hand.update({"자리를 계산한 값": sum(r in own for r in g), "해시": nh, "자리 더하기": add, "나눠 쓰는 값의 합치기": sum(off(r) > 0 for r in g)})
            out += self.when([("v", r["path"]) for r in g], [f"vm.store(address({me}), {e}, bytes32(uint256({' | '.join(ps)})));"])
        return out

    # ── 환경, 외부 계약, 인자, 생성자 ──
    def env(self, me):
        x = self.ref["exec_env"]
        out = []
        for op, f, k in ENV:
            if op & self.ops and ("env", k) not in self.drop:
                self.items.append(("env", k))
                out += self.when([("env", k)], [f % (self.name(("ctx", k)) or int(x[k]))])
        k = "address(this).balance"
        if self.c["context"].get(k) and ("env", k) not in self.drop:
            self.items.append(("env", k))
            out += self.when([("env", k)], [f"vm.deal(address({me}), {self.lit(self.c['context'][k], 'uint256', me)});"])
        return out

    def answers(self, info):
        """실제로 불린 (주소, selector)마다 정해 줄 응답. 값은 기준 실행의 대역이 돌려준 것이다. → [{to 주소의 수, sel, sol selector 의 식, words, kinds}] 와 코드만 놓는 주소."""
        out, bare = [], []
        for a, st in sorted(self.ref["mocks"].items()):
            h = int(a, 16)
            if not st and "EXTCODESIZE" in self.ops and a in self.ref["sized"] and ("mock", h, "") not in self.drop:      # 부르지 않았지만 코드가 있는지 보는 주소
                bare.append(h)
                info["코드만 놓는 주소"] += 1
                self.items.append(("mock", h, ""))
            for sel, words in sorted(st.items()):
                key, cd = sel, None
                if sel.startswith("cd:"):                       # (B-2026-12-15-302) 인자까지 정한 응답
                    cd = sel[3:]
                    sel = cd[:10]
                if ("mock", h, key) in self.drop:
                    continue
                self.items.append(("mock", h, key))
                argv = self.cd_args(cd) if cd else None
                info["인자로 가른 응답"] += bool(cd)
                fs = self.T.sel.get(sel)
                if not fs and sel in self.T.low:
                    w = list(words) or [1]
                    out.append({"to": h, "sel": sel, "sol": self.T.low[sel], "words": w, "dyn": False, "key": key, "cd": cd, "argv": argv})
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
                dyn = any(k[0] == "dyn" for k in kinds)
                if dyn:
                    w = words or []
                    if not w:
                        raise Cannot("동적 반환의 값이 기록에 없음")
                else:
                    n = sum(k[1] for k in kinds)
                    w = (list(words) + [1] * n)[:n]
                uniq = own["name"] in seen and own["contractKind"] != "library" and f["nodeType"] == "FunctionDefinition" and sum(n.get("name") == f["name"] for n in own["nodes"]) == 1
                out.append({"to": h, "sel": sel, "sol": f"{own['name']}.{f['name']}.selector" if uniq else f"bytes4(0x{f['functionSelector']})", "words": w, "dyn": dyn,
                            "key": key, "cd": cd, "argv": argv})
                info.update({"외부 함수": 1, "정한 반환값": sum(k[1] if k[0] == "static" else 1 for k in kinds)})
        info["외부 계약"] = len({x["to"] for x in out})
        return out, bare

    def cd_args(self, cd):
        """(B-2026-12-15-302) calldata 열쇠 → 그 행의 인자 [(값, abi 형식)]. 행은 case_v2.ext_rows 로 읽고 calldata 는 ext_calldata 로 같은 규칙으로 만든다(읽는 곳 하나)."""
        if not hasattr(self, "_cd"):
            self._cd = {}
            for r in V.ext_rows(self.c):
                if r["form"] == "calldata" and r["has_value"]:
                    try:
                        self._cd.setdefault(V.ext_calldata(r, self.c, self.ref["target"], None), r)
                    except V.Stage as e:
                        raise Cannot("외부 반환 행의 calldata 를 만들 수 없음: " + str(e.args[:2]))
        r = self._cd.get(cd)
        if r is None:
            raise Cannot("인자까지 정한 응답의 행이 케이스에 없음")
        return [(a["value"], a["type"]) for a in r["args"]]

    def mocks(self, info, me="c"):
        """응답마다 vm.mockCall 한 문장. 인자까지 정한 응답은 abi.encodeWithSelector 에 인자를 넣는다(forge 는 더 구체적인 calldata 를 먼저 고른다, B-2026-12-15-302 1)."""
        ans, bare = self.answers(info)
        out = [y for h in bare for y in self.when([("mock", h, "")], [f'vm.etch({self.at(h)}, hex"00");'])]
        for x in ans:
            data = f"abi.encode({', '.join(self.word(w) for w in x['words'])})" if x["words"] else '""'
            args = "".join(", " + (self.lit(v, t, me) or zero(t)) for v, t in x["argv"] or [])
            out += self.when([("mock", x["to"], x["key"])], [f"vm.mockCall({self.at(x['to'])}, abi.encodeWithSelector({x['sol']}{args}), {data});"])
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

    def ctor_answers(self, info):
        """생성자들이 부르는 외부 함수마다 응답을 정하는 문장. 응답이 케이스의 변수(immutable 포함)로 들어가면 케이스의 값을, 아니면 0 이 아닌 작은 값을 돌려준다."""
        T, val, out, made = self.T, {}, [], set()         # val = 인자·지역변수·상태변수의 선언 번호 → 그 값을 적은 글
        want = {(s["immutable"].get("name") if "immutable" in s else s["path"]): s.get("value") for s in self.c["state"]}
        un = {cid for cid, _ in V._unprovided_ctors(T, self.d)}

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
                    to = to if to.startswith("address") or to == SENDER or to in self.mark.values() else f"address({to})"
                    k = (to, h["functionSelector"], tuple(ws))
                    if k not in made:
                        made.add(k)
                        out.append({"to": to, "sel": "0x" + h["functionSelector"], "ws": ws, "ts": [text(r) for r in rs]})
                        info.update({"생성자를 위한 외부 함수": 1, "생성자를 위한 반환값": len(ws)})
        if not out:
            raise Cannot("생성자가 외부 계약을 부르지 않음")
        return out

    def ctor_mocks(self, info):
        return [f"vm.mockCall({x['to']}, abi.encodeWithSelector(bytes4({x['sel']})), " + (f"abi.encode({', '.join(x['ws'])})" if x["ws"] else '""') + ");" for x in self.ctor_answers(info)]

    @staticmethod
    def one(t, i):
        """0 이 아닌 작은 값(끝의 k)."""
        a = f"address(0x{0x2001 + i:x})"
        return "1" if re.fullmatch(r"u?int\d*", t) else a if t == "address" else f"payable({a})" if t == "address payable" else f"{plain(t)}(payable({a}))" if is_contract(t) else '"a"' if t == "string" else "true" if t == "bool" else None

    # ── 파일 한 벌 ──
    def sources(self, way, solc, info):
        """두 도구가 함께 쓰는 것: 어떤 값을 어디서 넣는가, 인자, 상속한 계약의 글."""
        T, fd, d, x = self.T, self.fd, self.d, collections.Counter()
        base, end = way[1], way[2:].rstrip("s")
        inside_ctor, self.ones = not (end == "e" or way.endswith("s")), end in ("k", "c")
        self.used, self.items = set(), []               # items = 뺄 수 있는 것(차례대로)
        if end == "k" and not any(p for c in self.lin for f in [V._ctor_of(T, c["id"])] if f for p in f["parameters"]["parameters"]):
            raise Cannot("생성자의 인자가 없음")
        abstract = d.get("abstract") or not d["fullyImplemented"]
        if d["contractKind"] == "interface":
            raise Cannot("interface")
        if base == "0" and (self.lib or not self.pub):
            raise Cannot("바깥에서 부를 수 없는 함수")
        if base == "0" and abstract:
            raise Cannot("추상 계약은 배포할 수 없음")
        if end == "e" and any("immutable" in s for s in self.c["state"]):
            raise Cannot("실행 코드만 놓으면 immutable 이 비어 있음")
        rows = [] if self.lib else self.rows()
        named = [r for r in rows if base != "0" and r["vis"] != "private"]
        hand = self.by_hand(rows, named, getter=way[0] == "D")
        inside = [r for r in named if not (r["st"] and r["st"]["slot"] in hand)]      # 자리를 통째로 쓰는 slot 을 나눠 쓰는 값은 바깥에서 함께 적는다
        rest = [r for r in rows if r not in inside]
        own = [r for r in rest if r not in named and r["st"] and r["st"]["slot"] in hand and not (way[0] == "D" and self.getter(r))]
        if base == "1" and rest:
            raise Cannot("private 변수(시험 계약이 상속하면 저장 자리가 밀리고 stdstore 가 자신과 섞임)")
        if base == "2" and not self.lib and not inside and self.pub and not abstract:
            raise Cannot("이름으로 넣을 값이 없어 대상을 그대로 배포하는 길과 같음")
        sv, spre, pre = [], [], []

        def sref(i, p, q):
            """storage 참조 인자 → 라이브러리를 부르는 계약의 상태변수에 케이스의 필드를 이름으로 넣고 그것을 넘긴다."""
            if not self.lib:
                raise Cannot("계약 함수의 storage 참조 인자")
            n = f"s{i}"
            sv.append(f"    {plain(text(q['typeName']))} internal {n};")
            rs = [self.row(f["path"], q["typeName"], f.get("value"), int(f["length"]) if "length" in f and "value" not in f else None, None, n, "internal", self.links.get(f["path"], ())) for f in p.get("fields") or []]
            rs = [r for r in rs if self.needed(r) and ("v", r["path"]) not in self.drop]
            ss = self.named(rs, "this")
            self.items += [("v", r["path"]) for r in rs]
            spre.extend(ss)
            info.update({"값": len(rs), "이름으로 넣은 값": len(rs), "값을 넣는 문장": len(ss)})
            return n
        me = "this" if base == "1" or not self.pub else "c"
        args = []
        for i, (p, q) in enumerate(zip(self.c["params"], fd["parameters"]["parameters"])):
            if q.get("storageLocation") == "storage" or q["typeName"]["nodeType"] == "Mapping":
                args.append(sref(i, p, q))
                continue
            args.append(self.arg(q["typeName"], p["name"], *self.given(p), me, pre, f"x{i}"))
        self.items += [("v", r["path"]) for r in own] + [("v", r["path"]) for r in rows if r not in own]      # 손으로 계산하는 값 먼저, 그 안에서는 케이스에 적힌 차례
        x = dict(base=base, end=end, inside=inside, rest=rest, own=own, sv=sv, spre=spre, pre=pre, args=args, me=me)
        x["val"] = int(self.c["value"] or 0) or int(self.c["context"].get("msg.value") or 0)
        x["valx"] = self.name(("ctx", "msg.value")) or str(x["val"])
        x["need"] = bool({"CALLER", "ORIGIN"} & (self.own | ({"ORIGIN"} & self.ops))) or x["val"] > 0      # 보낸 사람이나 보낸 값이 필요한가
        x["who"] = x["need"] and ("who",) not in self.drop
        x["cd"] = cd = {} if self.pub else {i: q for i, q in enumerate(fd["parameters"]["parameters"]) if q.get("storageLocation") == "calldata"}      # 안에서는 만들 수 없는 calldata 인자: 바깥에서 받아 넘긴다
        f = f"{d['name']}.{fd['name']}" if self.lib else fd["name"]
        x["call"] = f"({', '.join(args)})"
        x["direct"] = f"{f}{x['call']}"
        x["inner"] = f"{f}({', '.join(f'y{i}' if i in cd else a for i, a in enumerate(args))})" if cd else x["direct"]
        gp = ", ".join(f"{plain(text(q['typeName']))} calldata y{i}" for i, q in cd.items())
        x["go"] = lambda ss: f"\n    function go({gp}) external{' payable' if x['val'] else ''} {{\n" + "".join(f"        {s}\n" for s in ss + [self.noted(x["inner"])]) + "    }\n"
        x["n_in"] = self.named(inside, "this")
        info.update({"값": len(rows), "이름으로 넣은 값": len(inside), "값을 넣는 문장": len(x["n_in"])})
        x["bases"] = [] if self.lib else [(T.by[cid]["name"], ", ".join(self.ctor(T.by[cid]))) for cid, _ in V._unprovided_ctors(T, d)]
        stub = "" if self.lib or base == "0" or d["fullyImplemented"] else V._unimplemented_stubs(T, d, solc)
        x["stub"] = re.sub(r'\{ revert\("[^"]*"\); \}', "{}", stub)      # 부르지 않는 함수의 빈 몸
        x["head"] = f"pragma solidity {solc};\n\n"
        if base == "2":                                 # 상속한 계약
            put = spre + x["n_in"]
            cs = " ".join(f"{b}({a})" for b, a in x["bases"])
            ct = "" if not (cs or put and inside_ctor) else f"    constructor() {cs + ' ' if cs else ''}{{" + ("\n" + "".join(f"        {s}\n" for s in put) + "    }\n" if put and inside_ctor else "}\n")
            fs = "" if inside_ctor or not put else "\n    function set() external {\n" + "".join(f"        {s}\n" for s in put) + "    }\n"
            x["set"] = bool(fs)
            fs += "" if self.pub and not self.lib else x["go"]([] if cd else pre)
            x["host"] = "\ncontract H" + ("" if self.lib else f" is {d['name']}") + " {\n" + "".join(s + "\n" for s in sv) + ct + fs + ("\n" + x["stub"] if x["stub"] else "") + "}\n"
            if way.endswith("s") and not put:
                raise Cannot("이름으로 넣을 값이 없음")
        return x

    def noted(self, call):
        """대상을 부르는 문장. 확인용 사본에서는 반환을 적는다."""
        rs = self.fd["returnParameters"]["parameters"]
        ok = self.note and rs and not any(r.get("storageLocation") == "storage" or "Mapping" in str([z["nodeType"] for z in walk(r["typeName"])]) for r in rs)
        return f"Prep.note(abi.encode({call}));" if ok else call + ";"

    @staticmethod
    def given(p):
        """케이스의 파라미터 → (경로마다 값, 경로마다 길이)."""
        vals = {p["name"]: p["value"]} if "value" in p else {}
        vals.update({f["path"]: f["value"] for f in p.get("fields") or [] if "value" in f})
        return vals, {f["path"]: int(f["length"]) for f in p.get("fields") or [] if "length" in f and "value" not in f}

    def value_of(self, cell):
        """입력의 지금 값."""
        if cell[0] == "addr":
            return self.num(cell[1])
        if cell[0] == "ctx":
            k = cell[1]
            return int(self.c["value"] or 0) or int(self.c["context"].get(k) or 0) if k == "msg.value" else int(self.c["context"][k] if k not in self.ref["exec_env"] else self.ref["exec_env"][k])
        return next(int(x["value"]) for x in [*self.c["state"], *self.c["params"], *(f for p in self.c["params"] for f in p.get("fields") or [])] if getattr(x.get("value"), "cell", None) == cell)

    def consts(self, tx):
        """글에 나오는, 변수로 뺀 입력의 선언(파일 맨 위의 constant)."""
        out = []
        for cell, n in self.mark.items():
            if re.search(rf"\b{n}\b", tx):
                h = self.value_of(cell)
                out.append(f"address constant {n} = {'' if h == int(SENDER, 16) else 'address('}{hexaddr(h)}{'' if h == int(SENDER, 16) else ')'};" if cell[0] == "addr" else f"{self.ints[cell]} constant {n} = {h};")
        return out

    def build(self, way, solc, src, host):
        """W1 의 파일 한 벌 → {"test": 글, "host": 글|None, "info": 셈, "patch": private 을 열어야 하는가, "seen": 반환을 보는 식의 글}. src = 대상 파일의 import 글, host = H 파일의 자리."""
        fd, name, info = self.fd, self.d["name"], collections.Counter()
        if self.lib and way[:2] != "D1":
            raise Cannot("라이브러리는 시험 계약에서 바로 부름(D1)")
        q = self.sources(way, solc, info)
        base, pre, cd, val, me = q["base"], q["pre"], q["cd"], q["val"], "this" if q["base"] == "1" else "c"
        opt = f"{{value: {q['valx']}}}" if val else ""
        ga = ", ".join(q["args"][i] for i in cd)
        hand = collections.Counter()
        out = self.outside(q["rest"], me, hand, q["own"]) if q["rest"] else []
        info.update({"값을 넣는 문장": len(out)})
        info.update(hand)
        cm = self.ctor_mocks(info) if q["end"] == "c" else []
        ext, htext, imports, stub = "", None, src, ""
        if base == "1":
            isa = "Test" if self.lib else "Test, " + ", ".join([name + next((f"({a})" for b, a in q["bases"] if b == name), "")] + [f"{b}({a})" for b, a in q["bases"] if b != name])
            body, stub = q["spre"] + q["n_in"], q["stub"]
            if self.pub and not self.lib:
                body, inv = body + pre, self.noted(f"this.{fd['name']}{opt}{q['call']}")
            elif q["need"] or cd:
                ext, inv, body = q["go"]([] if cd else pre), f"this.go{opt}({ga});", body + (pre if cd else [])
            else:
                body, inv = body + pre, self.noted(q["direct"])
        else:
            K = name if base == "0" else "H"
            if q["end"] == "e":
                h = hexaddr(int(self.ref["target"], 16))      # 기준 실행과 같은 주소
                first = [f"{K} c = {K}(payable(address({h})));", f'vm.etch(address(c), vm.getDeployedCode("{self.rel.rsplit("/", 1)[-1] if base == "0" else host.rsplit("/", 1)[-1]}:{K}"));'] + (["vm.allowCheatcodes(address(c));"] if self.note else [])
            else:
                first = [f"{K} c = new {K}({', '.join(self.ctor(self.d)) if base == '0' else ''});"]
            isa = "Test"
            if base == "2":
                htext = q["head"] + "@SRC@" + "@CONST@" + q["host"]
                if q["set"]:
                    first.append("c.set();")
            self_go = base == "2" and not self.pub
            body, inv = cm + first + out + ([] if self_go and not cd else pre), f"c.go{opt}({ga});" if self_go else self.noted(f"c.{fd['name']}{opt}{q['call']}")
        if q["who"]:
            self.items.append(("who",))
        envs, mk = self.env(me), self.mocks(info, me)
        s0 = self.at(self.snd)
        who = self.when([("who",)], [f"{'hoax' if val else 'vm.prank'}({s0}{', ' + s0 if 'ORIGIN' in self.ops else ''});"]) if q["who"] else []
        std = hand["도구가 찾은 값"] > 0
        tx = f"\ncontract PrepTest is {isa} {{\n"
        tx += ("    using stdStorage for StdStorage;\n" if std else "") + "".join(s + "\n" for s in q["sv"]) * (base == "1") + ("\n" if std or q["sv"] and base == "1" else "")
        tx += "    function test_debug() public {\n" + "".join(f"        {s}\n" for s in body + envs + mk + who + [inv]) + "    }\n" + ext + ("\n" + stub if stub else "") + "}\n"
        hc = self.consts(htext) if htext else []
        tc = [x for x in self.consts(tx) if x not in hc]
        if htext:
            htext = htext.replace("@CONST@", "".join("\n" * (i == 0) + x + "\n" for i, x in enumerate(hc)))
            also = [x.split()[2] for x in hc if re.search(rf"\b{x.split()[2]}\b", tx)]
            imports += f'import {{{", ".join(["H"] + also)}}} from "{host}";\n'
        if self.note:                                   # 확인용 사본
            imports = 'import {Prep} from "../src/prep/Prep.sol";\n' + imports
            htext = htext and htext.replace("@SRC@", 'import {Prep} from "./Prep.sol";\n@SRC@')
        tx = q["head"] + f'import {{Test{", stdStorage, StdStorage" if std else ""}}} from "forge-std/Test.sol";\n' + imports + "".join("\n" * (i == 0) + x + "\n" for i, x in enumerate(tc)) + tx
        info.update({"환경을 맞추는 문장": len(envs) + len(who), "변수로 뺀 선언": len(hc) + len(tc)})
        return {"test": tx, "host": htext, "info": {k: v for k, v in info.items() if v}, "patch": fd["visibility"] == "private", "how": how(q, self, getter=True)}
