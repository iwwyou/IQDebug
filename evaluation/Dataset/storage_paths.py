# -*- coding: utf-8 -*-
"""(2026-12-02, P1-4) 케이스의 storage 경로 → 실제 storage 위치(slot·offset·타입) — baseline 이 같은 입력을 심을 수 있는지 확인하고,
그 위치를 케이스에 붙여 baseline 하네스가 그대로 쓰게 한다(`CASE_SCHEMA.md` §3 `storage`).

- storage layout = 정규화본(`norm_sources/<id>/`)을 기록된 solc 로 컴파일한 `storageLayout`(optimizer off — compile_survey 와 같은 설정).
- 경로 문법 = 케이스 `state[].path`: `이름`, `[키]`, `.필드` 의 조합. 키 = 정수 십진수 / 주소 별칭(`sender`·`zero`·`aN`) / `0x…`(bytesN) / `true`·`false`.
- Solidity storage 규칙: 값 타입 압축(offset), struct 멤버 상대 slot, 정적 배열 압축, 동적 배열 = keccak(slot) 부터, `.length`·배열 자체 = 그 slot,
  mapping = keccak(pad32(키) ‖ slot). 동적 bytes·string 키, `self`(배포 주소 — 생성 시점에 모름)는 풀지 않고 사유를 남긴다.
- keccak256 은 순수 파이썬(외부 패키지 없음). `cast index` 와 대조한 회귀는 `temp/test_storage_paths.py`.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess

DS = pathlib.Path(__file__).resolve().parent
REPO = DS.parent.parent
NORM = DS / "norm_sources"
SOLC_DIR = REPO / "evaluation" / "solc"

# ─────────────────────────── keccak256 (Keccak-f[1600], rate 136, 패딩 0x01…0x80) ───────────────────────────
_RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000, 0x000000000000808B,
       0x0000000080000001, 0x8000000080008081, 0x8000000000008009, 0x000000000000008A, 0x0000000000000088,
       0x0000000080008009, 0x000000008000000A, 0x000000008000808B, 0x800000000000008B, 0x8000000000008089,
       0x8000000000008003, 0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
       0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
_ROT = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61], [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]
_M = (1 << 64) - 1


def _rol(x, n):
    n %= 64
    return ((x << n) | (x >> (64 - n))) & _M if n else x


def _f(A):
    for rc in _RC:
        C = [A[x][0] ^ A[x][1] ^ A[x][2] ^ A[x][3] ^ A[x][4] for x in range(5)]
        D = [C[(x - 1) % 5] ^ _rol(C[(x + 1) % 5], 1) for x in range(5)]
        A = [[A[x][y] ^ D[x] for y in range(5)] for x in range(5)]
        B = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                B[y][(2 * x + 3 * y) % 5] = _rol(A[x][y], _ROT[x][y])
        A = [[B[x][y] ^ ((~B[(x + 1) % 5][y]) & B[(x + 2) % 5][y]) for y in range(5)] for x in range(5)]
        A[0][0] ^= rc
    return A


def keccak256(data: bytes) -> bytes:
    rate = 136
    msg = bytearray(data)
    msg.append(0x01)
    while len(msg) % rate:
        msg.append(0)
    msg[-1] |= 0x80
    A = [[0] * 5 for _ in range(5)]
    for off in range(0, len(msg), rate):
        blk = msg[off:off + rate]
        for i in range(rate // 8):
            x, y = i % 5, i // 5
            A[x][y] ^= int.from_bytes(blk[8 * i:8 * i + 8], "little")
        A = _f(A)
    out = b"".join(A[i % 5][i // 5].to_bytes(8, "little") for i in range(4))
    return out


def _u256(n: int) -> bytes:
    return (n % (1 << 256)).to_bytes(32, "big")


# ─────────────────────────── storage layout ───────────────────────────
_LAYOUT_CACHE: dict = {}


def compile_layout(sources: dict, solc: str, contract: str, entry: str | None = None):
    """소스 묶음 → (그 컨트랙트의 storageLayout, 오류|None)."""
    req = {"language": "Solidity", "sources": {k: {"content": v} for k, v in sources.items()},
           "settings": {"optimizer": {"enabled": False}, "metadata": {"bytecodeHash": "none"},
                        "outputSelection": {"*": {"*": ["storageLayout"]}}}}
    try:
        p = subprocess.run([str(solc), "--standard-json"], input=json.dumps(req).encode("utf-8"), capture_output=True, timeout=600)
        out = json.loads(p.stdout.decode("utf-8", "replace"))
    except Exception as e:                                   # noqa: BLE001
        return None, "solc 실패: %s" % str(e)[:120]
    errs = [e for e in out.get("errors", []) if e.get("severity") == "error"]
    if errs:
        return None, "컴파일 오류: " + errs[0].get("message", "")[:150]
    cands = [(f, cs[contract]) for f, cs in out.get("contracts", {}).items() if contract in cs]
    cands.sort(key=lambda fc: fc[0] != entry)                # 타깃 파일의 컨트랙트를 먼저
    return (cands[0][1].get("storageLayout"), None) if cands else (None, "컨트랙트 `%s` 가 없다" % contract)


def storage_layout(target: str, contract: str):
    """(storageLayout dict, 오류 문자열|None). 정규화본 전체를 기록된 solc 로 컴파일해 그 컨트랙트의 layout(타깃·컨트랙트별 캐시)."""
    key = (target, contract)
    if key not in _LAYOUT_CACHE:
        man = json.loads((NORM / "manifest.json").read_text(encoding="utf-8"))["targets"].get(target)
        if man is None:
            _LAYOUT_CACHE[key] = (None, "norm_sources 에 없는 타깃")
        else:
            root = NORM / man["id"]
            sources = {rel: (root / rel).read_text(encoding="utf-8") for rel in man["files"]}
            _LAYOUT_CACHE[key] = compile_layout(sources, SOLC_DIR / ("solc-%s.exe" % man["solc"]), contract, man.get("entry"))
    return _LAYOUT_CACHE[key]


# ─────────────────────────── 경로 → 위치 ───────────────────────────
class Unresolved(Exception):
    pass


_TOK = re.compile(r"\.([A-Za-z_$][A-Za-z0-9_$]*)|\[([^\[\]]*)\]")


def _parse(path: str):
    m = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)", path)
    if not m:
        raise Unresolved("경로 문법")
    root, rest, toks = m.group(1), path[m.end():], []
    pos = 0
    for t in _TOK.finditer(rest):
        if t.start() != pos:
            raise Unresolved("경로 문법")
        toks.append(("member", t.group(1)) if t.group(1) else ("index", t.group(2)))
        pos = t.end()
    if pos != len(rest):
        raise Unresolved("경로 문법")
    return root, toks


def _key_word(text: str, ktype: dict, addresses: dict) -> bytes:
    """mapping 키 → 32 바이트(abi 값 타입 패딩)."""
    label = ktype.get("label", "")
    t = text.strip()
    if ktype.get("encoding") != "inplace":
        raise Unresolved("동적 bytes·string 키")
    if label.startswith("address") or label.startswith("contract ") or label.startswith("interface "):
        if t in addresses:
            h = addresses[t].get("hex")
            if not isinstance(h, str) or not h.startswith("0x"):
                raise Unresolved("배포 주소(`%s`)가 키 — 실행 때 정해진다" % t)
            return _u256(int(h, 16))
        if re.fullmatch(r"0x[0-9a-fA-F]+|\d+", t):
            return _u256(int(t, 0))
        raise Unresolved("주소 키 `%s`" % t)
    if label == "bool":
        if t in ("true", "false"):
            return _u256(1 if t == "true" else 0)
        raise Unresolved("bool 키 `%s`" % t)
    m = re.fullmatch(r"bytes(\d+)", label)
    if m:
        h = t[2:] if t.lower().startswith("0x") else t
        if not re.fullmatch(r"[0-9a-fA-F]*", h) or len(h) > 2 * int(m.group(1)):
            raise Unresolved("bytes 키 `%s`" % t)
        return bytes.fromhex(h.ljust(64, "0"))                # bytesN 키는 왼쪽 정렬(오른쪽 0)
    if re.fullmatch(r"-?\d+|0x[0-9a-fA-F]+", t):
        return _u256(int(t, 0))                               # 정수·enum(음수는 2 의 보수)
    raise Unresolved("키 `%s` 를 구체값으로 바꿀 수 없다" % t)


def _elem_place(base_slot: int, i: int, etype: dict):
    nb = int(etype["numberOfBytes"])
    if nb <= 16:
        per = 32 // nb
        return base_slot + i // per, (i % per) * nb
    return base_slot + i * ((nb + 31) // 32), 0


def resolve(layout: dict, path: str, addresses: dict) -> dict:
    """경로 → {"slot": "0x…", "offset": 바이트, "type": 타입 label, "bytes": 크기}. 못 풀면 Unresolved."""
    types = layout.get("types") or {}
    root, toks = _parse(path)
    ent = next((e for e in layout.get("storage", []) if e["label"] == root), None)
    if ent is None:
        raise Unresolved("상태변수 `%s` 가 layout 에 없다(상속·immutable·constant?)" % root)
    slot, off, tid = int(ent["slot"]), int(ent["offset"]), ent["type"]
    for kind, x in toks:
        t = types[tid]
        enc = t.get("encoding")
        if kind == "member":
            if x == "length" and enc in ("dynamic_array",):
                tid = "t_uint256"
                off = 0
                continue
            mem = next((m for m in (t.get("members") or []) if m["label"] == x), None)
            if mem is None:
                raise Unresolved("멤버 `%s` 가 `%s` 에 없다" % (x, t.get("label")))
            slot, off, tid = slot + int(mem["slot"]), int(mem["offset"]), mem["type"]
        else:
            if enc == "mapping":
                kw = _key_word(x, types[t["key"]], addresses)
                slot = int.from_bytes(keccak256(kw + _u256(slot)), "big")
                off, tid = 0, t["value"]
            elif enc in ("inplace", "dynamic_array") and "base" in t:
                if not re.fullmatch(r"\d+", x.strip()):
                    raise Unresolved("배열 index `%s` 가 정수가 아니다" % x)
                i = int(x)
                et = types[t["base"]]
                base = slot if enc == "inplace" else int.from_bytes(keccak256(_u256(slot)), "big")
                slot, off = _elem_place(base, i, et)
                tid = t["base"]
            else:
                raise Unresolved("`%s` 는 index 할 수 없는 타입(%s)" % (x, t.get("label")))
    t = types.get(tid, {})
    return {"slot": "0x%064x" % (slot % (1 << 256)), "offset": off, "type": t.get("label", tid),
            "bytes": int(t.get("numberOfBytes", 32)), "encoding": t.get("encoding")}


def annotate_case(case: dict) -> dict:
    """케이스의 state 줄·storage 참조 파라미터 위치에 `storage` 를 붙인다. → 요약 {"resolved", "unresolved": [(경로, 사유)], "error"}."""
    layout, err = storage_layout(case["target"], case["contract"])
    summ = {"resolved": 0, "unresolved": [], "error": err}
    if layout is None:
        return summ
    addrs = case.get("addresses") or {}

    def one(holder, path_key):
        p = holder.get(path_key)
        if not p:
            return
        if holder.get("path_expr"):
            summ["unresolved"].append((p, "키가 식이다(path_expr)"))
            holder["storage_unresolved"] = "키가 식이다(path_expr)"
            return
        try:
            holder["storage" if path_key == "path" else "location_storage"] = resolve(layout, p, addrs)
            summ["resolved"] += 1
        except (Unresolved, KeyError) as e:
            why = str(e) if isinstance(e, Unresolved) else "layout 타입 `%s` 없음" % e
            summ["unresolved"].append((p, why))
            holder["storage_unresolved"] = why
    for st in case.get("state") or []:
        one(st, "path")
    for p in case.get("params") or []:
        if "location_path" in p:
            one(p, "location_path")
    return summ
