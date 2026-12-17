# -*- coding: utf-8 -*-
"""IQDebug 의 출구 값과 실제 EVM 값 비교. 엔진·anvil 을 부르지 않고 저장된 두 기록만 읽는다(storage 배치를 얻으려고 solc 는 부른다).

  compare_values.py run --cases DIR… --exec JSONL… --records DIR… --out DIR [--only 파일]
  compare_values.py diff --before DIR --after DIR --records-before DIR… --records-after DIR… [--same 파일] [--json 파일]
      고치기 전·후의 비교 결과(run 의 출력)와 출구 값을 견준다. --same = 값이 그대로여야 하는 함수의 definition_id 목록(한 줄에 하나)
  compare_values.py slots --cases DIR…      칸 → slot 계산이 케이스에 적힌 slot(storage_paths) 과 같은지
  simtest.py                                손으로 만든 작은 기록으로 갈래를 시험

엔진 쪽 = measure/run_iq.py record 의 full(exit·result.termination)과 rows(held). 실제 쪽 = harness 의 exec 행(종료·반환·storage 쓰기)과
그 실행의 시작 storage(inject_plan 의 prestate). 폭 0 의 정본 케이스만 견준다.

함수마다
  종료    ok | unreachable(실제는 정상 종료인데 엔진은 정상 출구에 닿지 않는다 — 가장 무겁다) | never_reverts(실제는 되돌림인데 엔진은 되돌림이 없다고 한다)
          | not_modelled(패닉·외부 원인 되돌림 — 엔진이 계산하지 않는다고 밝힌 종류. 컴파일러가 넣은 되돌림 둘도 여기: unmodelled) | na:<사유>
  값      실제가 정상 종료이고 엔진도 출구에 닿을 때만. 값 하나마다
          wrong(실제 값을 담지 않음) | exact(담고 값이 하나) | wide(담고 여럿) | top(모름) | na:<사유>
값의 자리(where)
  cell    엔진 기록에 있는 상태변수 칸        len    동적 배열의 길이
  rest    실제로 바뀐 칸인데 엔진 기록에 그 칸이 따로 없어 요약 칸으로 견준 것
  ret     반환값
wrong 에는 change 를 붙인다: lost(실제로 바뀌었는데 엔진 값은 시작 값 그대로) | value(바뀌었고 엔진 값도 다름) | spurious(실제로는 안 바뀜).
revert_at = 실제도 엔진도 되돌림인 함수에서 실제로 되돌린 문장이 엔진이 본 되돌림 자리(함수 이름·줄) 안에 있는가. 다르면 우연히 맞은 것일 수 있다.
input_diff = 하네스가 케이스 값을 다 심지 못해 두 도구의 입력이 다른 함수. 비교는 하되 틀림을 따로 센다.
엔진이 계약 자신의 주소에 쓰는 번호는 기록마다 정한다(selfid.py — 기록의 meta 에 적힌 엔진 지문). 새 번호(v18 부터)의 기록에서는 1 이 실제 주소 1 이다.
번호가 1 인 기록에서 1 은 계약 자신이자 상수 address(0x1) 이다(KNOWN_ISSUES I46). addr1_defs.txt 의 함수(주소 1 상수에 닿는 20)에서만 두 가지로 읽고, 읽기에 따라
갈리는 값은 overlap 으로 따로 센다(정확에 넣지 않는다). 어느 쪽으로 읽어도 담기지 않으면 wrong 이다. 그 밖의 함수에서는 자기 번호 = 계약 자신.
견줄 수 없음은 맞음에 넣지 않고 사유별로 센다. inner_revert = 정상 종료인데 대상·라이브러리 코드에 REVERT·INVALID 가 있던 함수
(되돌려진 안쪽 호출의 쓰기가 sstore_seq 에 섞였을 수 있다 — 넓게 잡는다)."""
import argparse, collections, functools, gzip, hashlib, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
for p in (str(REPO), str(REPO / "evaluation" / "Dataset")):
    if p not in sys.path:
        sys.path.insert(0, p)
import numpy as np                                   # noqa: E402
import ast_conds as AC, storage_paths as SP          # noqa: E402
import selfid                                        # noqa: E402

M256 = (1 << 256) - 1
U = SP._u256


@functools.lru_cache(maxsize=1 << 16)
def KEC(b):
    return int.from_bytes(SP.keccak256(b), "big")


def _rc():
    out, r = [], 1
    for _ in range(24):
        x = 0
        for j in range(7):
            if r & 1:
                x |= 1 << ((1 << j) - 1)
            r = (r << 1 ^ (0x171 if r >> 7 else 0)) & 0x1ff
        out.append(x)
    return out


RC, ROT = _rc(), {}


def kec_many(blocks):
    """64 바이트 글 여럿의 keccak256 을 한꺼번에(열쇠 후보 수천 개용). SP.keccak256 과 같은지는 simtest hand 가 본다."""
    if not ROT:
        x, y = 1, 0
        for t in range(24):
            ROT[x, y] = (t + 1) * (t + 2) // 2 % 64
            x, y = y, (2 * x + 3 * y) % 5
    z = np.uint64
    rot = lambda v, n: v if not n else v << z(n) | v >> z(64 - n)
    w = np.frombuffer(b"".join(blocks), dtype="<u8").reshape(-1, 8)
    a = {(x, y): np.zeros(len(blocks), dtype=z) for x in range(5) for y in range(5)}
    for i in range(8):
        a[i % 5, i // 5] = w[:, i].astype(z)
    a[3, 1] = a[3, 1] ^ z(1)                         # 채움: 64 번째 바이트 0x01, 135 번째 바이트 0x80
    a[1, 3] = a[1, 3] ^ z(1 << 63)
    for c in RC:
        p = [a[x, 0] ^ a[x, 1] ^ a[x, 2] ^ a[x, 3] ^ a[x, 4] for x in range(5)]
        d = [p[(x - 1) % 5] ^ rot(p[(x + 1) % 5], 1) for x in range(5)]
        b = {(y, (2 * x + 3 * y) % 5): rot(a[x, y] ^ d[x], ROT.get((x, y), 0)) for x in range(5) for y in range(5)}
        a = {(x, y): b[x, y] ^ (~b[(x + 1) % 5, y] & b[(x + 2) % 5, y]) for x in range(5) for y in range(5)}
        a[0, 0] = a[0, 0] ^ z(c)
    raw = np.stack([a[i, 0] for i in range(4)], axis=1).astype("<u8").tobytes()
    return [int.from_bytes(raw[i * 32:i * 32 + 32], "big") for i in range(len(blocks))]


class Na(Exception):
    """견줄 수 없음(사유)."""


# ── 엔진 칸 나무 ───────────────────────────────────────────────
def tree(cells):
    """[[경로, 값], …] → 나무. 마디 = {"m": {이름: 마디}, "k": [(at, sym, 마디, 글)], "len": 마디, "rest": 마디, "v": 값}."""
    root = {}
    for path, v in cells:
        n = root
        for s in path:
            if "m" in s:
                n = n.setdefault("m", {}).setdefault(s["m"], {})
            elif "k" in s:
                ks = n.setdefault("k", [])
                hit = next((x for x in ks if x[3] == s["k"] and x[1] == bool(s.get("sym"))), None)
                if hit is None:
                    hit = (s.get("at"), bool(s.get("sym")), {}, s["k"])
                    ks.append(hit)
                n = hit[2]
            else:
                n = n.setdefault("len" if "len" in s else "rest", {})
        n["v"] = v
    return root


def unquote(t):
    """Solidity 문자열 글 → 글."""
    s = t[1:-1]
    return s if "\\" not in s else bytes(s, "utf-8").decode("unicode_escape").encode("latin-1", "replace").decode("utf-8", "replace")


def quoted(t):
    return len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'"


def scalar(at, self_addr):
    """열쇠 값이 하나로 정해지면 그 값 — 정수 · ("b", 정수, 크기) · ("s", 글). 아니면 None. self_addr = selfid.Own(실제 주소, 엔진의 번호)."""
    if not at:
        return None
    if at.get("iv") and at["iv"][0] == at["iv"][1]:
        return int(at["iv"][0])
    if "addr" in at and not at.get("top") and len(at["addr"]) == 1:
        return self_addr if at["addr"][0] == self_addr.sid else at["addr"][0]
    if "bytes" in at and not at.get("top") and len(at["bytes"]) == 1:
        return "b", int(at["bytes"][0], 16), at["size"]
    if at.get("text") and quoted(at["text"]):
        return "s", unquote(at["text"])
    return None


# ── storage 배치 ──────────────────────────────────────────────
class Layout:
    def __init__(self, layout):
        self.types = (layout or {}).get("types") or {}
        self.roots, self.dup = {}, set()
        for e in (layout or {}).get("storage") or []:
            if e["label"] in self.roots:
                self.dup.add(e["label"])              # 같은 이름이면 앞의 것(storage_paths 와 같다). 값은 견주지 않는다
                continue
            self.roots[e["label"]] = (int(e["slot"]), int(e["offset"]), e["type"])

    def kind(self, tid):
        t = self.types[tid]
        e = t["encoding"]
        if e == "mapping":
            return "mapping"
        if "base" in t:
            return "dyn" if e == "dynamic_array" else "arr"
        return "struct" if t.get("members") else "bytes" if e == "bytes" else "leaf"

    def member(self, slot, tid, name):
        m = next((m for m in self.types[tid].get("members") or [] if m["label"] == name), None)
        if m is None:
            raise Na("배치에 멤버 없음")
        return slot + int(m["slot"]), int(m["offset"]), m["type"]

    def key_word(self, key, ktid):
        t = self.types[ktid]
        if t["encoding"] != "inplace":
            if isinstance(key, tuple) and key[0] == "s":
                return key[1].encode("utf-8")
            raise Na("길이가 변하는 열쇠")
        m = re.fullmatch(r"bytes(\d+)", t["label"])
        if isinstance(key, tuple):
            if key[0] != "b":
                raise Na("열쇠 형식")
            key = key[1]
        return U(key << (8 * (32 - int(m.group(1)))) if m else key)

    def index(self, slot, tid, key):
        t, k = self.types[tid], self.kind(tid)
        if k == "mapping":
            return KEC(self.key_word(key, t["key"]) + U(slot)), 0, t["value"]
        if k not in ("dyn", "arr") or not isinstance(key, int) or key < 0:
            raise Na("index 형식")
        s, o = SP._elem_place(KEC(U(slot)) if k == "dyn" else slot, key, self.types[t["base"]])
        return s & M256, o, t["base"]


# ── 값 하나의 비교 ────────────────────────────────────────────
def compare(v, act, self_addr):
    """v = 엔진 값(typed), act = ("int", n) · ("addr", n) · ("bytes", n, 크기) · ("str", 바이트). → (판정, 사유|None)"""
    if v is None:
        return "na", "엔진 값 없음"
    if v.get("unwritten"):
        return "top", None
    if "ref" in v:
        return "na", "storage 참조"
    k = act[0]
    if "iv" in v:
        if v["iv"] is None:
            return "wrong", "bottom"
        if k not in ("int", "addr"):
            return "na", "형식이 다름"
        lo, hi = (float(x) if "inf" in x else int(x) for x in v["iv"])
        n, b, kd = act[1], v.get("bits"), v.get("kind")
        if not lo <= n <= hi:
            return ("exact", "자기 주소") if n == self_addr and lo == hi == self_addr.sid else ("wrong", None)
        full = (0, 1) if kd == "bool" else (-(1 << (b - 1)), (1 << (b - 1)) - 1) if kd == "int" and b else (0, (1 << b) - 1) if b else None
        return ("exact" if lo == hi else "top" if (lo, hi) == full or "inf" in "".join(v["iv"]) else "wide"), None
    if "addr" in v:
        if v.get("top"):
            return "top", None
        if not v["addr"]:
            return "wrong", "bottom"
        if k not in ("addr", "int"):
            return "na", "형식이 다름"
        ids = {self_addr if x == self_addr.sid else x for x in v["addr"]}
        return ("wrong" if act[1] not in ids else "exact" if len(ids) == 1 else "wide"), None
    if "bytes" in v:
        if v.get("top"):
            return "top", None
        if not v["bytes"]:
            return "wrong", "bottom"
        if k != "bytes" or act[2] != v["size"]:
            return "na", "형식이 다름"
        s = {int(x, 16) for x in v["bytes"]}
        return ("wrong" if act[1] not in s else "exact" if len(s) == 1 else "wide"), None
    t = v.get("text")
    if t is None:
        return "na", "엔진 값 없음"
    if t.startswith("symbol_") or t in ("⊤", "top"):
        return "top", None
    if quoted(t) or t == "":                          # 빈 글 = 선언 기본값(빈 string·bytes)
        return ("exact" if (unquote(t) if t else "").encode("utf-8") == act[1] else "wrong", None) if k == "str" else ("na", "형식이 다름")
    return "na", "글로만 남은 값"


# ── 실제 storage ──────────────────────────────────────────────
class Storage:
    def __init__(self, pre, sstores, addr):
        self.pre = {int(k, 16): int(x, 16) for k, x in (pre or {}).items()}
        self.post, self.bad, self.written = dict(self.pre), 0, set()
        for a, s, x in sstores or []:
            if a is None or a.lower() != addr:       # None = CREATE 중인 새 계약의 쓰기(대상 storage 가 아니다)
                continue
            if x is None:
                self.bad += 1
                continue
            self.post[int(s, 16)] = int(x, 16)
            self.written.add(int(s, 16))
        self.changed = {s for s in self.written if self.post[s] != self.pre.get(s, 0)}


def leaf(lay, st, slot, off, tid, when="post"):
    t, mem = lay.types[tid], getattr(st, when)
    if t["encoding"] == "bytes":
        w = mem.get(slot, 0)
        if w & 1 == 0:
            return "str", w.to_bytes(32, "big")[:(w & 0xff) // 2]
        n, b = (w - 1) // 2, KEC(U(slot))
        if n > 1 << 16:
            raise Na("긴 문자열")
        return "str", b"".join(mem.get((b + i) & M256, 0).to_bytes(32, "big") for i in range((n + 31) // 32))[:n]
    nb, lab = int(t["numberOfBytes"]), t["label"]
    x = (mem.get(slot, 0) >> (8 * off)) & ((1 << (8 * nb)) - 1)
    if lab.startswith(("address", "contract ", "interface ")):
        return "addr", x
    if re.fullmatch(r"bytes\d+", lab):
        return "bytes", x, nb
    if re.fullmatch(r"int\d*", lab) and x >> (8 * nb - 1):
        x -= 1 << (8 * nb)
    return "int", x


# ── 반환값 ABI ────────────────────────────────────────────────
def abi_type(a, tn):
    """AST typeName → ("int", 비트, 부호) · ("addr",) · ("bytes", N) · ("str",) · ("arr", 원소, 길이|None) · ("struct", [(이름, 형식)])"""
    k = tn["nodeType"]
    if k == "ArrayTypeName":
        m = re.match(r".*\[(\d*)\](?: (?:storage|memory|calldata).*)?$", tn["typeDescriptions"]["typeString"])
        return "arr", abi_type(a, tn["baseType"]), int(m.group(1)) if m.group(1) else None
    if k == "ElementaryTypeName":
        n = "bytes1" if tn["name"] == "byte" else tn["name"]
        if n == "address":
            return ("addr",)
        if n == "bool":
            return "int", 8, False
        if n in ("string", "bytes"):
            return ("str",)
        m = re.fullmatch(r"(u?)int(\d*)", n)
        if m:
            return "int", int(m.group(2) or 256), not m.group(1)
        return "bytes", int(n[5:])
    if k == "UserDefinedTypeName":
        d = a.nodes.get(tn.get("referencedDeclaration") or (tn.get("pathNode") or {}).get("referencedDeclaration")) or {}
        dk = d.get("nodeType")
        if dk == "StructDefinition":
            return "struct", [(m["name"], abi_type(a, m["typeName"])) for m in d["members"]]
        if dk == "EnumDefinition":
            return "int", 8, False
        if dk == "ContractDefinition":
            return ("addr",)
        if dk == "UserDefinedValueTypeDefinition":
            return abi_type(a, d["underlyingType"])
    raise Na("반환 형식 " + k)


def dynamic(t):
    return t[0] == "str" or t[0] == "arr" and (t[2] is None or dynamic(t[1])) or t[0] == "struct" and any(dynamic(x) for _, x in t[1])


def width(t):
    if dynamic(t):
        return 32
    return width(t[1]) * t[2] if t[0] == "arr" else sum(width(x) for _, x in t[1]) if t[0] == "struct" else 32


def decode(t, b, pos, base):
    """→ 잎 [(걸음들, 값)]. 걸음 = ("m", 이름) · ("k", n) · ("len",)."""
    def w(p):
        if p + 32 > len(b):
            raise Na("반환 자료가 짧음")
        return int.from_bytes(b[p:p + 32], "big")
    if dynamic(t):
        pos = base + w(pos)
    if t[0] == "int":
        x = w(pos)
        return [((), ("int", x - (1 << 256) if t[2] and x >> 255 else x))]
    if t[0] == "addr":
        return [((), ("addr", w(pos)))]
    if t[0] == "bytes":
        return [((), ("bytes", w(pos) >> (8 * (32 - t[1])), t[1]))]
    if t[0] == "str":
        return [((), ("str", b[pos + 32:pos + 32 + w(pos)]))]
    out = []
    if t[0] == "arr":
        n, p = (t[2], pos) if t[2] is not None else (w(pos), pos + 32)
        if t[2] is None:
            out.append(((("len",),), ("int", n)))
        if n > 4096:
            raise Na("반환 배열이 김")
        items = [(("k", i), t[1]) for i in range(n)]
    else:
        p, items = pos, [(("m", n), x) for n, x in t[1]]
    q = p
    for s, x in items:
        out += [((s,) + r, v) for r, v in decode(x, b, q, p)]
        q += width(x)
    return out


# ── 나무에서 자리 찾기 ─────────────────────────────────────────
def same(x, y):
    f = lambda z: z[1] if isinstance(z, tuple) and z[0] == "b" else z
    return f(x) == f(y)


def lookup(n, steps, self_addr):
    """나무를 걸어 그 자리의 엔진 값. 따로 남은 칸이 없으면 요약 칸. steps = ("m", 이름)·("k", 열쇠)·("len",)."""
    for s in steps:
        if (n.get("v") or {}).get("unwritten"):
            return n["v"]
        if s[0] == "m":
            if s[1] not in n.get("m", {}):
                raise Na("엔진 기록의 꼴이 다름")
            n = n["m"][s[1]]
        elif s[0] == "len":
            if "len" not in n:
                raise Na("엔진 기록에 길이 없음")
            n = n["len"]
        else:
            hit = next((sub for at, sym, sub, _ in n.get("k") or [] if not sym and (x := scalar(at, self_addr)) is not None and same(x, s[1])), None)
            if hit is None:
                # 열쇠가 하나로 정해지지 않은 칸이 있으면 요약 칸이 그 자리를 대표한다고 말할 수 없다
                if any(not sym and scalar(at, self_addr) is None for at, sym, *_ in n.get("k") or []):
                    raise Na("열쇠가 정해지지 않은 칸이 있음")
                if "rest" not in n:
                    raise Na("엔진 기록에 요약 칸 없음")
                hit = n["rest"]
            n = hit
    if "v" not in n:
        raise Na("엔진 기록의 꼴이 다름")
    return n["v"]


def walk_cells(n, steps=()):
    """요약 칸을 뺀 잎."""
    if "v" in n:
        yield steps, n["v"]
    for m, x in n.get("m", {}).items():
        yield from walk_cells(x, steps + (("m", m),))
    for at, sym, x, text in n.get("k") or []:
        yield from walk_cells(x, steps + (("k", at, sym, text),))
    if "len" in n:
        yield from walk_cells(n["len"], steps + (("len",),))


def show(root, steps):
    return root + "".join("." + s[1] if s[0] == "m" else ".length" if s[0] == "len" else "[%s]" % (s[3] if len(s) > 3 else s[1],) for s in steps)


# ── 한 함수 ──────────────────────────────────────────────────
def termination(ex, rec):
    t = (rec.get("result") or {}).get("termination") or {}
    dead = not rec["exit"]["reached"] or rec["exit"]["bottom"]
    if ex["kind"] == "normal":
        return ("unreachable" if dead else "ok"), None
    if dead:                                          # 엔진은 늘 되돌림이라 한다 — 실제도 되돌림이지만 같은 까닭인지는 모른다
        return "ok", "엔진은 늘 되돌림"
    if t.get("revert_reach") or t.get("mode") in ("both", "revert_only", "none"):
        return "ok", None
    if t.get("unknown"):
        return "na", "엔진이 종료를 모름으로 표시"
    if ex["kind"] == "panic":
        return "not_modelled", "패닉 " + str(ex.get("panic_code"))
    if ex.get("cause") != "target":
        return "not_modelled", "원인 " + str(ex.get("cause"))
    return "never_reverts", (ex.get("revert_location") or {}).get("kind")


def engine_sites(rec, fname):
    """엔진이 되돌림이 있을 수 있다고 본 자리 {(함수 이름, 줄)}. termination.sources = "노드" 또는 "부른 자리#번호#계약.함수:노드"."""
    res, out = rec.get("result") or {}, set()
    cfgs = {None: res.get("cfg") or {}, **(res.get("callees") or {})}
    for s in (res.get("termination") or {}).get("sources") or []:
        key, _, u = s.rpartition(":")
        if any(n["id"] == s for n in cfgs[None].get("nodes") or []):
            key, u = "", s                            # 대상에 펼친 modifier 의 노드 이름에는 ":" 가 들어 있다(`onlyAMOS#0:…`)
        for n in (cfgs.get(key or None) or {}).get("nodes") or []:
            if n["id"] == u:
                o = n.get("origin") or {}
                out.add((o.get("modifier") or o.get("name") or (key.rsplit(".", 1)[-1] if key else fname), n["src_line"]))
    return out


def statements(a, loc):
    """기준 실행이 적은 되돌린 문장 → [(AST 노드, 끝 줄)]."""
    out = []
    for n in a.nodes.values():
        if n["nodeType"] == loc["kind"]:
            st, ln, fi = (int(x) for x in n["src"].split(":"))
            if a.src_file.get(fi) == loc["file"] and a.where(n)["line"] == loc["line"]:
                out.append((n, loc["line"] + a.texts[loc["file"]][st:st + ln].count(b"\n")))
    return out


def calls(n):
    """문장 안의 호출 노드(형변환 제외)."""
    if isinstance(n, dict):
        if n.get("nodeType") == "FunctionCall" and n.get("kind") == "functionCall":
            yield n
        for x in n.values():
            yield from calls(x)
    elif isinstance(n, list):
        for x in n:
            yield from calls(x)


def unmodelled(a, ex, ops):
    """엔진이 계산하지 않는 종류인, 컴파일러가 넣은 되돌림인가 → 사유 또는 None(= 지금처럼 틀림). 함수 이름이 아니라 기록으로 정한다(검증 세션, B-2026-12-15-142):
    되돌림 데이터가 비었고, INVALID 로 멈춘 것이 아니고, 되돌린 문장에 require·assert·revert 가 없고, 그 문장이 abi.decode 이거나 외부 호출의 반환값을 읽는다."""
    loc = ex.get("revert_location") or {}
    if ex.get("kind") != "revert" or (ex.get("return_data") or "0x") != "0x" or ex.get("error_string") is not None or not loc.get("line"):
        return None
    if any((ops or {}).get(g, {}).get("INVALID") for g in ("target", "other")):
        return None
    cand = statements(a, loc) if not str(loc.get("file")).startswith("__harness__") else []
    if len(cand) != 1:
        return None
    got = set()
    for f in calls(cand[0][0]):
        e = f["expression"]
        while e.get("nodeType") == "FunctionCallOptions":
            e = e["expression"]
        ty = e.get("typeDescriptions") or {}
        tid, ts = str(ty.get("typeIdentifier")), str(ty.get("typeString"))
        if e.get("nodeType") == "Identifier" and e.get("name") in ("require", "assert", "revert"):
            return None
        if tid.startswith("t_function_abidecode"):
            got.add("abi.decode 실패")
        elif tid.startswith("t_function_external_") and " returns (" in ts:
            got.add("외부 호출의 반환값 읽기 실패")
    return "컴파일러가 넣은 되돌림: " + "·".join(sorted(got)) if got else None


def revert_site(case, loc):
    """기준 실행이 되돌린 문장 → (감싼 함수·modifier 이름, 첫 줄, 끝 줄). 하네스가 private 을 고친 소스는 글자 위치가 어긋나 줄로 찾는다."""
    _, a, _, root, _ = unit(case["target"])
    if not loc or not loc.get("line") or str(loc.get("file")).startswith("__harness__"):
        raise Na("되돌린 문장을 모름")
    cand = statements(a, loc)
    if not cand:
        raise Na("되돌린 문장을 모름")
    x, hi = cand[0]
    while x is not None and x.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition"):
        x = a.parent.get(x["id"])
    return x.get("name") if x else None, loc["line"], hi


def revert_at(sites, site):
    """실제로 되돌린 자리가 엔진이 본 자리 안에 있는가."""
    if not sites:
        return "엔진이 자리를 안 남김"
    f, lo, hi = site
    return "같은 자리" if any(g == f and lo <= ln <= hi for g, ln in sites) else "같은 줄, 다른 이름" if any(lo <= ln <= hi for _, ln in sites) else "다른 자리"


def actual(a):
    return a[1].decode("utf-8", "replace")[:80] if a[0] == "str" else hex(a[1]) if a[0] in ("addr", "bytes") else str(a[1])


def top_why(entry, where, path, v, act, old):
    """모름의 까닭. entry = 들어올 때의 {경로: 모름인가}(기록의 tops, 첫 노드). 정밀도를 말할 때 뜻이 있는 것은 "계산이 모름이 됨" 뿐이다."""
    if where == "ret":
        return "반환값: 계산이 모름이 됨"
    if where == "rest":
        # 실제로 바뀐 칸인데 엔진은 그 배열·mapping 의 나머지 칸을 건드리지 않았다고 한다 — 담기는 하지만 사라진 쓰기일 수 있어 따로 센다
        return "실제로 바뀐 칸을 엔진은 건드리지 않음(요약)" if v.get("unwritten") else "요약 칸: 계산이 모름이 됨"
    if entry.get(path) or path not in entry and act == old:
        return "들어올 때부터 모름(입력을 비운 칸)"
    return "계산이 모름이 됨"


def put(out, where, path, v, act, old, self_addr):
    r, why = compare(v, act, self_addr)
    if r == "na":
        out["na"][why] += 1
        return
    out["n"][where + ":" + r] += 1
    out["v"][where + " " + path] = r
    tw = top_why(out["entry"], where, path, v, act, old) if r == "top" else None
    if tw:
        out["top"][tw] += 1
    moved = old is not None and act != old
    if moved:
        out["changed"][where + ":" + r] += 1
    out["_each"].append((where, path, r, moved, tw))
    if r == "wrong":
        ch = None if old is None else "spurious" if act == old else "lost" if compare(v, old, self_addr)[0] in ("exact", "wide") else "value"
        e = json.dumps(v, ensure_ascii=False)
        out["wrong"].append({"where": where, "path": path, "engine": e if len(e) < 300 else e[:300] + "…", "actual": actual(act),
                             "before": actual(old) if old else None, "change": ch, "note": why})


def state_values(lay, st, rec, self_addr, out, blind=(), names=()):
    trees, done = {}, set()
    unknown = lambda nm, slot, off: slot not in st.written and ((slot, off) in blind or nm in names and slot not in st.pre)
    for var in rec["exit"]["vars"]:
        nm = var["name"]
        if "." in nm:                                 # msg.sender 같은 전역
            continue
        if nm not in lay.roots:
            out["skip"]["constant" if var.get("const") else "배치에 없는 이름(immutable 등)"] += 1
            continue
        if nm in lay.dup:
            out["na"]["같은 이름의 상태변수가 둘"] += 1
            continue
        trees[nm] = t = tree(var["cells"])
        for steps, v in walk_cells(t):
            if any(s[0] == "k" and s[2] for s in steps):
                continue                              # 선택자 칸은 같은 칸의 다른 이름이다
            try:
                slot, off, tid = lay.roots[nm]
                where, beyond = "cell", False
                for s in steps:
                    if s[0] == "m":
                        slot, off, tid = lay.member(slot, tid, s[1])
                    elif s[0] == "len":
                        where = "len" if lay.kind(tid) == "dyn" else None
                    else:
                        x = scalar(s[1], self_addr)
                        if x is None:
                            raise Na("열쇠가 하나로 정해지지 않음")
                        beyond = beyond or lay.kind(tid) == "dyn" and isinstance(x, int) and x >= st.post.get(slot, 0)
                        slot, off, tid = lay.index(slot, tid, x)
                if where is None or v.get("unwritten"):
                    continue
                if beyond:
                    out["skip"]["실제 길이 밖의 원소"] += 1
                    done |= {(slot, off + i) for i in range(int(lay.types[tid]["numberOfBytes"]) if where == "cell" else 32)}
                    continue
                if unknown(nm, slot, off if where == "cell" else 0):
                    raise Na("시작 값을 모르는 칸")
                if where == "len":
                    act, old, nb = ("int", st.post.get(slot, 0)), ("int", st.pre.get(slot, 0)), 32
                elif lay.kind(tid) in ("leaf", "bytes"):
                    act, old, nb = leaf(lay, st, slot, off, tid), leaf(lay, st, slot, off, tid, "pre"), int(lay.types[tid]["numberOfBytes"])
                    if lay.kind(tid) == "bytes" and st.post.get(slot, 0) & 1 | st.pre.get(slot, 0) & 1:
                        b = KEC(U(slot))
                        done |= {(b + i, j) for i in range((max(len(act[1]), len(old[1])) + 31) // 32) for j in range(32)}
                else:
                    raise Na("엔진 값이 칸으로 나뉘지 않음")
            except Na as e:
                out["na"][str(e)] += 1
                continue
            done |= {(slot, off + i) for i in range(nb)}
            put(out, where, show(nm, steps), v, act, old, self_addr)
    # 실제로 바뀌었는데 위에서 이름이 나오지 않은 칸
    diff = lambda s: st.post[s] ^ st.pre.get(s, 0)
    left = {s for s in st.changed if any(diff(s) >> (8 * i) & 0xff and (s, i) not in done for i in range(32))}
    found = {}
    for more in (False, True):                        # 기록에 나온 값만으로 먼저, 못 찾은 것이 남으면 작은 정수와 이웃 값까지
        miss = left - set(found)
        if miss:
            found.update(name_slots(lay, miss, pool(rec, st, self_addr, more)))
    seen = set()
    for s in sorted(left):
        if s not in found:
            out["na"]["바뀐 칸의 이름을 못 찾음"] += 1
            out["unnamed"].append(hex(s))
        for nm, steps, base, off, tid in found.get(s, ()):
            if (nm, steps) in seen or (base, off) in done:
                continue
            if tid and lay.kind(tid) == "leaf" and not diff(s) >> (8 * off) & ((1 << (8 * int(lay.types[tid]["numberOfBytes"]))) - 1):
                continue                              # 한 slot 에 묶인 다른 변수
            seen.add((nm, steps))
            if outside(lay, st, nm, steps):
                out["skip"]["실제 길이 밖의 원소"] += 1
                continue
            try:
                if nm not in trees:
                    raise Na("같은 이름의 상태변수가 둘" if nm in lay.dup else "엔진 기록에 변수 없음")
                v = lookup(trees[nm], steps, self_addr)
                act, old = (leaf(lay, st, base, off, tid), leaf(lay, st, base, off, tid, "pre")) if tid else (("int", st.post[s]), ("int", st.pre.get(s, 0)))
            except Na as e:
                out["na"]["바뀐 칸: " + str(e)] += 1
                continue
            put(out, "rest", show(nm, steps), v, act, old, self_addr)


def outside(lay, st, nm, steps):
    """끝난 뒤의 길이를 벗어난 동적 배열 원소인가(pop·delete 가 0 으로 지운 자리 — 읽을 수 없는 칸)."""
    slot, off, tid = lay.roots[nm]
    for s in steps:
        if s[0] == "len":
            return False
        if s[0] == "k" and lay.kind(tid) == "dyn" and s[1] >= st.post.get(slot, 0):
            return True
        slot, off, tid = lay.member(slot, tid, s[1]) if s[0] == "m" else lay.index(slot, tid, s[1])
    return False


def pool(rec, st, self_addr, more):
    """이름 찾기에 쓸 열쇠 후보(정수). 기록·storage 에 나온 값에서만 모은다."""
    p = {0, 1, self_addr}
    for var in rec["exit"]["vars"]:
        for path, v in var["cells"]:
            for x in [v] + [s.get("at") for s in path if "k" in s]:
                y = scalar(x, self_addr)
                y = y if not isinstance(y, tuple) else y[1] if y[0] == "b" else None
                if y is not None:
                    p.add(y)
    if more:
        p |= set(range(300)) | {y + i for y in p if y < 1 << 32 for i in (-1, 1)}
    for d in (st.pre, st.post):
        p |= set(d.values()) | {x & ((1 << 160) - 1) for x in d.values()}
    return sorted(p | set(rec.get("_keys") or ()))


def name_slots(lay, want, keys, budget=400000):
    """slot → [(변수, 걸음, 기준 slot, offset, 형식)]. 배열은 기준 slot 과의 거리로, mapping 은 열쇠 후보로 찾는다. 형식 None = 동적 배열의 길이."""
    found, used = collections.defaultdict(list), [0]

    def visit(nm, steps, slot, off, tid, depth):
        k, t = lay.kind(tid), lay.types[tid]
        if k in ("leaf", "bytes"):
            if slot in want:
                found[slot].append((nm, steps, slot, off, tid))
            if k == "bytes":
                b = KEC(U(slot))
                for s in want:
                    if 0 <= s - b < 2048:
                        found[s].append((nm, steps, slot, 0, tid))   # 긴 문자열의 본문
        elif k == "struct":
            for m in t["members"]:
                visit(nm, steps + (("m", m["label"]),), slot + int(m["slot"]), int(m["offset"]), m["type"], depth)
        elif k in ("dyn", "arr"):
            et = lay.types[t["base"]]
            if k == "dyn" and slot in want:
                found[slot].append((nm, steps + (("len",),), slot, 0, None))
            b, nb = KEC(U(slot)) if k == "dyn" else slot, int(et["numberOfBytes"])
            per, size = (32 // nb, 1) if nb <= 16 else (1, (nb + 31) // 32)
            lim = 1 << 20 if k == "dyn" else (int(t["numberOfBytes"]) + 31) // 32
            near = {(s - b) // size for s in want if 0 <= s - b < lim}
            if lay.kind(t["base"]) in ("mapping", "dyn", "struct", "bytes"):
                near |= set(range(min(8, lim // size)))   # 안에 열쇠로만 닿는 칸이 있을 수 있다
            for q in sorted(near):
                for i in range(per):
                    s2, o2 = SP._elem_place(b, q * per + i, et)
                    visit(nm, steps + (("k", q * per + i),), s2, o2, t["base"], depth)
        elif depth < 4:
            kt = lay.types[t["key"]]
            if kt["encoding"] != "inplace":
                return
            lim = 1 << (8 * int(kt["numberOfBytes"]))
            ks = [x for x in keys if (x >= 0 or kt["label"].startswith("int")) and x < lim]
            if not ks or used[0] + len(ks) > budget:
                return
            used[0] += len(ks)
            for x, s2 in zip(ks, kec_many([lay.key_word(x, t["key"]) + U(slot) for x in ks])):
                visit(nm, steps + (("k", x),), s2, 0, t["value"], depth + 1)
    for nm, (slot, off, tid) in lay.roots.items():
        visit(nm, (), slot, off, tid, 0)
    return found


def return_values(rets, data, rec, self_addr, out):
    e = rec["exit"]
    if not rets:
        return
    if e["ret_count"] != len(rets) or len(e["ret"]) != len(rets):
        out["na"]["반환값 수가 다름"] += 1
        return
    b, q, leaves = bytes.fromhex(data[2:]), 0, []
    try:
        for i, t in enumerate(rets):
            leaves += [(i, p, v) for p, v in decode(t, b, q, 0)]
            q += width(t)
    except Na as x:
        out["na"][str(x)] += 1
        return
    trees = [None if c is None else tree(c) for c in e["ret"]]
    for i, p, act in leaves:
        try:
            if trees[i] is None:
                raise Na("엔진이 값을 안 남김")
            v = lookup(trees[i], p, self_addr)
        except Na as x:
            out["na"]["반환: " + str(x)] += 1
            continue
        put(out, "ret", show("ret%d" % i, p), v, act, None, self_addr)


def one(lay, rets, row, start, rec, addr1=False, sid=1):
    """한 함수의 비교. lay = Layout, rets = 반환 형식 목록 또는 Na, row = exec 행(+ _target), start = start_storage 의 출력, rec = 엔진 기록.
    sid = 엔진이 계약 자신에 쓰는 번호. addr1 = 상수 address(0x1) 에 닿는 함수 — sid 가 1 이면 번호 1 을 계약 자신과 0x1 로 한 번씩 읽어 합친다."""
    out = _one(lay, rets, row, start, rec, selfid.Own(int(row["_target"], 16), sid))
    if addr1 and sid == 1:
        out = overlap(out, _one(lay, rets, row, start, rec, selfid.Own(1)))
    del out["_each"]
    return out


def overlap(a, b):
    """두 읽기(a = 계약 자신, b = 0x1)의 합. 같으면 그대로, 갈리면 overlap(한쪽이라도 담을 때만). 한쪽 읽기에만 있는 칸은 틀림이면 틀림, 아니면 같은 slot 을 다른 이름으로 센 것이라 뺀다."""
    da, db = ({(x[0], x[1]): x for x in o["_each"]} for o in (a, b))
    c, each, bad = collections.Counter, [], {(w["where"], w["path"]): w for w in sorted(b["wrong"] + a["wrong"], key=lambda w: w["change"] != "spurious")}
    for q in [*da, *(q for q in db if q not in da)]:
        x, y = da.get(q), db.get(q)
        if x and y:
            r = x[2] if x[2] == y[2] else "overlap"
        elif (x or y)[2] == "wrong":
            r = "wrong"
        else:
            a["skip_values"]["주소 번호 1 의 한쪽 읽기에만 있는 칸"] += 1
            continue
        x = x or y
        each.append((*q, r, x[3], x[4] if r == "top" else None))
    a.update(_each=each, n=c(x[0] + ":" + x[2] for x in each), changed=c(x[0] + ":" + x[2] for x in each if x[3]), top=c(x[4] for x in each if x[4]),
             v={x[0] + " " + x[1]: x[2] for x in each}, wrong=[bad[x[0], x[1]] for x in each if x[2] == "wrong"])
    return a


def _one(lay, rets, row, start, rec, self_addr):
    pre, blind, names, lost = start
    c = collections.Counter
    out = {"n": c(), "changed": c(), "na": c(), "skip_values": c(), "wrong": [], "unnamed": [], "start_lost": lost, "changed_slots": 0, "v": {}, "top": c(), "_each": []}
    out["entry"] = (((rec.get("tops") or {}).get(((rec.get("result") or {}).get("cfg") or {}).get("entry"))) or {}).get("out") or {}
    out["skip"] = out["skip_values"]
    ex = row["exit"]
    out["term"], out["term_why"] = termination(ex, rec)
    ops = row.get("opcodes") or {}
    out["inner_revert"] = ex["kind"] == "normal" and sum((ops.get(g) or {}).get(o, 0) for g in ("target", "other") for o in ("REVERT", "INVALID")) > 0
    if ex["kind"] == "normal" and out["term"] == "ok":
        st = Storage(pre, row.get("sstore_seq"), row["_target"].lower())
        if st.bad:
            out["na"]["값이 없는 쓰기 기록"] += st.bad
        out["changed_slots"] = len(st.changed)
        state_values(lay, st, rec, self_addr, out, blind, names)
        if isinstance(rets, Na):
            out["na"][str(rets)] += 1
        else:
            return_values(rets, ex.get("return_data") or "0x", rec, self_addr, out)
    del out["skip"], out["entry"]                     # skip_values 는 남는다
    return out


# ── 자료 읽기 ────────────────────────────────────────────────
def case_files(dirs):
    for d in dirs:
        for p in sorted(pathlib.Path(d).rglob("*__B0.json")):
            if not any(x.startswith("_") for x in p.relative_to(d).parts[:-1]):
                yield p


_MAN, _U = {}, {}


def unit(target):
    if target not in _U:
        _U.clear()                                    # 한 타깃씩만 든다(메모리)
        SP._UNIT_CACHE.clear()
        if not _MAN:
            _MAN.update(json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"])
        u, man = SP.unit_of(target), _MAN[target]
        root = SP.NORM / man["id"]
        _U[target] = (u, AC.Ast(u.out, {r: (root / r).read_bytes() for r in man["files"]}), man, root, {})
    return _U[target]


def function_of(case):
    _, a, man, *_ = unit(case["target"])
    p = case["definition_id"].split("|")
    st, ln, _ = (int(x) for x in p[-1].split(":"))
    rel = next(r for r, o in man["files"].items() if o == p[-3])
    return a.find_function(rel, st, ln), rel


def layout_of(case, fd, rel):
    """대상 계약의 배치. storage 참조 인자는 하네스가 그 순서로 둔 상태변수 __s<i>(case_v2.harness_for) 이므로 같은 선언을 컴파일해 얻고 인자 이름으로 부른다."""
    u, a, man, root, memo = unit(case["target"])
    refs = [(i, p) for i, p in enumerate(fd["parameters"]["parameters"]) if p.get("storageLocation") == "storage" or " storage" in p["typeDescriptions"]["typeString"]]
    if not refs:
        lay, err = u.layout(case["contract"])
        if err:
            raise Na("배치 없음")
        return Layout(lay)
    if fd["id"] not in memo:
        decl = "".join("  %s internal __s%d;\n" % (re.sub(r"\b(struct|enum|contract|interface) ", "", re.sub(
            r"\s+storage(\s+(pointer|ref))?$", "", p["typeDescriptions"]["typeString"])), i) for i, p in refs)
        src = {r: (root / r).read_text(encoding="utf-8") for r in man["files"]}
        src["__cmp__.sol"] = "pragma solidity %s;\nimport \"%s\";\ncontract __Cmp {\n%s}\n" % (man["solc"], rel, decl)
        memo[fd["id"]] = SP.compile_unit(src, SP.SOLC_DIR / ("solc-%s.exe" % man["solc"]), "__cmp__.sol").layout("__Cmp")
    lay, err = memo[fd["id"]]
    if err or not lay:
        raise Na("storage 참조 인자의 배치를 못 얻음")
    L = Layout(lay)
    for i, p in refs:
        L.roots[p["name"]] = L.roots.pop("__s%d" % i)
    return L


def start_storage(case, lay, plan):
    """시작 storage. inject_plan 의 prestate 는 실행이 건드린 slot 만 담으므로 케이스에 적힌 값을 먼저 깔고 그 위에 prestate 를 얹는다.
    어느 쪽에도 없는 slot 은 0 이다(하네스는 케이스 밖 칸을 0 으로 둔다).
    → (slot → 값, 시작 값을 모르는 자리 {(slot, 바이트)}, 그런 변수 이름 {…}, 못 깐 줄 [경로]). 못 깐 줄이라도 실행이 건드려 prestate 에 있으면 안다."""
    mem, blind, names, lost = {}, set(), set(), []

    def lay_in(slot, off, nb, x):
        mem[slot] = mem.get(slot, 0) & ~(((1 << (8 * nb)) - 1) << (8 * off)) | (x & ((1 << (8 * nb)) - 1)) << (8 * off)

    def word(v, label):
        if isinstance(v, str) and v in case["addresses"]:
            h = case["addresses"][v]["hex"]
            return int(plan["target"] if v == "self" or not str(h).startswith("0x") else h, 16)
        n = re.fullmatch(r"bytes(\d+)", label)
        if n and isinstance(v, str):
            return int((v[2:] if v.startswith("0x") else v).ljust(2 * int(n.group(1)), "0"), 16)
        return int(v) if not isinstance(v, str) else int(v, 0)
    rows = [(x, x["storage"]) for x in case["state"] if x.get("storage")]
    for q in case["params"]:
        if q["name"] in lay.roots and q.get("fields"):
            for x in q["fields"]:
                try:
                    root, toks = SP._parse(x["path"])
                    slot, off, tid = lay.roots[root]
                    for k, t in toks:
                        if k == "member":
                            slot, off, tid = lay.member(slot, tid, t)
                        else:
                            b = re.fullmatch(r"bytes(\d+)", lay.types[lay.types[tid]["key"]]["label"]) if lay.kind(tid) == "mapping" else None
                            slot, off, tid = lay.index(slot, tid, ("b", word(t, b.group(0)), int(b.group(1))) if b else word(t, ""))
                    t = lay.types[tid]
                    rows.append((x, {"slot": hex(slot), "offset": off, "bytes": int(t["numberOfBytes"]), "type": t["label"]}))
                except (Na, SP.Unresolved, ValueError, KeyError):
                    lost.append(x["path"])
                    names.add(q["name"])
    for x in case["state"]:
        if not x.get("storage") and not x.get("immutable"):
            lost.append(x["path"])
            names.add(re.match(r"[\w$]*", x["path"]).group(0))
    for x, at in rows:
        try:
            v = x["value"] if x.get("value") is not None else x["length"]
            lay_in(int(at["slot"], 16), at["offset"], at["bytes"] if x.get("value") is not None else 32, word(v, at["type"]))
        except (KeyError, ValueError, TypeError):
            lost.append(x["path"])                    # 값을 수로 못 바꾼 줄(문자열 등)
            blind |= {(int(at["slot"], 16), at["offset"] + i) for i in range(at["bytes"])}
    touched = next((x.get("storage") for k, x in plan["prestate"].items() if k.lower() == plan["target"].lower()), None) or {}
    mem.update({int(k, 16): int(x, 16) for k, x in touched.items()})
    known = {int(k, 16) for k in touched}
    return {hex(k): hex(x) for k, x in mem.items()}, {b for b in blind if b[0] not in known}, names, lost


def case_keys(case):
    """이름 찾기의 열쇠 후보 가운데 케이스에서 오는 것: 주소·정수 값·bytes 값·블록 시각."""
    t = json.dumps([case["params"], case["state"]])
    return [int(x["hex"], 16) for x in case["addresses"].values() if str(x["hex"]).startswith("0x")] \
        + [int(x) for x in re.findall(r'"value": "?(\d+)\b(?!x)', t)] + [int(x, 16) for x in re.findall(r'"value": "0x([0-9a-fA-F]+)"', t)] \
        + [int(case["context"].get("block.timestamp", 0))]


def input_diff(case, e, inputs):
    """두 도구가 같은 입력으로 돌지 않은 표지 — 하네스가 케이스 값을 심지 못했거나(DECISIONS 27-3, INPUT_MISMATCH_RECORDS) 엔진에 들어가지 않은 입력이
    있다(inputs.unmatched. elements 열이 없는 옛 기록의 unmatched 는 들어간 원소 입력도 적으므로 보지 않는다). 틀림을 엔진 탓으로 셀 수 없다."""
    m = e.get("materialize") or {}
    return [k for k in ("unresolved", "cg2_unresolved", "context_unsupported", "immutable_missing") if m.get(k)] \
        + (["baseline_not_ready"] if (case.get("baseline") or {}).get("ready") is False else []) \
        + (["engine_unmatched"] if "elements" in inputs and inputs.get("unmatched") else [])


def returns_of(case, fd):
    a = unit(case["target"])[1]
    try:
        return [abi_type(a, p["typeName"]) for p in fd["returnParameters"]["parameters"]]
    except Na as e:
        return e


def stopped(e):
    """기준 실행이 값을 견줄 수 없게 멈춘 사유(없으면 None)."""
    for k, v in (e.get("H") or {}).items():
        if isinstance(v, dict) and v.get("ok") is False:
            return "기준 실행 %s:%s" % (k, v.get("reason") or v.get("stage") or v.get("error") or "")
    return None if (e.get("exit") or {}).get("kind") else "기준 실행 종료 없음"


def run(args):
    ex = {}
    for f in map(pathlib.Path, args.exec):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            ex[r["case_id"]] = (f.parent, r)
    rows, fulls = records(args.records)
    only = set(pathlib.Path(args.only).read_text(encoding="utf-8").split("\n")) if args.only else None
    out = pathlib.Path(args.out).resolve()
    sealed = REPO / "evaluation" / "baselines" / "sealed"
    if REPO in out.parents and sealed not in out.parents:
        sys.exit("결과에는 성공한 함수의 목록이 든다 — baselines/sealed/ 아래에만 쓴다")
    out.mkdir(parents=True, exist_ok=False)
    sids, sure = {str(pathlib.Path(d)): selfid.of(d) for d in args.records}, collections.Counter()
    res, ones = [], set((HERE / "addr1_defs.txt").read_text(encoding="utf-8").split("\n"))
    for p in case_files(args.cases):
        case = json.loads(p.read_text(encoding="utf-8"))
        if only is not None and case["definition_id"] not in only:
            continue
        cid = case["case_id"]
        r = {"case_id": cid, "definition_id": case["definition_id"], "completeness": case.get("completeness")}
        res.append(r)
        e, w = ex.get(cid), rows.get(cid)
        r["skip"] = "기준 실행 행 없음" if e is None else "엔진 기록 행 없음" if w is None else \
            "엔진 %s:%s" % (w["status"], w.get("error_type")) if w["status"] != "ok" else stopped(e[1])
        if r["skip"]:
            continue
        rec = json.loads(gzip.open(fulls[cid], "rt", encoding="utf-8").read())
        if rec["case_id"] != cid:
            sys.exit("기록이 다른 케이스의 것: " + cid)
        sid = sids[str(fulls[cid].parent.parent)]
        ev = selfid.seen(rec, sid)
        if ev is False:
            sys.exit("기록에 나온 자기 주소의 번호가 지문으로 정한 것(%d)과 다르다: %s" % (sid, cid))
        sure[sid, "기록에서 확인" if ev else "확인할 칸 없음"] += 1
        plan = json.loads((e[0] / e[1]["inject_plan"]["file"]).read_text(encoding="utf-8"))
        rd = (e[1]["exit"].get("return_data") or "0x")[2:]      # 해시로 만든 열쇠를 돌려주는 함수가 있다(queueTransaction 의 txHash)
        rec["_keys"] = case_keys(case) + [int(rd[i:i + 64], 16) for i in range(0, min(len(rd) // 64, 64) * 64, 64)]
        try:
            fd, rel = function_of(case)
            lay = layout_of(case, fd, rel)
            c = one(lay, returns_of(case, fd), {**e[1], "_target": plan["target"]}, start_storage(case, lay, plan), rec, case["definition_id"] in ones, sid)
            if c["term"] == "never_reverts" and (why := unmodelled(unit(case["target"])[1], e[1]["exit"], e[1].get("opcodes"))):
                c["term"], c["term_why"] = "not_modelled", why
        except Na as x:
            r["skip"] = str(x)
            continue
        r.update({k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in c.items()})
        if e[1]["exit"]["kind"] == "revert" and c["term"] == "ok":     # 종료는 맞지만 같은 까닭인가
            try:
                r["revert_at"] = revert_at(engine_sites(rec, fd.get("name")), revert_site(case, e[1]["exit"].get("revert_location")))
            except Na as x:
                r["revert_at"] = str(x)
        r["input_diff"] = input_diff(case, e[1], rec.get("inputs") or {})
        r.update(exit=e[1]["exit"]["kind"], held_lost=(w.get("held") or {}).get("lost"), unmatched=(rec.get("inputs") or {}).get("unmatched"))
        if len(res) % 200 == 0:
            print(len(res), "함수", flush=True)
    s = {**summary(res), "self_id": {"%d %s" % k: n for k, n in sorted(sure.items())}}
    (out / "rows.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res), encoding="utf-8", newline="\n")
    (out / "summary.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    # 구현 세션에 줄 수 있는 것: 틀림과 견줄 수 없음만. 맞은 함수는 적지 않는다
    (out / "for_impl.jsonl").write_text("".join(
        json.dumps({k: x[k] for k in ("case_id", "skip", "term", "term_why", "wrong", "na", "unnamed", "held_lost", "input_diff") if x.get(k)}, ensure_ascii=False) + "\n"
        for x in res if x["skip"] or problem(x) or x["na"]), encoding="utf-8", newline="\n")
    print(json.dumps(s, ensure_ascii=False, indent=1))


def records(dirs):
    """(case_id → 행, case_id → 기록 파일). 폭 0 의 record 행만."""
    rows, fulls = {}, {}
    for d in map(pathlib.Path, dirs):
        for l in open(d / "rows.jsonl", encoding="utf-8"):
            r = json.loads(l)
            if r.get("w") == 0 and r.get("mode") == "record":
                key = r.get("case_id") or json.loads(pathlib.Path(r["file"]).read_text(encoding="utf-8"))["case_id"]
                rows[key] = r
                fulls[key] = d / "full" / ("%s_w0.json.gz" % hashlib.sha1(key.encode("utf-8")).hexdigest()[:16])
    return rows, fulls


RANK = {"exact": 1, "wide": 2, "top": 3}              # 클수록 넓다. 틀림은 따로 본다


def diff(args):
    load = lambda d: {x["case_id"]: x for x in map(json.loads, open(pathlib.Path(d) / "rows.jsonl", encoding="utf-8"))}
    a, b = load(args.before), load(args.after)
    if set(a) != set(b):
        sys.exit("두 비교의 함수 집합이 다르다: 앞에만 %d, 뒤에만 %d" % (len(set(a) - set(b)), len(set(b) - set(a))))
    (ra, fa), (rb, fb) = records(args.records_before), records(args.records_after)
    same = {x for x in pathlib.Path(args.same).read_text(encoding="utf-8").split("\n") if x} if args.same else set()
    miss = same - {x["definition_id"] for x in a.values()}
    if miss:
        sys.exit("--same 목록에 비교 대상이 아닌 것 %d" % len(miss))
    ida, idb = ({k: sid for d in x for sid in [selfid.of(d)] for k in records([d])[0]} for x in (args.records_before, args.records_after))
    for x, ids in ((a, ida), (b, idb)):               # 값의 이름에 든 자기 주소의 번호를 맞춘다
        for k, r in x.items():
            if ids.get(k, 1) != 1:
                r["v"] = selfid.norm(r.get("v") or {}, ids[k])
                for w in r.get("wrong") or []:
                    w["path"] = selfid.norm(w["path"], ids[k])
    c, out, marked, moves = collections.Counter(), [], collections.Counter(), collections.Counter()
    state = lambda x: "견주지 않음" if x["skip"] else x["term"] if x["term"] != "ok" else "틀림" if x["wrong"] else "틀림 없음"
    for k in a:
        ok = [r.get(k, {}).get("status") == "ok" for r in (ra, rb)]
        val = None
        if all(ok):
            ea, eb = (selfid.norm(json.loads(gzip.open(f[k], "rt", encoding="utf-8").read())["exit"], i[k]) for f, i in ((fa, ida), (fb, idb)))
            val = ea != eb
        sa, sb, must = state(a[k]), state(b[k]), a[k]["definition_id"] in same
        c["%s → %s" % (sa, sb)] += 1
        if must:
            marked["값이 달라짐" if val else "그대로" if val is False else "한쪽 기록이 없음"] += 1
        va, vb = a[k].get("v") or {}, b[k].get("v") or {}
        move = collections.Counter("%s → %s" % (va[q], vb[q]) for q in set(va) & set(vb) if va[q] != vb[q])
        moves.update(move)
        wide = sorted(q for q in set(va) & set(vb) if RANK.get(vb[q], 0) > RANK.get(va[q], 9))
        wa, wb = ({(w["where"], w["path"]) for w in x.get("wrong") or []} for x in (a[k], b[k]))
        if val or sa != sb or wa != wb or ok[0] != ok[1] or wide:
            out.append({"case_id": k, "before": sa, "after": sb, "exit_changed": val, "must_be_same": must,
                        "new_error": rb.get(k, {}).get("error_type") or rb.get(k, {}).get("status") if ok[0] and not ok[1] else None, "wider": wide, "moves": dict(move),
                        "wrong_gone": sorted(map(list, wa - wb)), "wrong_new": sorted(map(list, wb - wa))})
    s = {"functions": len(a), "state": dict(c.most_common()), "exit_changed": sum(bool(x["exit_changed"]) for x in out),
         "new_wrong": sum(bool(x["wrong_new"]) for x in out), "wrong_gone": sum(bool(x["wrong_gone"]) for x in out),
         "new_error": sum(bool(x["new_error"]) for x in out), "wider_functions": sum(bool(x["wider"]) for x in out), "value_moves": dict(moves.most_common()),
         "must_be_same": dict(marked)}
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps({"summary": s, "changed": out}, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(s, ensure_ascii=False, indent=1))
    sys.exit(bool(s["new_wrong"] or s["new_error"] or marked["값이 달라짐"] or marked["한쪽 기록이 없음"]))


def problem(x):
    return bool(x["wrong"]) or x["term"] in ("unreachable", "never_reverts")


def summary(res):
    c = collections.Counter
    top = lambda it: dict(c(it).most_common())
    cmp_ = [x for x in res if not x["skip"]]
    add = lambda k: dict(sum((c(x[k]) for x in cmp_), c()).most_common())
    lost = lambda a, b: sum(bool(x["held_lost"]) == a and bool(x["wrong"]) == b for x in cmp_)
    return {"functions": len(res), "compared": len(cmp_), "not_compared": top(x["skip"] for x in res if x["skip"]),
            "term": top(x["term"] + (":" + str(x["term_why"]) if x["term_why"] else "") for x in cmp_),
            "revert_at": top(x["revert_at"] + (" (엔진은 늘 되돌림)" if x["term_why"] else "") for x in cmp_ if x.get("revert_at")),
            # 앞의 둘은 두 도구의 입력이 같았던 함수만. 입력이 달랐던 함수는 따로 낸다
            "functions_wrong": sum(bool(x["wrong"]) for x in cmp_ if not x["input_diff"]), "functions_problem": sum(problem(x) for x in cmp_ if not x["input_diff"]),
            "input_diff": {"functions": sum(bool(x["input_diff"]) for x in cmp_), "wrong": sum(bool(x["wrong"]) for x in cmp_ if x["input_diff"]),
                           "problem": sum(problem(x) for x in cmp_ if x["input_diff"]), "why": top(k for x in cmp_ for k in x["input_diff"])},
            # 값 비교가 하나도 없던 정상 종료 — 성공으로 세면 안 된다. changed = 실제로 바뀐 storage 칸이 있는 것
            "no_value_compared": top(("바뀐 칸 있음" if x["changed_slots"] else "바뀐 칸 없음") + (", 모두 견줄 수 없음" if x["na"] else ", 견줄 값이 없음")
                                     for x in cmp_ if x["exit"] == "normal" and x["term"] == "ok" and not x["n"]),
            "start_lost": {"functions": sum(bool(x["start_lost"]) for x in cmp_), "rows": sum(len(x["start_lost"]) for x in cmp_)},
            "functions_with_na": sum(bool(x["na"]) for x in cmp_), "values": add("n"), "top_why": add("top"), "values_changed": add("changed"), "na": add("na"),
            "skip_values": add("skip_values"), "wrong_change": top("%s %s" % (w["where"], w["change"]) for x in cmp_ for w in x["wrong"]),
            "addr1_overlap": {"functions": sum(any(r == "overlap" for r in x["v"].values()) for x in cmp_), "values": sum(r == "overlap" for x in cmp_ for r in x["v"].values())},
            "inner_revert": sum(x["inner_revert"] for x in cmp_), "inner_revert_wrong": sum(x["inner_revert"] and bool(x["wrong"]) for x in cmp_),
            "held_lost_vs_wrong": {"둘 다": lost(True, True), "lost 만": lost(True, False), "틀림만": lost(False, True), "둘 다 깨끗함": lost(False, False)}}


def slots(args):
    """케이스 state 줄의 경로를 이 파일의 계산으로 다시 풀어 적힌 slot·offset 과 견준다."""
    n, bad, skip = 0, [], collections.Counter()
    for p in case_files(args.cases):
        case = json.loads(p.read_text(encoding="utf-8"))
        rows = [x for x in case.get("state") or [] if x.get("storage")]
        if not rows:
            continue
        L = Layout(unit(case["target"])[0].layout(case["contract"])[0])
        for x in rows:
            root, toks = SP._parse(x["path"])
            slot, off, tid = L.roots[root]
            try:
                for k, t in toks:
                    if k == "member":
                        if not (t == "length" and L.kind(tid) == "dyn"):
                            slot, off, tid = L.member(slot, tid, t)
                        continue
                    m = re.fullmatch(r"bytes(\d+)", L.types[L.types[tid]["key"]]["label"]) if L.kind(tid) == "mapping" else None
                    if t in case["addresses"]:
                        key = int(case["addresses"][t]["hex"], 16)
                    elif t.startswith('"'):
                        key = ("s", json.loads(t))
                    elif t in ("true", "false"):
                        key = int(t == "true")
                    elif m:
                        key = ("b", int((t[2:] if t.lower().startswith("0x") else t).ljust(2 * int(m.group(1)), "0"), 16), int(m.group(1)))
                    else:
                        key = int(t, 0)
                    slot, off, tid = L.index(slot, tid, key)
            except (Na, ValueError) as e:
                skip[str(e)[:60]] += 1
                continue
            n += 1
            if "0x%064x" % slot != x["storage"]["slot"] or off != x["storage"]["offset"]:
                bad.append((case["case_id"], x["path"]))
    print(json.dumps({"같은 칸": n - len(bad), "다른 칸": len(bad), "못 푼 칸": dict(skip), "예": bad[:5]}, ensure_ascii=False))
    sys.exit(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("run", "diff", "slots"))
    ap.add_argument("--cases", nargs="+")
    ap.add_argument("--exec", nargs="+")
    ap.add_argument("--records", nargs="+")
    ap.add_argument("--out")
    ap.add_argument("--only")
    for x in ("--before", "--after", "--same", "--json"):
        ap.add_argument(x)
    ap.add_argument("--records-before", nargs="+")
    ap.add_argument("--records-after", nargs="+")
    a = ap.parse_args()
    need = {"run": ("cases", "exec", "records", "out"), "diff": ("before", "after", "records_before", "records_after"), "slots": ("cases",)}[a.mode]
    if any(getattr(a, x) is None for x in need):
        ap.error("필요한 인자: " + " ".join("--" + x.replace("_", "-") for x in need))
    {"run": run, "diff": diff, "slots": slots}[a.mode](a)


if __name__ == "__main__":
    main()
