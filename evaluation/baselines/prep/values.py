# -*- coding: utf-8 -*-
"""케이스의 값을 Solidity 의 글로 옮긴다(정의 baselines/PREPARATION_DEFINITION.md). AST 와 storage layout 만 쓴다. gen.py 가 부른다."""
import collections, json, pathlib, re, sys
B = pathlib.Path(__file__).resolve().parents[1]; E = B.parent
sys.path[:0] = [str(B / "harness"), str(E / "Dataset")]
import case_v2 as V, storage_paths as SP      # noqa: E402
SENDER = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"
LOC = re.compile(r"\s+(storage|memory|calldata)(\s+(ref|pointer|slice))?$")


class Cannot(Exception):
    """이 길로 만들 수 없음(까닭)."""


def walk(n):
    if isinstance(n, dict):
        if "nodeType" in n:
            yield n
        for k, v in n.items():
            if k != "typeDescriptions":
                yield from walk(v)
    elif isinstance(n, list):
        for v in n:
            yield from walk(v)


def text(tn):
    return LOC.sub("", tn["typeDescriptions"]["typeString"])


def plain(t):
    """solc 의 형식 글 → 소스에 적는 글."""
    return re.sub(r"\b(struct|contract|enum|interface) ", "", t)


def is_bytesn(t):
    return re.fullmatch(r"bytes\d+", t)


def is_contract(t):
    return t.startswith(("contract ", "interface "))


def hexaddr(h):
    """주소 글. 40 자리이면 EIP-55 의 대소문자로 적어야 컴파일된다."""
    s = f"{h:x}"
    if len(s) < 39:
        return "0x" + s
    s = f"{h:040x}"
    k = SP.keccak256(s.encode()).hex()
    return "0x" + "".join(c.upper() if int(k[i], 16) > 7 else c for i, c in enumerate(s))


def zero(t):
    """값 형식의 0 을 적는 글."""
    if t in ("string", "bytes"):
        return '""'
    if t == "bool":
        return "false"
    if t == "address":
        return "address(0)"
    if t == "address payable":
        return "payable(address(0))"
    if is_contract(t):
        return f"{plain(t)}(payable(address(0)))"
    if t.startswith("enum "):
        return f"{plain(t)}(0)"
    return f"{t}(0)" if is_bytesn(t) else "0"


class Target:
    """타깃 하나(정규화한 소스의 컴파일 단위)."""
    def __init__(self, target):
        self.u = SP.unit_of(target)
        self.by, self.tops = {}, {}
        for f, s in self.u.out["sources"].items():
            for n in walk(s["ast"]):
                if "id" in n:
                    self.by[n["id"]] = n
            for n in s["ast"]["nodes"]:
                if n["nodeType"] == "ContractDefinition":
                    self.tops[f, n["name"]] = n
        self.by_id = self.by                            # case_v2 의 함수들이 쓰는 이름
        self.sel, self.owner = collections.defaultdict(list), {}
        for c in self.by.values():
            if c["nodeType"] == "ContractDefinition":
                for n in c["nodes"]:
                    if n.get("functionSelector"):
                        self.sel["0x" + n["functionSelector"]].append(n)
                        self.owner[n["id"]] = c
        self.low = {}                                   # 소스에 글로만 있는 selector(저수준 호출) → 적는 식
        for n in self.by.values():
            v = n.get("value") if n["nodeType"] == "Literal" else None
            if n["nodeType"] == "Literal" and n.get("kind") == "hexString" and len(n.get("hexValue") or "") == 8:
                self.low["0x" + n["hexValue"]] = f'bytes4(hex"{n["hexValue"]}")'
            elif isinstance(v, str) and re.fullmatch(r"\w+\([\w,\[\]()]*\)", v):
                self.low["0x" + SP.keccak256(v.encode())[:4].hex()] = f'bytes4(keccak256("{v}"))'
        self.called = {n["expression"].get("referencedDeclaration") for n in self.by.values() if n["nodeType"] == "FunctionCall" and "external" in ((n["expression"].get("typeDescriptions") or {}).get("typeIdentifier") or "")}      # 바깥 호출식이 가리키는 선언
        self.enum = {n["canonicalName"]: n for n in self.by.values() if n["nodeType"] == "EnumDefinition"}

    def ref(self, tn):
        return self.by.get(tn.get("referencedDeclaration")) or {}

    def struct(self, tn):
        d = self.ref(tn)
        return d if d.get("nodeType") == "StructDefinition" else None

    def step(self, tn, mem):
        """형식 마디에서 한 걸음. mem = 멤버 이름 또는 None(열쇠)."""
        if mem is None:
            if tn["nodeType"] == "Mapping":
                return tn["valueType"]
            if tn["nodeType"] == "ArrayTypeName":
                return tn["baseType"]
        elif self.struct(tn):
            return next(m for m in self.struct(tn)["members"] if m["name"] == mem)["typeName"]
        raise Cannot("경로를 따라갈 수 없음")

    def flat(self, d):
        """통째로 적을 수 있는 struct 인가(안에 mapping 이나 배열이 없음)."""
        for m in d["members"]:
            t = m["typeName"]
            if t["nodeType"] in ("Mapping", "ArrayTypeName") or t["nodeType"].startswith("Function"):
                return False
            if self.struct(t) and not self.flat(self.struct(t)):
                return False
        return True

    def simple(self, tn):
        """배열의 원소로 한 식에 늘어놓을 수 있는 형식인가."""
        return text(tn) not in ("string", "bytes") and (tn["nodeType"] == "ElementaryTypeName" or self.ref(tn).get("nodeType") in ("ContractDefinition", "EnumDefinition"))


class Text:
    """한 케이스의 주소 별칭을 아는 글쓰기."""
    def __init__(self, T, case):
        self.T, self.c = T, case

    def addr(self, v, me):
        if isinstance(v, str) and v in self.c["addresses"]:
            if v == "self":
                return f"address({me})"
            h = int(self.c["addresses"][v]["hex"], 16)
        else:
            h = int(str(v), 0)
        return SENDER if h == int(SENDER, 16) else "address(0)" if h == 0 else f"address({hexaddr(h)})"

    def lit(self, v, t, me):
        """값 → 형식 t 의 식. 0 에 해당하면 None(적을 필요가 없음)."""
        t = LOC.sub("", t)
        if v is None:
            return None
        if t in ("string", "bytes"):
            if v in ("", "0x"):
                return None
            return 'hex"%s"' % v[2:] if t == "bytes" and str(v).startswith("0x") else json.dumps(v)
        if t.startswith("address") or is_contract(t):
            a = self.addr(v, me)
            if a == "address(0)":
                return None
            return a if t == "address" else f"payable({a})" if t == "address payable" else f"{plain(t)}(payable({a}))"
        if t == "bool":
            return "true" if v in (True, 1, "true") else None
        if t.startswith("enum "):
            m = [x["name"] for x in self.T.enum[t[5:]]["members"]]
            i = m.index(v.split(".")[-1]) if isinstance(v, str) and not v.isdigit() else int(v)
            if i >= len(m):
                raise Cannot("enum 범위 밖의 값")
            return None if i == 0 else f"{t[5:]}.{m[i]}"
        if is_bytesn(t):
            n = int(t[5:])
            h = v[2:].ljust(2 * n, "0") if str(v).startswith("0x") else ("%x" % int(v)).rjust(2 * n, "0")
            return f'bytes{n}(hex"{h}")' if int(h, 16) else None
        if re.fullmatch(r"u?int\d*", t):
            return str(int(v)) if int(v) else None
        raise Cannot("값을 적을 수 없는 형식 " + re.sub(r"\d+", "", t)[:40])

    def key(self, k, t, me):
        """경로의 열쇠 글 → 식."""
        if t.startswith("address"):
            return self.addr(k, me)
        if is_contract(t):
            return f"{plain(t)}(payable({self.addr(k, me)}))"
        if t == "bool":
            return "true" if k in ("true", "1") else "false"
        if t in ("string", "bytes"):
            return k if k[:1] in "\"'" else 'hex"%s"' % k[2:]
        return self.lit(int(k) if re.fullmatch(r"-?\d+", k) else k, t, me) or zero(t)


def key_type(tn):
    return text(tn["keyType"]) if tn["nodeType"] == "Mapping" else "uint256"


class Cells(Text):
    """저장 값들을 넣는 문장. row = {path, root(형식 마디), segs, v, len, tn, t, st, name, vis}."""
    def row(self, path, root, v, ln, st, name, vis):
        segs = V._path_segments(path)
        tn = root
        for k, x in segs[1:]:
            tn = self.T.step(tn, x if k == "mem" else None)
        return {"path": path, "root": root, "segs": segs, "v": v, "len": ln, "tn": tn, "t": text(tn), "st": st, "name": name, "vis": vis}

    def needed(self, r):
        """0 이 아니어서 적어야 하는가."""
        return r["len"] > 0 if r["len"] is not None else self.lit(r["v"], r["t"], "this") is not None

    def lvalue(self, r, me, upto=None):
        s, tn = r["name"], r["root"]
        for k, x in r["segs"][1:upto]:
            s += f"[{self.key(x, key_type(tn), me)}]" if k == "idx" else "." + x
            tn = self.T.step(tn, x if k == "mem" else None)
        return s

    def whole(self, d, pre, by, me, used):
        """struct 하나를 통째로 적은 식."""
        xs = []
        for m in d["members"]:
            p, tn = f"{pre}.{m['name']}", m["typeName"]
            if self.T.struct(tn):
                xs.append(self.whole(self.T.struct(tn), p, by, me, used))
                continue
            used.add(p)
            xs.append((self.lit(by[p]["v"], text(tn), me) if p in by else None) or zero(text(tn)))
        return f"{d['canonicalName']}({', '.join(xs)})"

    def named(self, rows, me):
        """이름으로 넣는 문장들. 배열은 통째로, struct 의 여러 멤버는 한 번에 적는다(문장이 적은 쪽)."""
        out, used, by = [], set(), {r["path"]: r for r in rows}
        for r in rows:
            if r["len"] is None or r["path"] in used:
                continue
            p, n, base, lv = r["path"], r["len"], r["tn"]["baseType"], self.lvalue(r, me)
            used.add(p)
            d, t = self.T.struct(base), text(base)
            if self.T.simple(base) and n <= 64:
                xs = [(self.lit(by[f"{p}[{i}]"]["v"], t, me) if f"{p}[{i}]" in by else None) or zero(t) for i in range(n)]
                used |= {f"{p}[{i}]" for i in range(n)}
                if re.fullmatch(r"u?int\d*", t):
                    xs[0] = f"{t}({xs[0]})"              # 배열 글의 형식은 첫 원소가 정한다
                out.append(f"{lv} = [{', '.join(xs)}];")
            elif d and self.T.flat(d) and n <= 8:
                out += [f"{lv}.push({self.whole(d, f'{p}[{i}]', by, me, used)});" for i in range(n)]
            elif len(r["segs"]) == 1:
                out.append(f"assembly {{ sstore({lv}.slot, {n}) }}")
            else:
                z = f"z{len(out)}"
                out += [f"{plain(r['t'])} storage {z} = {lv};", f"assembly {{ sstore({z}.slot, {n}) }}"]
        groups = collections.OrderedDict()
        for r in rows:
            if r["path"] in used:
                continue
            tn, at = r["root"], None
            for i, (k, x) in enumerate(r["segs"][1:], 1):
                if k == "mem" and at is None and self.T.flat(self.T.struct(tn)):
                    at = (i, self.T.struct(tn))         # 이 멤버를 품은 가장 바깥의 통째로 적을 수 있는 struct
                tn = self.T.step(tn, x if k == "mem" else None)
            groups.setdefault(self.lvalue(r, me, at[0]) if at else r["path"], []).append((r, at))
        for lv, g in groups.items():
            if len(g) > 1:
                r, (i, d) = g[0]
                pre = "".join(x if j == 0 else f"[{x}]" if k == "idx" else "." + x for j, (k, x) in enumerate(r["segs"][:i]))
                out.append(f"{lv} = {self.whole(d, pre, by, me, used)};")
            else:
                r = g[0][0]
                out.append(f"{self.lvalue(r, me)} = {self.lit(r['v'], r['t'], me)};")
        return out
