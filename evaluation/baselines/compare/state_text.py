# -*- coding: utf-8 -*-
"""엔진 기록의 노드에 글로 적힌 값을 compare_values.py 가 받는 구조로 바꾼다(STATEMENT_VALUES_DESIGN.md 6 절). 글의 규칙은 RecordManager._serialize_val·_flatten_var 와 engine_api._serialize_node_state.
  name(글)        → (뿌리, 걸음). 걸음 = {"m": 이름} · {"k": 글, "at": 값, "sym": 선택자인가} · {"rest": 1}
  value(글, 형식) → 값. 형식 = (kind, bits) 또는 None(글에는 폭이 없다. 폭은 선언에서 온다). enum 은 ("enum", [멤버 …])
읽지 못하면 Unread 를 낸다(모름으로 바꾸지 않는다).
usage(저장소 뿌리): state_text.py check   출구 노드의 글과 구조가 모두 있는 기록(850 × 값 1·3·5 개)에서 글을 읽은 것이 구조와 같은가. 수만 낸다"""
import collections, gzip, json, pathlib, re, sys


class Unread(Exception):
    pass


HEX = lambda x: x.strip() if x.strip().startswith("0x") else hex(int(x))      # 1000 보다 작은 bytes 는 10 진수로 적힌다(Domain/BytesSet.__str__)
KEYWORD = re.compile(r"(?:address|AddressSet)\(\{(\d+(?:, \d+)*)\}\)"); BYTES = re.compile(r"BytesSet\(\{(.*)\}, size=(\d+)\)"); IV = re.compile(r"\[(-?\d+|-inf),(-?\d+|inf)\]"); LEN = re.compile(r"array\(len=(.*)\)")


def key(t):
    """열쇠의 글 → (값, 선택자인가)."""
    if re.fullmatch(r"-?\d+", t): return {"iv": [t, t]}, False
    if m := KEYWORD.fullmatch(t): return {"addr": [int(x) for x in m[1].split(", ")], "top": False}, False
    if m := BYTES.fullmatch(t): return {"bytes": [HEX(x) for x in m[1].split(",")], "size": int(m[2]), "top": False}, False
    if m := IV.fullmatch(t): return {"iv": [m[1], m[2]]}, False
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'": return {"text": t}, False
    if re.match(r"[A-Za-z]*Set\(|address\(\{", t) or t[:1] in "[⊤⊥{": raise Unread("열쇠 " + t[:60])      # 값의 꼴인데 읽지 못함 — 선택자로 넘기지 않는다(B-245)
    return {"text": t}, True                              # 변수나 식의 글 = 선택자 칸


def name(t):
    """`m[address({65537})].f[*]` → ("m", 걸음들). `msg.sender`·`address(this).balance` 같은 전역은 뿌리 하나."""
    if re.match(r"(msg|block|tx)\.|address\(this\)", t): return t, []
    m = re.match(r"[A-Za-z_$][\w$]*", t)
    if not m: raise Unread("이름 " + t[:60])
    root, i, out = m[0], m.end(), []
    while i < len(t):
        if t[i] == ".":
            m = re.compile(r"[A-Za-z_$][\w$]*").match(t, i + 1)
            if not m: raise Unread("이름 " + t[:60])
            out.append({"m": m[0]}); i = m.end()
        elif t[i] == "[":
            d, j, q = 1, i + 1, None
            while j < len(t) and d:
                c = t[j]
                if q: q = None if c == q else q
                elif c in "\"'": q = c
                else: d += {"[": 1, "]": -1}.get(c, 0)
                j += 1
            if d: raise Unread("이름 " + t[:60])
            k = t[i + 1:j - 1]; i = j
            if k == "*": out.append({"rest": 1})
            else: at, sym = key(k); out.append({"k": k, "at": at, "sym": sym})
        else: raise Unread("이름 " + t[:60])
    return root, out


def value(t, ty=None):
    kind, bits = ty or (None, None)
    if kind == "enum":
        m = re.fullmatch(r"(⊤?)\{(\w+)\.\.(\w+)\}", t); one = t if t in bits else None
        if one: return {"iv": [str(bits.index(one))] * 2, "kind": "uint", "bits": 8}
        if m and m[2] in bits and m[3] in bits: return {"iv": [str(bits.index(m[2])), str(bits.index(m[3]))], "kind": "uint", "bits": 8} if not m[1] else {"iv": ["0", "255"], "kind": "uint", "bits": 8}
    if t == "⊥": return {"iv": None, "kind": kind, "bits": bits, "bottom": True}
    if m := IV.fullmatch(t): return {"iv": [m[1], m[2]], "kind": kind, "bits": bits, "bottom": False}
    if t == "address(⊤)": return {"addr": [], "top": True}
    if t == "address(⊥)": return {"addr": [], "top": False}
    if m := KEYWORD.fullmatch(t): return {"addr": [int(x) for x in m[1].split(", ")], "top": False}
    if m := BYTES.fullmatch(t): return {"bytes": [HEX(x) for x in m[1].split(",")], "size": int(m[2]), "top": False}
    if m := re.fullmatch(r"BytesSet\((⊤|⊥), size=(\d+)\)", t): return {"bytes": [], "size": int(m[2]), "top": m[1] == "⊤"}
    if t == "None": return {"text": None}
    if t.startswith("→ "): return {"ref": t[2:]}
    if m := LEN.fullmatch(t): return {"len": value(m[1], ("uint", 256))}
    if re.fullmatch(r"⊤?\{\w+\.\.\w+\}", t): raise Unread("enum 의 멤버를 모름")
    return {"text": t}


def text_of(path):
    return "".join("." + s["m"] if "m" in s else "[*]" if "rest" in s else "[%s]" % s["k"] for s in path)


def norm(v):
    """견줄 때 쓰는 꼴: 폭과 종류는 글에 없으므로 뺀다."""
    if v.get("iv", 0) != 0: return "iv", None if v["iv"] is None else tuple(v["iv"])
    if "addr" in v: return "addr", tuple(sorted(v["addr"])), bool(v.get("top"))
    if "bytes" in v: return "bytes", tuple(sorted(int(x, 16) for x in v["bytes"])), v["size"], bool(v.get("top"))
    return "text", v.get("text")


def check():
    B = pathlib.Path(__file__).resolve().parents[1]; S = B / "sealed/records"; T = json.loads((S / "range_exec/targets.json").read_text(encoding="utf-8")); import hashlib; n, bad, ex = collections.Counter(), collections.Counter(), []
    for t in T:
        h = hashlib.sha1(t["case_id"].encode()).hexdigest()[:16]
        for w, d in ((0, "post20"), (1, "range_iq"), (2, "range_iq")):
            r = json.load(gzip.open(S / d / t["chunk"] / "full" / f"{h}_w{w}.json.gz", "rt", encoding="utf-8")); cfg = r["result"]["cfg"]
            for q in cfg["nodes"]:
                for st in (q["state"], q["in_state"]):
                    for k, v in (st or {}).items():
                        n["모든 노드의 칸"] += 1
                        try: root, p = name(k)
                        except Unread: bad["이름을 못 읽음"] += 1; continue
                        if k != root + text_of(p): bad["이름을 되돌리면 다름"] += 1
                        try: x = value(v)
                        except Unread: bad["enum(멤버를 주지 않아 읽지 않음)"] += 1; continue
                        if "text" in x: bad["글로만 남음: " + re.sub(r"\d+", "9", re.sub(r"symbol_.*", "symbol_", re.sub(r"'.*'|\".*\"", "글", v)))[:40]] += 1
            st = next(q for q in cfg["nodes"] if q["id"] == cfg["exit"])["state"]
            for var in r["exit"]["vars"]:
                for path, v in var["cells"]:
                    if any("len" in s for s in path) or v.get("unwritten") or "ref" in v: continue
                    k = var["name"] + text_of(path); n["출구의 칸"] += 1
                    for s, (root, p) in ((s, name(k)) for s in (path,)):      # 열쇠의 종류(값·선택자)와 값이 구조와 같은가(B-245: 이것을 보지 않아 AddressSet 꼴을 놓쳤다)
                        for a, b in zip(s, p):
                            if "k" in a: n["열쇠"] += 1; x, y = norm(a["at"]), norm(b["at"]); z = bool(a.get("sym")) == bool(b["sym"]) and (b["sym"] or x == y); bad["열쇠가 구조와 다름 %s" % re.sub(r"\d+", "9", str((a["k"], a["at"], a.get("sym"))))[:100]] += not z
                    if k not in st:
                        pre = [var["name"] + text_of(path[:i]) for i in range(len(path))]; why = "요약 칸(글에는 바뀐 때만 있음)" if any("rest" in s for s in path) else "모름인 원소를 배열 하나로 적음" if any(str(st.get(p, "")).startswith("array(len") for p in pre) else "글에 없음"; n[why] += 1
                        if why == "글에 없음" and len(ex) < 8: ex.append([k[:80], str(v)[:120], [z for z in st if z.startswith(var["name"])][:4]])
                        continue
                    
                    try: a = norm(value(st[k]))
                    except Unread: n["enum(멤버를 주지 않아 읽지 않음)"] += 1; continue
                    b = norm(v); n["같음" if a == b else "다름"] += 1
                    if a != b: bad["다름 %s / %s" % (re.sub(r"\d+", "9", str(st[k]))[:40], re.sub(r"\d+", "9", str(v))[:60])] += 1
    print(dict(n)); print(bad.most_common(30)); print(ex)


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); check()
