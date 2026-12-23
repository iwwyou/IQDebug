# -*- coding: utf-8 -*-
"""cast call 디버거(W2)의 준비: Solidity 파일 하나(상속한 계약 H 와 가짜 계약 M…, 없을 수 있음)와 명령의 목록(sh). 정의 baselines/PREPARATION_DEFINITION.md 1 절.
길: C0·C2(gen.py 머리), 끝 글자 k·c·e·s 도 같다. 첫 줄이 노드 켜기, 끝 줄이 디버거를 여는 호출이다. 명령의 수 = cast·forge·anvil 을 부르는 수(안에 든 것도 센다).
- 이름으로 못 넣는 값: `--override-state-diff`. 해시는 `cast index`·`cast keccak` 로 얻는다. "옮겨 적은 값" = 자리와 값을 그대로 적은 것, "손으로 더하거나 합친 값" = struct 안의 자리나 배열의 원소만큼 더하거나 한 칸을 나눠 쓰는 값을 합친 것.
- 외부 계약: 반환값이 없으면 한 바이트 코드, 있으면 가짜 계약의 코드를 `--override-code` 로. 생성자가 부르는 것은 배포 전에 `anvil_setCode` 로.
- 배포 주소는 보내는 계정과 몇 번째 배포인지로 정해진다."""
import collections, re, shlex
from gen import V, SP, SENDER, Cannot, abi, how, hexaddr, is_bytesn, is_contract, key_type, plain, text, zero
WAYS, LATE = ("C0", "C0k", "C0c", "C0e", "C2", "C2k", "C2c", "C2e"), ("C2s", "C2ks", "C2cs")
W256 = 1 << 256


def created(sender, nonce):
    """계정 sender 의 nonce 째 배포의 주소(nonce < 128)."""
    b = b"\xd6\x94" + sender.to_bytes(20, "big") + (b"\x80" if nonce == 0 else bytes([nonce]))
    return int.from_bytes(SP.keccak256(b)[12:], "big")


def q(s):
    """sh 의 큰따옴표 안에 넣을 글. $이름 은 살린다(문자열 값의 $ 는 부르는 쪽이 막는다)."""
    return f'"{s}"' if re.search(r"[\s()\[\],;&|<>*?#~'{}!]", s) or s == "" else s


class Cast:
    def __init__(self, fn):
        self.f, self.T, self.me, self.over = fn, fn.T, None, {}      # over = 명령줄에서 덮는 자리 {slot: 값}

    # ── 값 ──
    def hx(self, h):
        n = self.f.name(("addr", self.f.alias.get(h)))
        return f"${n}" if n else "0x" + hexaddr(h)[2:].rjust(40, "0")

    def val(self, v, t):
        """값 → cast 의 인자 글(0 도 적는다)."""
        f = self.f
        if v is None:
            v = {"bool": False, "string": "", "bytes": "0x"}.get(t, "0x0" if t.startswith("address") or is_contract(t) else "0x" + "0" * 2 * int(t[5:]) if is_bytesn(t) else 0)
        if t.startswith("address") or is_contract(t):
            h = f.num(v)
            return self.hx(self.me if h is None else h)
        if t == "bool":
            return "true" if v in (True, 1, "true") else "false"
        if t == "string":
            return re.sub(r'(["\\$`])', r"\\\1", v)
        if t == "bytes":
            return "0x" + f.raw(v).hex()
        if t.startswith("enum "):
            m = [x["name"] for x in self.T.enum[t[5:]]["members"]]
            return str(m.index(v.split(".")[-1]) if isinstance(v, str) and not v.isdigit() else int(v))
        if is_bytesn(t):
            return "0x%0*x" % (2 * int(t[5:]), self.enc(v, t) >> (256 - 8 * int(t[5:])))
        if re.fullmatch(r"u?int\d*", t):
            n = f.name(getattr(v, "cell", None))
            return f"${n}" if n else str(int(v))
        raise Cannot("값을 적을 수 없는 형식 " + re.sub(r"\d+", "", t)[:40])

    def arg(self, tn, path, vals, lens):
        t, d = text(tn), self.T.struct(tn)
        if tn["nodeType"] == "ArrayTypeName":
            m = re.search(r"\[(\d+)\]$", t)
            n = int(m[1]) if m else lens.get(path, 0)
            if n > 64:
                raise Cannot("원소가 64 를 넘는 배열 인자")
            return "[" + ",".join(self.arg(tn["baseType"], f"{path}[{i}]", vals, lens) for i in range(n)) + "]"
        if d:
            return "(" + ",".join(self.arg(m["typeName"], f"{path}.{m['name']}", vals, lens) for m in d["members"]) + ")"
        if t.startswith("function ") or tn["nodeType"] == "Mapping":
            raise Cannot("함수 형식이나 mapping 인자")
        s = self.val(vals.get(path), t)
        return f'\\"{s}\\"' if t == "string" and path.count(".") + path.count("[") else s      # 묶음 안의 문자열은 따옴표가 필요하다

    def canon(self, tn):
        t, d = text(tn), self.T.struct(tn)
        if tn["nodeType"] == "ArrayTypeName":
            m = re.search(r"\[(\d*)\]$", t)
            return self.canon(tn["baseType"]) + m[0]
        return "(" + ",".join(self.canon(m["typeName"]) for m in d["members"]) + ")" if d else {"uint": "uint256", "int": "int256"}.get(abi(t), abi(t))

    def ctor(self, c):
        """생성자의 인자(gen.Fn.ctor 와 같은 규칙, cast 의 글)."""
        f, t0 = V._ctor_of(self.T, c["id"]), []
        g = self.f
        sol = g.ctor(c)                                 # 고른 값이 케이스의 것인지 작은 값인지는 같은 함수가 정한다
        want = {(s["immutable"].get("name") if "immutable" in s else s["path"]): s.get("value") for s in g.c["state"]}
        for i, (p, s) in enumerate(zip((f or {"parameters": {"parameters": []}})["parameters"]["parameters"], sol)):
            t = text(p["typeName"])
            if s == g.one(t, i) and g.ones:
                t0.append(self.val(f"0x{0x2001 + i:x}" if t.startswith("address") or is_contract(t) else {"string": "a", "bool": True}.get(t, 1), t))
                continue
            v = next((w for w in want.values() if w is not None and not p["typeName"]["nodeType"] == "ArrayTypeName" and not self.T.struct(p["typeName"]) and self.lit(w, t) == s), None)
            t0.append(self.arg(p["typeName"], "p", {"p": v} if v is not None else {}, {}))
        return t0

    def lit(self, v, t):
        try:
            return self.f.lit(v, t, "this")
        except (Cannot, ValueError, KeyError, AttributeError):
            return None

    # ── 저장 자리 ──
    def enc(self, v, t):
        """값 → 32 바이트 안의 수(bytesN·짧은 문자열은 왼쪽부터 채운다)."""
        f = self.f
        if t in ("string", "bytes"):
            b = f.raw(v)
            if len(b) > 31:
                raise Cannot("31 바이트를 넘는 문자열을 저장 자리에 손으로 채워야 함")
            return int.from_bytes(b.ljust(32, b"\0"), "big") | 2 * len(b)
        if t.startswith("address") or is_contract(t):
            h = f.num(v)
            return self.me if h is None else h
        if t == "bool":
            return int(v in (True, 1, "true", "1"))
        if t.startswith("enum "):
            return int(self.val(v, t))
        if is_bytesn(t):
            n = int(t[5:])
            return int(v[2:].ljust(2 * n, "0") if str(v).startswith("0x") else "%x" % int(v), 16) << (256 - 8 * n)
        return int(v) % W256

    def place(self, r, cmds, info):
        """저장 자리 → (명령줄에 적을 글, 수, 더하기의 수). 해시를 얻는 명령을 쌓는다."""
        f = self.f
        L = next(x for x in f.lay["storage"] if x["label"] == r["name"])
        types, num, expr, add = f.lay["types"], int(L["slot"]), None, 0      # expr = 지금 자리를 그대로 내는 명령
        t = types[L["type"]]

        def cur(pad=False):
            return f"$({expr})" if expr else ("0x%064x" if pad or num > 1 << 64 else "%d") % num

        def move(k):
            nonlocal num, expr, add
            if k:
                if expr:
                    cmds.append(expr)                   # 해시를 눈으로 보고 더한다
                num, expr, add = (num + k) % W256, None, add + 1
        for k, x in r["segs"][1:]:
            if k == "mem":
                m = next(m for m in t["members"] if m["label"] == x)
                move(int(m["slot"]))
                t = types[m["type"]]
            elif t["encoding"] == "mapping":
                kt = types[t["key"]]["label"]
                if kt in ("string", "bytes"):
                    raw = x[1:-1].encode() if x[:1] in "\"'" else bytes.fromhex(x[2:])
                    if kt == "bytes":
                        raise Cannot("bytes 열쇠")
                    word, kx = raw, q(re.sub(r'(["\\$`])', r"\\\1", raw.decode()))
                else:
                    v = x if not re.fullmatch(r"-?\d+", x) else x if kt.startswith("address") or is_contract(kt) else type(x)(x)
                    if re.fullmatch(r"u?int\d*", kt):
                        n = f.name(getattr(x, "cell", None))
                        kx, word = f"${n}" if n else x, (int(x, 0) % W256).to_bytes(32, "big")
                    else:
                        v = (x in ("true", "1")) if kt == "bool" else x
                        kx, word = self.val(v, kt), self.enc(v, kt).to_bytes(32, "big")
                e = f"cast index {abi(kt)} {kx} {cur()}"
                num, expr = int.from_bytes(SP.keccak256(word + num.to_bytes(32, "big")), "big"), e
                info["해시"] += 1
                t = types[t["value"]]
            else:
                b, i = types[t["base"]], int(x)
                nb = int(b["numberOfBytes"])
                if t["encoding"] == "dynamic_array":
                    e = f"cast keccak {cur(True)}"
                    num, expr = int.from_bytes(SP.keccak256(num.to_bytes(32, "big")), "big"), e
                    info["해시"] += 1
                move(i // (32 // nb) if nb <= 16 else i * ((nb + 31) // 32))
                t = b
        return cur(), num, add

    def diffs(self, rows, own, cmds, info):
        """이름으로 못 넣는 값 → `주소:자리:값` 의 목록."""
        g, out = collections.OrderedDict(), []
        for r in rows:
            tmp, c2 = [], collections.Counter()
            tx, num, add = self.place(r, tmp, c2)
            g.setdefault(num, []).append((r, tx, add, tmp, c2))
        for num, xs in g.items():
            r, tx, add, tmp, c2 = xs[0]
            cmds.extend(tmp)
            info.update(c2)
            w = 0
            for r, *_ in xs:
                off = 8 * int((r["st"] or {}).get("offset") or 0)
                v = r["len"] if r["len"] is not None else self.enc(r["v"], r["t"])
                if is_bytesn(r["t"]) and r["len"] is None:
                    v >>= 256 - 8 * int(r["t"][5:])
                w |= (v % (1 << 8 * int((r["st"] or {}).get("bytes") or 32))) << off
            self.over[num] = w
            one = xs[0][0]
            t = one["t"]
            v = self.val(one["v"], t) if len(xs) == 1 and one["len"] is None and not int((one["st"] or {}).get("offset") or 0) and re.fullmatch(r"uint\d*", t) else f"0x{w:x}"
            n = sum(r in own for r, *_ in xs)
            info.update({"자리를 적은 값": n, "자리 더하기": add, "나눠 쓰는 값의 합치기": len(xs) - 1})
            info["손으로 더하거나 합친 값" if add or len(xs) > 1 else "옮겨 적은 값"] += n
            out.append(f"{self.hx(self.me)}:{tx}:{v}")
        return out

    # ── 가짜 계약 ──
    def fake(self, items, extra=""):
        """[{sel, words 의 식, 형식, cd·argv(인자까지 정한 응답)}] → 계약의 본문. 선언을 쓸 수 있으면 selector 마다 함수 하나, 아니면 fallback 하나.
        (B-2026-12-15-302) 같은 selector 에 인자까지 정한 응답이 있으면 그 함수 안에서 인자로 가른다(`if (p0 == 값) return …;`), 맞는 것이 없으면
        selector 만인 응답, 그것도 없으면 되돌린다(기준 실행에서 그 밖의 인자로 불리지 않았다). 인자가 동적 형식이면 fallback 에서 calldata 의 해시로 가른다."""
        sig = {}
        for cs in self.T.u.out["contracts"].values():
            for c in cs.values():
                for s, h in ((c.get("evm") or {}).get("methodIdentifiers") or {}).items():
                    sig.setdefault("0x" + h, s)
        me = f"address(uint160({self.me}))" if self.me is not None else "this"      # 가짜 계약 안에서 대상의 주소
        group = collections.OrderedDict()
        for x in items:
            group.setdefault(x["sel"], []).append(x)
        fs, ok = "", True
        for sel, xs in group.items():
            s = sig.get(sel) or next((m[1] for m in [re.search(r'"(\w+\(.*\))"', self.T.low.get(sel, ""))] if m), None)
            if any(x["dyn"] or len(x["words"]) > 8 or None in x["types"] for x in xs) or not s or "(" in s[s.index("(") + 1:] or len({tuple(x["types"]) for x in xs}) > 1:
                ok = False
                break
            nm, ps = s[:-1].split("(", 1)
            pt = [p for p in ps.split(",") if p]
            cds = [x for x in xs if x.get("cd")]
            if cds and any(t in ("string", "bytes") or t.endswith("]") for t in pt):
                ok = False
                break
            ps = ", ".join(p + (" calldata" if p in ("string", "bytes") or p.endswith("]") else "") + (f" p{i}" if cds else "") for i, p in enumerate(pt))
            x0 = next((x for x in xs if not x.get("cd")), None)
            t0 = xs[0]
            ret = f" returns ({', '.join(t + (' memory' if t in ('string', 'bytes') else '') for t in t0['types'])})" if any(x["words"] for x in xs) else ""
            rv = lambda x: f"return ({', '.join(x['words'])});" if len(x["words"]) > 1 else f"return {x['words'][0]};" if x["words"] else "return;"
            body = [f"if ({' && '.join(f'p{i} == ' + (self.f.lit(v, t, me) or zero(t)) for i, (v, t) in enumerate(x['argv'])) or 'true'}) {rv(x)}" for x in cds]
            body += [rv(x0)] if x0 else ["revert();"] if cds else []
            body = [b for b in body if b != "return;"] if not cds else body
            fs += f"    function {nm}({ps}) external payable{ret} {{" + ("".join(f"\n        {b}" for b in body) + "\n    }\n" if body else "}\n")
        if ok:
            return fs + extra
        if any(None in x["types"] for x in items):
            raise Cannot("생성자를 위한 응답의 형식을 적을 수 없음")
        enc = lambda x: f"abi.encode({', '.join(x['words'])})" if x["words"] else '""'
        plain_items = [x for x in items if not x.get("cd")]
        last = max(plain_items or items, key=lambda x: len(x["words"]))
        body = [f'if (keccak256(msg.data) == keccak256(hex"{x["cd"][2:]}")) return {enc(x)};' for x in items if x.get("cd") and x is not last]
        body += [f"if (msg.sig == {x['sel']}) return {enc(x)};" for x in plain_items if x is not last] + [f"return {enc(last)};"]
        return "    fallback(bytes calldata) external payable returns (bytes memory) {\n" + "".join(f"        {s}\n" for s in body) + "    }\n" + extra

    # ── 한 벌 ──
    def build(self, way, solc, src, host, arts=None):
        """→ {"sol": 글|None, "cmds": [줄 …], "info", "patch", "raw": 디버거 없이 부르는 끝 줄, "trace": 저장 쓰기까지 찍는 끝 줄, "sel", "target"}. arts = 연결할 외부 라이브러리를 알려 주는 함수(파일:계약 → [(파일, 라이브러리)], 배포할 차례)."""
        f, T, info = self.f, self.T, collections.Counter()
        if f.lib and way[1] != "2":
            raise Cannot("라이브러리는 부르는 계약이 필요함")
        S, name = f.snd, f.d["name"]
        x0 = f.sources(way, solc, info)                 # 한 번 불러 어떤 갈래인지만 본다(주소를 정하려고)
        base, end = x0["base"], x0["end"]
        K = name if base == "0" else "H"
        spec = f"src/{f.rel}:{name}" if base == "0" else f"{host}:H"
        steps = []                                      # 명령과 같은 일을 RPC 로 하는 단계
        cmds, ms, made = [], [], {}                     # ms = 가짜 계약 [(이름, 본문)]
        ab = lambda t: {"uint": "uint256", "int": "int256"}.get(abi(t), abi(t)) if not (t.startswith("enum ") or "[" in t or t.startswith("struct ")) else None

        def fake(items, extra=""):
            b = self.fake(items, extra)
            if b not in made:
                made[b] = f"M{len(made) + 1}"
                ms.append((made[b], b))
            return f"{host}:{made[b]}"
        who = f"--unlocked --from {SENDER}"             # 배포하는 계정은 늘 노드의 첫 계정(보낸 사람의 입력과 따로)
        first = int(SENDER, 16)
        env = f.ref["exec_env"]
        E = lambda ops, k: ("$" + n if (n := f.name(("ctx", k))) else str(int(env[k]))) if ops & f.ops and ("env", k) not in f.drop else None
        f.items += [("env", k) for ops, k in (({"TIMESTAMP"}, "block.timestamp"), ({"NUMBER", "BLOCKHASH"}, "block.number"), ({"CHAINID"}, "block.chainid"), ({"BASEFEE"}, "block.basefee"), ({"COINBASE"}, "block.coinbase")) if E(ops, k)]
        node = "anvil"
        for ops, k, o in (({"TIMESTAMP"}, "block.timestamp", "--timestamp"), ({"CHAINID"}, "block.chainid", "--chain-id"), ({"BASEFEE"}, "block.basefee", "--block-base-fee-per-gas")):
            if E(ops, k):
                node += f" {o} {E(ops, k)}"
        if {"PREVRANDAO", "DIFFICULTY"} & f.ops:
            raise Cannot("prevrandao 를 정하는 명령이 없음")
        cmds.append(node + "@SIZE@")
        if E({"COINBASE"}, "block.coinbase"):
            cmds.append(f"cast rpc anvil_setCoinbase 0x{int(env['block.coinbase']):040x}")
            steps.append(("rpc", "anvil_setCoinbase", f"0x{int(env['block.coinbase']):040x}"))
        # 외부 계약의 응답
        ans, bare = f.answers(info)
        by = collections.OrderedDict()
        for a in ans:
            by.setdefault(a["to"], []).append({"sel": a["sel"], "cd": a.get("cd"), "argv": a.get("argv"), "words": [f.word(w)[8:-1] if f.word(w).startswith("uint256(") and f.word(w)[8:-1].isdigit() else f.word(w) for w in a["words"]], "types": ["uint256"] * len(a["words"]), "dyn": a["dyn"]})
        nonce, pre_nodes = 0, collections.OrderedDict()
        if end == "c":
            for a in f.ctor_answers(info):
                m = re.search(r"0x[0-9a-fA-F]+", a["to"])
                to = "this" if a["to"] == "address(this)" else int(m[0], 16) if m else next((f.num(c[1]) for c, n in f.mark.items() if n == a["to"]), None)
                if to is None:
                    raise Cannot("생성자가 부르는 외부 계약의 주소를 알 수 없음")
                ts, ws = [ab(t) for t in a["ts"]], []
                for t, w in zip(a["ts"], a["ws"]):
                    ws.append(re.sub(r"^\w[\w.]*\(payable\((.*)\)\)$", r"\1", w) if is_contract(t) else w)
                pre_nodes.setdefault(to, []).append({"sel": a["sel"], "words": ws, "types": ts, "dyn": False})
        libs = arts(spec) if arts else []
        lib_at = []
        for p, l in libs:
            cmds.append(f"forge create {p}:{l} {who} --broadcast")
            steps.append(("create", f"{p}:{l}", None))
            lib_at.append((p, l, created(first, nonce)))
            nonce += 1
        link = "".join(f" --libraries {p}:{l}:{self.hx(h)}" for p, l, h in lib_at)
        if link and end == "e":
            raise Cannot("실행 코드만 놓는 길에서 외부 라이브러리를 이어야 함")
        for to, items in pre_nodes.items():
            if to == "this":
                continue
            later = by.get(to, [])
            if all(y in items or y["sel"] not in [z["sel"] for z in items] for y in later):      # 겹치지 않으면 한 계약이 배포 때와 호출 때를 모두 맡는다
                items = items + [y for y in later if y not in items]
                by.pop(to, None)
            sp = fake(items)
            cmds.append(f'cast rpc anvil_setCode {self.hx(to)} "$(forge inspect {sp} deployedBytecode)"')
            steps.append(("code", to, sp))
        # 배포
        if "this" in pre_nodes:                         # 생성자가 부른 쪽(msg.sender)을 다시 부르면 배포하는 계약이 필요하다
            if base == "0" and self.ctor(f.d):
                raise Cannot("배포하는 계약이 인자를 넘겨야 함")
            fac = fake(pre_nodes["this"], f"\n    function make() external {{\n        new {K}();\n    }}\n")
            at = created(first, nonce)
            cmds += [f"forge create {fac} {who} --broadcast{link}", f'cast send {self.hx(at)} "make()" {who}']
            steps += [("create", fac, None), ("send", at, "make()")]
            self.me = created(at, 1)
        elif end == "e":
            self.me = int(f.ref["target"], 16)
            cmds.append(f"""printf '["{self.hx(self.me)}","%s"]' "$(forge inspect {spec} deployedBytecode)" | cast rpc anvil_setCode --raw""")
            steps.append(("code", self.me, spec))
        else:
            self.me = created(first, nonce)
            ca = self.ctor(f.d) if base == "0" else []
            cmds.append(f"forge create {spec} {who} --broadcast{link}" + (f" --constructor-args {' '.join(q(a) for a in ca)}" if ca else ""))
            ps = V._ctor_of(T, f.d["id"])["parameters"]["parameters"] if ca else []
            steps.append(("create", spec, f'"c({",".join(self.canon(p["typeName"]) for p in ps)})" {" ".join(q(a) for a in ca)}' if ca else None))
        if base == "2" and x0["set"]:
            cmds.append(f'cast send {self.hx(self.me)} "set()" {who}')
            steps.append(("send", self.me, "set()"))
        # 부르기
        ov, extra = self.diffs(x0["rest"], x0["own"], cmds, info), ""
        if x0["cd"]:
            ps = [(p, z) for i, (p, z) in enumerate(zip(f.c["params"], f.fd["parameters"]["parameters"])) if i in x0["cd"]]
            fnm = "go"
        elif f.pub and not f.lib:
            ps, fnm = list(zip(f.c["params"], f.fd["parameters"]["parameters"])), f.fd["name"]
        else:
            ps, fnm = [], "go"
        call = f'cast call {self.hx(self.me)} "{fnm}({",".join(self.canon(z["typeName"]) for _, z in ps)})"' + "".join(" " + q(self.arg(z["typeName"], p["name"], *f.given(p))) for p, z in ps)
        if x0["who"]:
            f.items.append(("who",))
            call += f" --from {self.hx(S)}"
        if x0["val"]:
            call += f" --value {'$' + n if (n := f.name(('ctx', 'msg.value'))) else x0['val']}"
        bal = []
        b = f.c["context"].get("address(this).balance")
        if b and ("env", "address(this).balance") not in f.drop:
            f.items.append(("env", "address(this).balance"))
            bal.append(f"{self.hx(self.me)}:{self.val(b, 'uint256')}")
        if x0["val"] >= 9 * 10 ** 21:
            bal.append(f"{self.hx(S)}:{x0['val']}")
        codes, spec_of = [f"{self.hx(h)}:0x00" for h in bare], {h: None for h in bare}
        for to, items in by.items():
            sp = None if not any(y["words"] for y in items) else fake(items)
            spec_of[to] = sp
            codes.append(f"{self.hx(to)}:" + (f"$(forge inspect {sp} deployedBytecode)" if sp else "0x00"))
        for o, xs in (("--block.time", [E({"TIMESTAMP"}, "block.timestamp")]), ("--block.number", [E({"NUMBER", "BLOCKHASH"}, "block.number")]), ("--override-balance", bal), ("--override-state-diff", ov), ("--override-code", codes)):
            xs = [y for y in xs if y]
            if xs:
                call += f" {o} " + (q(",".join(xs)) if "$(" not in ",".join(xs) else f'"{",".join(xs)}"')
        has = lambda k, ops: ops & f.ops and ("env", k) not in f.drop
        rq = {"from": S if x0["who"] else 0, "value": x0["val"], "time": int(env["block.timestamp"]) if has("block.timestamp", {"TIMESTAMP"}) else None, "number": int(env["block.number"]) if has("block.number", {"NUMBER", "BLOCKHASH"}) else None,
              "balance": {self.me: int(b)} if b and ("env", "address(this).balance") not in f.drop else {}, "codes": spec_of}
        # 글
        tx = (x0["host"] if base == "2" else "") + "".join(f"\ncontract {n} {{\n{b}}}\n" for n, b in ms)
        sol = None
        if tx:
            hc = f.consts(tx)
            sol = x0["head"] + (src if base == "2" and not f.lib or f.lib or pre_nodes else "") + "".join("\n" * (i == 0) + z + "\n" for i, z in enumerate(hc)) + tx
        cmds.append(call + " --trace --debug --with-local-artifacts")
        joined = "\n".join(cmds)
        sv = [f"{n}={'0x%040x' % f.value_of(c) if c[0] == 'addr' else f.value_of(c)}" for c, n in f.mark.items() if re.search(rf"\${n}\b", joined)]
        info.update({"변수로 뺀 선언": len(sv) + (len(hc) if sol else 0)})
        return {"sol": sol, "vars": sv, "cmds": cmds, "raw": call, "trace": call + " --trace -vvvvv --with-local-artifacts", "info": {k: v for k, v in info.items() if v}, "patch": f.fd["visibility"] == "private", "target": self.me, "go": fnm == "go", "over": self.over, "rq": rq, "steps": steps, "libs": {(p, l): h for p, l, h in lib_at}, "host": x0.get("host"), "rest": [r["path"] for r in x0["rest"]], "how": how(x0, f, getter=False)}


def tally(cmds):
    """명령의 수와 인자의 수."""
    s = "\n".join(cmds)
    n = len(re.findall(r"(?:^|\$\(|\| )(?:cast|forge|anvil)\b", s, re.M))
    return {"명령": n, "명령의 인자": sum(len(shlex.split(c)) for c in cmds) - len(cmds)}
