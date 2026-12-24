# -*- coding: utf-8 -*-
"""(2026-12-02, P1-4) 케이스의 storage 경로 → 실제 storage 위치(slot·offset·타입) — baseline 이 같은 입력을 심을 수 있는지 확인하고,
그 위치를 케이스에 붙여 baseline 하네스가 그대로 쓰게 한다(`CASE_SCHEMA.md` §3 `storage`).

- storage layout = 정규화본(`norm_sources/<id>/`)을 기록된 solc 로 컴파일한 `storageLayout`(optimizer off — compile_survey 와 같은 설정).
- 경로 문법 = 케이스 `state[].path`: `이름`, `[키]`, `.필드` 의 조합. 키 = 정수 십진수 / 주소 별칭(`sender`·`zero`·`aN`) / `0x…`(bytesN) / `true`·`false`.
- Solidity storage 규칙: 값 타입 압축(offset), struct 멤버 상대 slot, 정적 배열 압축, 동적 배열 = keccak(slot) 부터, `.length`·배열 자체 = 그 slot,
  mapping = keccak(pad32(키) ‖ slot), string·bytes 키 = keccak(키 바이트 ‖ slot)(2026-12-10 — 키 글 `"…"`·`0x…`). 그 밖의 동적 키,
  `self`(배포 주소 — 생성 시점에 모름)는 풀지 않고 사유를 남긴다.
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

import sys as _sys
if str(REPO) not in _sys.path:
    _sys.path.insert(0, str(REPO))
from Utils.Keccak import keccak256          # noqa: E402  (2026-12-03) 엔진과 같은 구현


def _u256(n: int) -> bytes:
    return (n % (1 << 256)).to_bytes(32, "big")


# ─────────────────────────── 컴파일 단위 (storage layout · selector · immutable 위치) ───────────────────────────
_UNIT_CACHE: dict = {}


class Unit:
    """정규화본 하나를 기록된 solc 로 한 번 컴파일한 결과 — storageLayout, 외부 함수 selector(methodIdentifiers), immutable 이
    배포 코드에 박히는 위치(deployedBytecode.immutableReferences + AST 의 선언 id). optimizer off(compile_survey 와 같은 설정)."""

    def __init__(self, out: dict | None, err: str | None, entry: str | None = None):
        self.out, self.err, self.entry = out or {}, err, entry

    def _contract(self, name):
        cands = [(f, cs[name]) for f, cs in self.out.get("contracts", {}).items() if name in cs]
        cands.sort(key=lambda fc: fc[0] != self.entry)       # 타깃 파일의 컨트랙트를 먼저
        return cands[0][1] if cands else None

    def layout(self, contract):
        if self.err:
            return None, self.err
        c = self._contract(contract)
        return (c.get("storageLayout"), None) if c is not None else (None, "컨트랙트 `%s` 가 없다" % contract)

    def selectors(self, fname):
        """함수 이름 → [(시그니처, selector)] — 단위 안 모든 컨트랙트·인터페이스에서(오버로드·같은 이름 전부)."""
        out = set()
        for cs in self.out.get("contracts", {}).values():
            for c in cs.values():
                for sig, sel in ((c.get("evm") or {}).get("methodIdentifiers") or {}).items():
                    if sig.split("(")[0] == fname:
                        out.add((sig, "0x" + sel))
        return sorted(out)

    def immutables(self, contract):
        """그 컨트랙트 배포 코드의 immutable → {이름: [{start, length}]}(바이트 위치). 상속한 immutable 도."""
        c = self._contract(contract)
        refs = (((c or {}).get("evm") or {}).get("deployedBytecode") or {}).get("immutableReferences") or {}
        names = {}

        def walk(n):
            if isinstance(n, dict):
                if n.get("nodeType") == "VariableDeclaration" and n.get("stateVariable") and n.get("mutability") == "immutable":
                    names[str(n.get("id"))] = n.get("name")
                for v in n.values():
                    walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)
        for src in self.out.get("sources", {}).values():
            walk(src.get("ast"))
        return {names[i]: r for i, r in refs.items() if i in names}

    def immutable_decls(self, contract):
        """그 컨트랙트(상속 선형화 전부)의 immutable 상태변수 → 선언한 컨트랙트 이름. 배포 코드 위치(`immutables`)와 별개로 AST 로만 정한다:
        추상 컨트랙트는 배포 코드가 없고, external 함수가 그 immutable 을 읽지 않으면 solc 가 박을 위치를 만들지 않아 `immutableReferences` 가 빈다
        (예: OZ `EIP712`·Seaport `ConsiderationInternal`). 더 파생된 쪽 선언이 먼저(같은 이름이면 그것)."""
        defs = {}

        def walk(n):
            if isinstance(n, dict):
                if n.get("nodeType") == "ContractDefinition":
                    defs[n.get("id")] = n
                for v in n.values():
                    walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)
        entry_ast = None
        for f, src in self.out.get("sources", {}).items():
            walk(src.get("ast"))
            if f == self.entry:
                entry_ast = src.get("ast")
        cands = [d for d in defs.values() if d.get("name") == contract]
        if entry_ast is not None:                                  # 타깃 파일의 컨트랙트를 먼저(같은 이름이 여럿일 때)
            in_entry = [d for d in cands if any(x is d for x in (entry_ast.get("nodes") or []))]
            cands = in_entry or cands
        if not cands:
            return {}
        out = {}
        for cid in cands[0].get("linearizedBaseContracts") or []:
            d = defs.get(cid) or {}
            for m in d.get("nodes") or []:
                if m.get("nodeType") == "VariableDeclaration" and m.get("stateVariable") and m.get("mutability") == "immutable":
                    out.setdefault(m.get("name"), d.get("name"))
        return out


def compile_unit(sources: dict, solc, entry: str | None = None) -> Unit:
    req = {"language": "Solidity", "sources": {k: {"content": v} for k, v in sources.items()},
           "settings": {"optimizer": {"enabled": False}, "metadata": {"bytecodeHash": "none"},
                        "outputSelection": {"*": {"*": ["storageLayout", "evm.methodIdentifiers",
                                                        "evm.deployedBytecode.immutableReferences"], "": ["ast"]}}}}
    try:
        p = subprocess.run([str(solc), "--standard-json"], input=json.dumps(req).encode("utf-8"), capture_output=True, timeout=600)
        out = json.loads(p.stdout.decode("utf-8", "replace"))
    except Exception as e:                                   # noqa: BLE001
        return Unit(None, "solc 실패: %s" % str(e)[:120], entry)
    errs = [e for e in out.get("errors", []) if e.get("severity") == "error"]
    if errs:
        return Unit(None, "컴파일 오류: " + errs[0].get("message", "")[:150], entry)
    return Unit(out, None, entry)


def compile_layout(sources: dict, solc, contract: str, entry: str | None = None):
    """소스 묶음 → (그 컨트랙트의 storageLayout, 오류|None)."""
    return compile_unit(sources, solc, entry).layout(contract)


def unit_of(target: str) -> Unit:
    """타깃(DAppSCAN 상대 경로) → 정규화본 컴파일 단위(캐시)."""
    if target not in _UNIT_CACHE:
        man = json.loads((NORM / "manifest.json").read_text(encoding="utf-8"))["targets"].get(target)
        if man is None:
            _UNIT_CACHE[target] = Unit(None, "norm_sources 에 없는 타깃")
        else:
            root = NORM / man["id"]
            sources = {rel: (root / rel).read_text(encoding="utf-8") for rel in man["files"]}
            _UNIT_CACHE[target] = compile_unit(sources, SOLC_DIR / ("solc-%s.exe" % man["solc"]), man.get("entry"))
    return _UNIT_CACHE[target]


def storage_layout(target: str, contract: str):
    """(storageLayout dict, 오류 문자열|None)."""
    return unit_of(target).layout(contract)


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
        # (2026-12-10) mapping(string|bytes ⇒ …) 키 = 패딩 없는 원래 바이트(slot = keccak(키 바이트 ‖ pad32(p))). 키 글은 생성기가 정한
        #   상수 값 — 문자열은 JSON 문자열 `"…"`(ast_conds.contract_constants), bytes 는 `0x…`.
        if label == "string" and t.startswith('"'):
            import json
            try:
                return json.loads(t).encode("utf-8")
            except ValueError:
                raise Unresolved("string 키 `%s`" % t)
        if label == "bytes" and re.fullmatch(r"0x(?:[0-9a-fA-F]{2})*", t):
            return bytes.fromhex(t[2:])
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


def resolve(layout: dict, path: str, addresses: dict, arrays_out: list | None = None) -> dict:
    """경로 → {"slot": "0x…", "offset": 바이트, "type": 타입 label, "bytes": 크기}. 못 풀면 Unresolved.
    arrays_out 을 주면 경로의 배열 index 단계마다 위치 계산 정보를 넣는다(`reinstantiate` 줄 — 범위 실험에서 index 를 바꿔 다시 계산, d1-c.7):
    {index_pos(경로의 몇 번째 [..]), index(이 경로의 값), base_slot(정적 = 배열 slot, 동적 = keccak(slot)), dynamic, element_bytes,
     elements_per_slot(원소 ≤16 바이트, 압축) | slots_per_element, rest_slot_delta·rest_offset(뒤가 struct 멤버뿐일 때 원소 → 최종 위치, 아니면 null)}."""
    types = layout.get("types") or {}
    root, toks = _parse(path)
    ent = next((e for e in layout.get("storage", []) if e["label"] == root), None)
    if ent is None:
        raise Unresolved("상태변수 `%s` 가 layout 에 없다(상속·immutable·constant?)" % root)
    slot, off, tid = int(ent["slot"]), int(ent["offset"]), ent["type"]
    arrays, n_index = [], -1
    for ti, (kind, x) in enumerate(toks):
        t = types[tid]
        if kind == "index":
            n_index += 1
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
                nb = int(et["numberOfBytes"])
                arrays.append({"index_pos": n_index, "index": i, "base_slot": "0x%064x" % base,
                               "dynamic": enc == "dynamic_array", "element_bytes": nb,
                               **({"elements_per_slot": 32 // nb} if nb <= 16 else {"slots_per_element": (nb + 31) // 32}),
                               "_tok": ti, "_elem_slot": slot})
                tid = t["base"]
            else:
                raise Unresolved("`%s` 는 index 할 수 없는 타입(%s)" % (x, t.get("label")))
    t = types.get(tid, {})
    for a in arrays if arrays_out is not None else ():
        # 그 index 뒤가 struct 멤버뿐이면 원소 위치에서 최종 위치까지의 거리(slot 차·offset)를 싣는다. 뒤에 index·mapping 이 더 있으면 null
        # (그 뒤 위치는 이 index 값에 따라 keccak 으로 바뀌므로 경로를 다시 풀어야 한다)
        tail_members = all(k == "member" for k, _ in toks[a.pop("_tok") + 1:])
        es = a.pop("_elem_slot")
        a["rest_slot_delta"] = (slot - es) if tail_members else None
        a["rest_offset"] = off if tail_members else None
        arrays_out.append(a)
    return {"slot": "0x%064x" % (slot % (1 << 256)), "offset": off, "type": t.get("label", tid),
            "bytes": int(t.get("numberOfBytes", 32)), "encoding": t.get("encoding")}


def pick_selectors(call: dict, by_name) -> list:
    """(B-2026-12-15-353 (b), DESIGN_GAP A4) 행의 `call.selectors` 를 정한다. by_name = 단위 안 그 함수 이름의 [(시그니처, selector)] 전부.
    행에 `call.selector`(make_cases 가 호출 자리의 referencedDeclaration 에서 적은 하나)가 있으면 그 하나만 둔다 — 시그니처는 by_name 에서
    같은 selector 를 찾아 붙이고, 없으면 함수 이름을 둔다. 없으면 예전처럼 이름 기준 전부(옛 꼴 행·selector 를 정하지 못한 행).
    예전엔 늘 이름 기준 전부로 덮어 오버로드 함수의 인자 꼴 행이 하네스에서 cg2_args_selector 로 멈췄다(B-349 2 (가))."""
    sel = call.get("selector")
    if sel:
        sel = str(sel).lower()
        hit = [[s, x] for s, x in by_name if str(x).lower() == sel]
        return hit[:1] or [[call.get("function"), sel]]
    return [list(x) for x in by_name]


def annotate_case(case: dict) -> dict:
    """케이스에 baseline 용 위치를 붙인다 → 요약 {"resolved", "immutable", "unresolved": [(경로, 사유)], "error"}.
    - state 줄·storage 참조 파라미터 위치: `storage`(slot·offset·타입)
    - immutable 상태변수 줄(storage 가 아니라 배포 코드에 박힌다): `immutable = {"code_refs": [{start, length}], name, declared_in}` — baseline 은
      배포 코드의 그 바이트 위치에 32 바이트 값을 써 넣는다(`vm.etch`·`anvil_setCode`). (2026-12-03 baseline 세션 요청)
      대상 배포 코드에 위치가 없으면(추상 컨트랙트·그 immutable 을 읽는 external 함수 없음) `code_refs = null` + `code_refs_missing` 사유 —
      위치는 하네스 컴파일에서 이름으로 찾는다(d1-c.7, 2026-12-05 baseline 회신 §2-3).
    - `reinstantiate` 줄: `array_index` = 경로의 배열 index 단계별 위치 계산 정보(`resolve` 의 arrays_out, 회신 §2-4).
    - CG2 외부 반환(`externals`): `call.selectors` = 그 함수 이름의 [시그니처, selector] 전부 — mock 은 인자와 무관하게 같은 값(DEBUG_SLOTS §8).
      (B-2026-12-15-353) 행에 `call.selector`(호출 자리의 선언 하나)가 있으면 그 하나만 둔다 — `pick_selectors`."""
    unit = unit_of(case["target"])
    layout, err = unit.layout(case["contract"])
    summ = {"resolved": 0, "immutable": 0, "immutable_harness": 0, "unresolved": [], "error": err}
    for ex in case.get("externals") or []:
        fn = (ex.get("call") or {}).get("function")
        if fn and unit.err is None:
            ex["call"]["selectors"] = pick_selectors(ex["call"], unit.selectors(fn))
    if layout is None:
        return summ
    imm = unit.immutables(case["contract"])
    imm_decl = unit.immutable_decls(case["contract"])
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
            arrays = [] if holder.get("reinstantiate") else None
            holder["storage" if path_key == "path" else "location_storage"] = resolve(layout, p, addrs, arrays)
            if arrays:
                holder["array_index"] = arrays
            summ["resolved"] += 1
        except (Unresolved, KeyError) as e:
            root = re.match(r"[A-Za-z_$][\w$]*", p)
            if path_key == "path" and root and root.group(0) == p and p in imm:
                holder["immutable"] = {"code_refs": imm[p], "name": p, "declared_in": imm_decl.get(p)}
                summ["immutable"] += 1
                return
            if path_key == "path" and root and root.group(0) == p and p in imm_decl:
                # (d1-c.7) 대상 배포 코드에 박힐 위치가 없다 — 추상 컨트랙트이거나, 이 immutable 을 읽는 external 함수가 없다.
                # baseline 은 그 함수를 부를 하네스를 만들어 배포하므로 위치는 하네스 컴파일의 immutableReferences 에서 이름으로 찾는다.
                holder["immutable"] = {"code_refs": None, "name": p, "declared_in": imm_decl[p],
                                       "code_refs_missing": "대상 배포 코드에 박힐 위치가 없다(추상 컨트랙트이거나 이 immutable 을 읽는 "
                                                            "external 함수가 없다) — 하네스 컴파일의 immutableReferences 에서 이름으로 찾는다"}
                summ["immutable"] += 1
                summ["immutable_harness"] += 1
                return
            why = str(e) if isinstance(e, Unresolved) else "layout 타입 `%s` 없음" % e
            summ["unresolved"].append((p, why))
            holder["storage_unresolved"] = why
    for st in case.get("state") or []:
        one(st, "path")
    # (2026-12-13, LOG_impl I-75) 값이 소스로 정해지는 immutable(입력 칸 아님) — state 줄과 같은 방식으로 배포 코드 위치를 붙인다
    for fx in case.get("immutable_fixed") or []:
        nm = fx.get("name")
        if nm in imm:
            fx["code_refs"] = imm[nm]
        else:
            fx["code_refs"] = None
            fx["code_refs_missing"] = ("대상 배포 코드에 박힐 위치가 없다(추상 컨트랙트이거나 이 immutable 을 읽는 external 함수가 없다) — "
                                       "하네스 컴파일의 immutableReferences 에서 이름으로 찾는다")
    for p in case.get("params") or []:
        if "location_path" in p:
            one(p, "location_path")
    return summ
