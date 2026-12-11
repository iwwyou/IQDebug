"""새 케이스 형식(CASE_SCHEMA d2-a.1, evaluation/Dataset/cases_v2/) → 실행 기록 장치(exec_record.py) 입력.

함수 하나에 대해:
  H1  빌드 — norm_sources/<타깃>/ 를 work/<타깃>/exec_v2/<함수키>/ 로 복사해 forge 로 빌드(AST·build-info 포함).
      대상이 internal/private 이거나 추상 컨트랙트·라이브러리면 상속(또는 호출) 하네스를 더해 다시 빌드한다.
  H2  구체화 —
      배포: 생성자 인자 = 0 → 별칭 주소 → 1 순서로 시도(REPLY_baseline_d1c6 §3-2). 배포 계정은 sender 와 다른 계정이다
            (생성자가 owner = msg.sender 로 두어 우연히 sender 와 같아지는 것을 막는다).
      생성자가 쓴 storage 는 0 으로 되돌린다 — 케이스 칸 밖의 상태는 0 이라는 계약(CASE_SCHEMA §1-2).
      immutable: 우리 빌드의 immutableReferences 를 이름으로 찾아 배포 코드에 32 바이트를 써 넣는다(anvil_setCode).
      storage: 케이스 `storage` 위치에 값을 인코딩하고, 같은 slot 의 다른 offset 은 한 word 로 합친다.
               같은 (slot, offset) 에 다른 값이면 멈춘다(생성기 same_cell 버그 신호).
      CG2: 수신자 주소에 EnvMock 을 놓고 selector 별 값을 storage 에 둔다.
      그 밖의 외부 호출 대상(코드 없는 주소): 한 번 실행해 코드 없는 호출 대상을 찾아 EnvMock(기본 반환 word = 1)을 놓고
            다시 실행한다 — 새 대상이 나오지 않을 때까지(2026-12-12 전에는 최대 3 회). 놓은 주소는 `env_mocks` 로 기록 —
            "환경이 정한 값"(F-20). 그래도 코드 없는 호출이 남으면 H3 실패(codeless_left), 라운드가 안전 상한
            MOCK_ROUNDS_MAX(64)에 닿으면 H3 실패(mock_rounds_exceeded).
  H3  실행 — debug_traceCall (from = sender = tx.origin, blockOverrides = context, anvil chain id = context 의 chainid 또는 1).
  H4  관찰 — 대상 소스 파일의 문장이 trace 에 대응됨.
"""
import json
import os
import re
import shutil
import traceback

import sys

import common as C
import exec_record as X

DATASET = os.path.join(C.EVAL, "Dataset")
if DATASET not in sys.path:
    sys.path.insert(0, DATASET)
import storage_paths as SP  # noqa: E402  (읽기만 — 생성기와 같은 storage 경로 규칙)
NORM = os.path.join(DATASET, "norm_sources")
CASES_V2 = os.path.join(DATASET, "cases_v2")
DEPLOYER_IDX = 9            # anvil 9 번 계정 — sender(0 번)와 다르다
CTOR_ALIAS_BASE = 0x20000   # 생성자 인자용 별칭 (케이스 별칭 0x10000 + N 과 겹치지 않게)
MOCK_DEFAULT_WORD = 1
MOCK_ROUNDS_MAX = 64        # 코드 없는 호출 대상 mock 라운드 안전 상한 — 닿으면 H3 실패(mock_rounds_exceeded)

ENV_MOCK_SRC = """// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;
/// 환경 mock (harness/case_v2.py). selector 별 반환 word = storage[keccak(abi.encode(sel)) + 1] (있다는 표시 = + 0),
/// 없으면 기본 word 1. 반환은 word 8 개(튜플 앞부분도 디코딩되게), 나머지 word 는 1.
contract EnvMock {
    fallback(bytes calldata) external payable returns (bytes memory) {
        bytes32 k = keccak256(abi.encode(msg.sig));
        uint256 has;
        uint256 v;
        assembly {
            has := sload(k)
            v := sload(add(k, 1))
        }
        uint256 w = has != 0 ? v : 1;
        return abi.encode(w, uint256(1), uint256(1), uint256(1), uint256(1), uint256(1), uint256(1), uint256(1));
    }

    receive() external payable {}
}
"""

_manifest = None
_env_mock_code = None


class Stage(Exception):
    """단계 실패 — (단계, 사유)."""

    def __init__(self, stage, reason, detail=None):
        super().__init__(f"{stage}: {reason}")
        self.stage, self.reason, self.detail = stage, reason, detail


def manifest():
    global _manifest
    if _manifest is None:
        with open(os.path.join(NORM, "manifest.json"), encoding="utf-8") as f:
            _manifest = {v["id"]: v for v in json.load(f)["targets"].values()}   # 키 = DAppSCAN 경로 → 타깃 id 로 바꾼다
    return _manifest


def env_mock_code():
    global _env_mock_code
    if _env_mock_code is None:
        d = C.fresh_dir("_envmock")
        os.makedirs(os.path.join(d, "src"))
        with open(os.path.join(d, "src", "EnvMock.sol"), "w", encoding="utf-8", newline="\n") as f:
            f.write(ENV_MOCK_SRC)
        C.write_foundry_toml(d, {"solc": "0.8.38"})
        rc, out, _ = C.run([C.FORGE, "build", "--offline"], cwd=d)
        if rc != 0:
            raise RuntimeError("EnvMock build failed:\n" + out)
        with open(os.path.join(d, "out", "EnvMock.sol", "EnvMock.json"), encoding="utf-8") as f:
            _env_mock_code = json.load(f)["deployedBytecode"]["object"]
    return _env_mock_code


# ------------------------------------------------------------------ 빌드

def _build(d, solc, remaps):
    rm = ",".join(json.dumps(r.split("=", 1)[0] + "=src/" + r.split("=", 1)[1]) for r in remaps)
    toml = ("[profile.default]\nsrc = \"src\"\nout = \"out\"\nlibs = []\n"
            f"solc = \"{C.solc_path(solc)}\"\noptimizer = false\nbytecode_hash = \"none\"\n"
            f"auto_detect_remappings = false\nremappings = [{rm}]\n"
            "ast = true\nbuild_info = true\nvia_ir = false\nextra_output = [\"storageLayout\"]\n"
            "\n[lint]\nlint_on_build = false\n")   # 빌드 뒤 lint 단계는 컴파일과 무관하게 실패할 수 있다(PoolConfigurator)
    with open(os.path.join(d, "foundry.toml"), "w", encoding="utf-8") as f:
        f.write(toml)
    return X.build_dir(d)


def build_target(tid, key, harness=None, patches=()):
    """patches = [(src 기준 상대경로, 바이트 위치, 옛 바이트, 새 바이트)] — 작업 사본에만, 길이가 같은 치환만(위치 보존)."""
    t = manifest()[tid]
    d = C.fresh_dir(tid, "exec_v2", key)
    shutil.copytree(os.path.join(NORM, tid), os.path.join(d, "src"))
    for rel, off, old, new in patches:
        assert len(old) == len(new)
        fp = os.path.join(d, "src", rel)
        with open(fp, "rb") as f:
            data = f.read()
        if data[off:off + len(old)] != old:
            raise Stage("H1_build", "patch_mismatch", (rel, off))
        with open(fp, "wb") as f:
            f.write(data[:off] + new + data[off + len(old):])
    remaps = []
    rp = os.path.join(d, "src", "remappings.txt")
    if os.path.exists(rp):
        with open(rp, encoding="utf-8") as f:
            remaps = [l.strip() for l in f if l.strip()]
    if harness:
        os.makedirs(os.path.join(d, "src", "__harness__"), exist_ok=True)
        with open(os.path.join(d, "src", "__harness__", "H.sol"), "w", encoding="utf-8", newline="\n") as f:
            f.write(harness)
    return _build(d, t["solc"], remaps), t["solc"]


# ------------------------------------------------------------------ AST: 대상 계약·함수, 하네스

def find_contract(idx, file_rel, name):
    want = "src/" + file_rel
    for path, ast in idx.b["asts"].items():
        if path != want:
            continue
        for n in ast.get("nodes", []):
            if n.get("nodeType") == "ContractDefinition" and n.get("name") == name:
                return n
    return None


def find_function(idx, cdef, fname, ptypes):
    for cid in cdef.get("linearizedBaseContracts", [cdef["id"]]):
        cn = idx.by_id.get(cid)
        if not cn:
            continue
        for n in cn.get("nodes", []):
            if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fname:
                pt = [p["typeDescriptions"]["typeString"] for p in n["parameters"]["parameters"]]
                if [X._norm_t(a) for a in pt] == [X._norm_t(b) for b in ptypes]:
                    return n
    return None


def _is_storage_ref(vd):
    return vd.get("storageLocation") == "storage" or " storage" in vd["typeDescriptions"]["typeString"]


def _storage_decl_type(vd):
    """storage 참조 파라미터 → 하네스 상태변수 선언 타입 (`struct Counters.Counter storage pointer` → `Counters.Counter`)."""
    ts = re.sub(r"\s+storage(\s+(pointer|ref))?$", "", vd["typeDescriptions"]["typeString"])
    ts = re.sub(r"\b(struct|enum|contract|interface) ", "", ts)
    if " function " in f" {ts} " or ts.startswith("function"):
        raise Stage("H1_build", "function_type_param", ts)
    return ts


def _type_text(vd, external_param):
    """VariableDeclaration → 하네스에 쓸 타입 문자열. storage 참조는 외부로 노출할 수 없다
    (파라미터는 harness_for 가 하네스 상태변수로 바꿔 넘긴다 — 여기 오는 것은 반환값·생성자 인자)."""
    ts = vd["typeDescriptions"]["typeString"]
    loc = vd.get("storageLocation", "default")
    if loc == "storage" or " storage" in ts:
        raise Stage("H1_build", "storage_ref_return" if not external_param else "storage_ref_param", ts)
    if ts.startswith("mapping("):
        raise Stage("H1_build", "mapping_param", ts)
    base = re.sub(r"\s+(memory|calldata)(\s+pointer)?$", "", ts)
    base = re.sub(r"\b(struct|enum|contract|interface) ", "", base)
    if " function " in f" {base} " or base.startswith("function"):
        raise Stage("H1_build", "function_type_param", ts)
    ref = loc in ("memory", "calldata") or base.endswith("]") or base in ("bytes", "string") or ts.startswith("struct ")
    return base + (" memory" if ref else "")


def _ctor_of(idx, cid):
    return next((n for n in idx.by_id.get(cid, {}).get("nodes", [])
                 if n.get("nodeType") == "FunctionDefinition" and n.get("kind") == "constructor"), None)


def _harness_ctor(idx, cdef):
    """하네스 생성자: 상속 사슬에서 아직 인자를 받지 못한 생성자(대상 계약 자신 포함)마다 파라미터를 받아 넘긴다.
    인자를 받은 것 = 상속 지정자 `B(args)` 또는 어떤 생성자의 modifier 자리 `B(args)` 가 가리키는 조상."""
    lin = cdef.get("linearizedBaseContracts", [cdef["id"]])
    provided = set()
    for cid in lin:
        cn = idx.by_id.get(cid, {})
        for spec in cn.get("baseContracts", []):
            if spec.get("arguments") is not None:
                provided.add(spec["baseName"].get("referencedDeclaration"))
        for m in (_ctor_of(idx, cid) or {}).get("modifiers", []):
            provided.add(m["modifierName"].get("referencedDeclaration"))
    decls, calls, k = [], [], 0
    for cid in lin:
        cf = _ctor_of(idx, cid)
        if cid in provided or not cf or not cf["parameters"]["parameters"]:
            continue
        names = []
        for p in cf["parameters"]["parameters"]:
            decls.append(f"{_type_text(p, True)} c{k}")
            names.append(f"c{k}")
            k += 1
        calls.append(f"{idx.by_id[cid]['name']}({', '.join(names)})")
    if not decls:
        return ""
    return f"    constructor({', '.join(decls)}) {' '.join(calls)} {{}}\n"


def harness_for(idx, cdef, fd, solc, file_rel, payable):
    """대상이 internal/private 이거나 계약이 추상·라이브러리이면 (하네스 소스, storage 참조 파라미터 {위치: 상태변수 이름}),
    아니면 (None, {}).
    storage 참조 파라미터(라이브러리 내부 함수의 `T storage x` 등)는 외부로 받을 수 없으므로 하네스에 같은 타입의 상태변수
    `__s<i>` 를 두고 그것을 넘긴다. 그 내용(케이스 `params[].fields`)은 run_case 가 하네스 storageLayout 으로 풀어 심는다 —
    케이스가 적지 않은 칸은 0(케이스 칸 밖 = 0, CASE_SCHEMA §1-2)."""
    kind = cdef.get("contractKind")
    abstract = cdef.get("abstract", False) or not cdef.get("fullyImplemented", True)
    internal = fd.get("visibility") in ("internal", "private")
    if kind == "interface":
        raise Stage("H1_build", "interface")
    if not (internal or abstract or kind == "library"):
        return None, {}
    if kind == "contract" and not cdef.get("fullyImplemented", True):
        raise Stage("H1_build", "abstract_unimplemented")
    params = fd["parameters"]["parameters"]
    rets = fd["returnParameters"]["parameters"]
    srefs = {i: f"__s{i}" for i, p in enumerate(params) if _is_storage_ref(p)}
    if srefs and kind != "library":
        raise Stage("H1_build", "storage_ref_param_external")   # 계약의 external 함수는 storage 참조를 받을 수 없다(도달 불가)
    # public/external 라이브러리 함수가 storage 참조를 받으면 직접 부를 수 없다(인자 = 호출자 storage 의 slot 번호).
    # 하네스가 `Lib.f(__s0, ...)` 를 부르면 solc 가 링크된 라이브러리로 DELEGATECALL 한다 — storage 는 하네스 것.
    lib_via_harness = kind == "library" and not internal and bool(srefs)
    svars = "".join(f"    {_storage_decl_type(params[i])} internal {v};\n" for i, v in srefs.items())
    pdecl = ", ".join(f"{_type_text(p, True)} p{i}" for i, p in enumerate(params) if i not in srefs)
    pargs = ", ".join(srefs.get(i, f"p{i}") for i in range(len(params)))
    rdecl = f" returns ({', '.join(_type_text(r, False) for r in rets)})" if rets else ""
    name = cdef["name"]
    if kind == "library":
        if not internal and not lib_via_harness:
            return None, {}                              # public/external 라이브러리 함수는 라이브러리를 직접 부른다
        call = f"{name}.{fd['name']}({pargs})"
        head = f"contract __H"
        ctor = ""
    else:
        call = f"{fd['name']}({pargs})" if internal else f"this.{fd['name']}({pargs})"
        head = f"contract __H is {name}"
        ctor = _harness_ctor(idx, cdef)
    if not internal and not lib_via_harness:
        # 추상 계약의 external/public 함수 — 빈 하위 계약으로만 감싸 원래 함수를 그대로 부른다
        body = ""
    else:
        stmt = f"return {call};" if rets else f"{call};"
        pay = " payable" if payable else ""
        body = f"    function __exposed({pdecl}) external{pay}{rdecl} {{ {stmt} }}\n"
    return (f"// SPDX-License-Identifier: UNLICENSED\n// 생성물 (harness/case_v2.py)\n"
            f"pragma solidity {solc};\nimport \"../{file_rel}\";\n\n{head} {{\n{svars}{ctor}{body}}}\n"), srefs


# ------------------------------------------------------------------ 값 인코딩

def _addr_int(v, case, deployed):
    if isinstance(v, str):
        if v == "self":
            return int(deployed, 16)
        a = case["addresses"].get(v)
        if a is None:
            raise Stage("H2_materialize", "unknown_alias", v)
        if a["hex"] == "deployed":
            return int(deployed, 16)
        return int(a["hex"], 16)
    return int(v)


def enum_index(idx, type_label, member):
    name = re.sub(r"^enum ", "", type_label).split(".")[-1]
    for n in idx.by_id.values():
        if n.get("nodeType") == "EnumDefinition" and n.get("name") == name:
            names = [m["name"] for m in n["members"]]
            if member in names:
                return names.index(member)
    raise Stage("H2_materialize", "enum_member_not_found", f"{type_label}.{member}")


def encode_value(v, type_label, nbytes, case, deployed, idx):
    t = type_label or ""
    if isinstance(v, bool) or v in ("true", "false"):
        return 1 if v in (True, "true") else 0
    if t.startswith("enum "):
        return enum_index(idx, t, v) if isinstance(v, str) else int(v)
    if t.startswith(("address", "contract ")) or (isinstance(v, str) and (v in case["addresses"] or v == "self")):
        return _addr_int(v, case, deployed)
    if re.fullmatch(r"bytes\d+", t):
        return int(v, 16) if isinstance(v, str) else int(v)
    iv = int(v, 0) if isinstance(v, str) else int(v)
    if t.startswith("int") and iv < 0:
        iv &= (1 << (8 * nbytes)) - 1
    return iv


# ------------------------------------------------------------------ 배포

def _zero_arg(t, mode, k):
    """ABI 타입 → cast abi-encode 인자 문자열. mode 0 = 0 값, 1 = 주소만 별칭, 2 = 주소 별칭 + 정수 1·bool true."""
    if t.endswith("]"):
        m = re.fullmatch(r"(.*)\[(\d*)\]", t)
        inner, n = m.group(1), m.group(2)
        return "[" + ",".join(_zero_arg(inner, mode, k) for _ in range(int(n) if n else 0)) + "]"
    if t.startswith("("):
        parts = _split_tuple(t[1:-1])
        return "(" + ",".join(_zero_arg(p, mode, k) for p in parts) + ")"
    if t == "address":
        return "0x" + format(CTOR_ALIAS_BASE + k[0], "040x") if mode else "0x" + "0" * 40
    if t == "bool":
        return "true" if mode == 2 else "false"
    if t.startswith(("uint", "int")):
        return "1" if mode == 2 else "0"
    if t == "string":
        return '""'
    if t == "bytes":
        return "0x"
    if t.startswith("bytes"):
        return "0x" + "00" * int(t[5:])
    raise Stage("H2_materialize", "ctor_arg_type", t)


def _split_tuple(s):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
            continue
        depth += ch in "(["
        depth -= ch in ")]"
        cur += ch
    if cur:
        out.append(cur)
    return out


def _abi_type(inp):
    t = inp["type"]
    if t.startswith("tuple"):
        return "(" + ",".join(_abi_type(c) for c in inp["components"]) + ")" + t[5:]
    return t


def link_creation(anvil, b, art_key, acct, linked):
    """생성 코드의 외부 라이브러리 자리(bytecode.linkReferences)를 채운다. 필요한 라이브러리는 먼저 배포한다(그 라이브러리가
    또 링크를 요구하면 재귀). linked = {산출물 키: 주소} — 한 배포 안에서 같은 라이브러리는 한 번만 배포한다."""
    a = b["arts"][art_key]
    code = a["creation"]
    for file, libs in (a.get("link_refs") or {}).items():
        for lib, refs in libs.items():
            k = f"{file}:{lib}"
            if k not in linked:
                if k not in b["arts"]:
                    raise Stage("H2_materialize", "library_not_built", k)
                if k in linked.get("__visiting__", set()):
                    raise Stage("H2_materialize", "library_cycle", k)
                linked.setdefault("__visiting__", set()).add(k)
                lc = link_creation(anvil, b, k, acct, linked)
                _, rc = X.send_and_mine(anvil, {"from": acct, "data": lc, "gas": hex(30_000_000)})
                if rc.get("status") != "0x1" or not rc.get("contractAddress"):
                    raise Stage("H2_materialize", "library_deploy_failed", k)
                linked[k] = rc["contractAddress"]
            ah = linked[k][2:].lower()
            for r in refs:
                s = 2 + 2 * r["start"]                  # creation 은 "0x" 로 시작하는 hex 문자열
                assert r["length"] == 20 and code[s:s + 3] == "__$", (k, r)
                code = code[:s] + ah + code[s + 40:]
    if "__$" in code:
        raise Stage("H2_materialize", "library_link_unresolved", art_key)
    return code


def deploy_with_ctor(anvil, b, art_key, ctor_inputs):
    """외부 라이브러리 배포·링크 → 생성자 인자 0 → 별칭 → 1. 반환 (주소, 시도 이름, tx hash, 링크한 라이브러리 수)."""
    acct = C.rpc(anvil.url, "eth_accounts", [])[DEPLOYER_IDX]
    linked = {}
    creation = link_creation(anvil, b, art_key, acct, linked)
    linked.pop("__visiting__", None)
    types = [_abi_type(i) for i in ctor_inputs]
    tried = []
    for mode, label in ((0, "zero"), (1, "alias"), (2, "one")):
        enc = ""
        if types:
            k = [0]
            args = []
            for t in types:
                k[0] += 1
                args.append(_zero_arg(t, mode, k))
            rc, out, _ = C.run([C.CAST, "abi-encode", f"f({','.join(types)})", *args])
            if rc != 0:
                raise Stage("H2_materialize", "ctor_encode", out[-300:])
            enc = out.strip().splitlines()[-1][2:]
        h, rc = X.send_and_mine(anvil, {"from": acct, "data": creation + enc, "gas": hex(30_000_000)})
        if rc.get("status") == "0x1" and rc.get("contractAddress"):
            return rc["contractAddress"], label, h, len(linked)
        tried.append(label)
        if not types:
            break
    raise Stage("H2_materialize", "ctor_revert", tried)


def clear_ctor_storage(anvil, addr, h):
    diff = C.rpc(anvil.url, "debug_traceTransaction", [h, {"tracer": "prestateTracer", "tracerConfig": {"diffMode": True}}])
    st = diff.get("post", {}).get(addr.lower(), {}).get("storage", {})
    for k in st:
        C.rpc(anvil.url, "anvil_setStorageAt", [addr, k, C.u256_hex(0)])
    return len(st)


def immutable_refs(b, idx, art_key):
    """우리 빌드의 immutableReferences → {이름: [{start, length}]} (선언 컨트랙트 이름도)."""
    a = b["arts"][art_key]
    out = {}
    for ast_id, refs in (a.get("immutable_refs") or {}).items():
        n = idx.by_id.get(int(ast_id))
        if n:
            scope = idx.by_id.get(n.get("scope"), {})
            out.setdefault(n["name"], []).append({"declared_in": scope.get("name"), "refs": refs})
    return out


def patch_immutables(anvil, addr, rows, imm, case, idx, deployed):
    code = bytearray.fromhex(C.rpc(anvil.url, "eth_getCode", [addr, "latest"])[2:])
    done, missing = [], []
    for r in rows:
        nm = r["immutable"].get("name") or r["path"]
        cands = [c for c in imm.get(nm, []) if not r["immutable"].get("declared_in")
                 or c["declared_in"] == r["immutable"]["declared_in"]]
        if not cands:
            missing.append(nm)
            continue
        v = encode_value(r["value"], r.get("type", ""), 32, case, deployed, idx)
        word = (v & ((1 << 256) - 1)).to_bytes(32, "big")
        for ref in cands[0]["refs"]:
            code[ref["start"]:ref["start"] + 32] = word
        done.append({"name": nm, "value": hex(v), "refs": [x["start"] for x in cands[0]["refs"]],
                     "case_code_refs": [x["start"] for x in (r["immutable"].get("code_refs") or [])]})
    C.rpc(anvil.url, "anvil_setCode", [addr, "0x" + code.hex()])
    return done, missing


def sref_rows(case, srefs, layout):
    """storage 참조 파라미터의 fields → state 줄과 같은 꼴(`storage` 위치 포함). 경로 `counter._value` 를 하네스 상태변수
    `__s0._value` 로 바꿔 하네스 storageLayout 으로 푼다(evaluation/Dataset/storage_paths.resolve — 생성기와 같은 규칙)."""
    rows, unresolved = [], []
    for i, var in srefs.items():
        p = case["params"][i]
        for f in p.get("fields") or []:
            path = f["path"]
            if not (path == p["name"] or path.startswith(p["name"] + ".") or path.startswith(p["name"] + "[")):
                unresolved.append({"path": path, "reason": "field_path_prefix"})
                continue
            hp = var + path[len(p["name"]):]
            try:
                st = SP.resolve(layout, hp, case["addresses"])
            except SP.Unresolved as e:
                unresolved.append({"path": path, "reason": f"unresolved: {e}"})
                continue
            rows.append({**{k: f[k] for k in ("value", "length") if k in f}, "path": path, "storage": st})
    return rows, unresolved


def storage_words(case, addr, idx, extra_rows=()):
    """state 줄(+ storage 참조 파라미터 줄) → [(slot int, word int, 이름들)] + 풀지 못한 줄 + same_cell 합침 기록.
    같은 (slot, offset) 다른 값이면 멈춘다."""
    cells, unresolved = {}, []
    for r in list(case["state"]) + list(extra_rows):
        if "immutable" in r:
            continue
        st = r.get("storage")
        if not st:
            unresolved.append({"path": r.get("path"), "reason": "no_storage"})
            continue
        if "value" in r:
            v = encode_value(r["value"], st.get("type"), st.get("bytes", 32), case, addr, idx)
        elif "length" in r:
            v = int(r["length"])
        else:
            unresolved.append({"path": r.get("path"), "reason": "no_value"})
            continue
        slot, off, nb = int(st["slot"], 16), int(st.get("offset", 0)), int(st.get("bytes", 32))
        v &= (1 << (8 * nb)) - 1
        key = (slot, off)
        if key in cells and cells[key][0] != v:
            raise Stage("H2_materialize", "same_slot_conflict",
                        {"slot": hex(slot), "offset": off, "a": cells[key][2], "b": r.get("path")})
        cells.setdefault(key, [v, nb, []])[2].append(r.get("path"))
    words, merged = {}, []
    for (slot, off), (v, nb, names) in cells.items():
        w = words.setdefault(slot, [0, []])
        w[0] |= v << (8 * off)
        w[1].extend(names)
        if len(names) > 1:
            merged.append({"slot": hex(slot), "offset": off, "paths": names})
    return [(s, w, n) for s, (w, n) in words.items()], unresolved, merged


def install_mock(anvil, addr, sel_values=None):
    C.rpc(anvil.url, "anvil_setCode", [addr, env_mock_code()])
    for sel, val in (sel_values or {}).items():
        k = int(X_keccak(bytes.fromhex(sel[2:]).ljust(32, b"\0")), 16)
        C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(k), C.u256_hex(1)])
        C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(k + 1), C.u256_hex(val)])


def X_keccak(data):
    rc, out, _ = C.run([C.CAST, "keccak", "0x" + data.hex()])
    return out.strip().splitlines()[-1]


def calldata(sig, args):
    rc, out, _ = C.run([C.CAST, "calldata", sig, *args])
    if rc != 0:
        raise Stage("H2_materialize", "calldata", out[-300:])
    return out.strip().splitlines()[-1]


def _leaf_arg(v, inp, case, addr, idx):
    """ABI 값 타입 하나 → cast 인자 문자열. v = None 이면 그 타입의 0(케이스가 채우지 않은 잎)."""
    t = inp["type"]
    if t == "string":
        return json.dumps(v if isinstance(v, str) else "")
    if t == "bytes":
        return v if isinstance(v, str) and v.startswith("0x") else "0x"
    iv = encode_value(0 if v is None else v, inp.get("internalType") or t, 32, case, addr, idx)
    if t == "bool":
        return "true" if iv else "false"
    if t == "address":
        return "0x" + format(iv, "040x")
    if re.fullmatch(r"bytes\d+", t):
        return "0x" + format(iv, "0%dx" % (2 * int(t[5:])))
    if t.startswith("int") and iv >> 255:
        return str(iv - (1 << 256))
    return str(iv)


def _abi_arg(inp, path, vals, lens, case, addr, idx, used, defaulted):
    """ABI 입력(튜플·배열 포함) → cast 인자 문자열. 값은 케이스 경로(`p`, `p.f`, `p[0].g`)로 찾는다.
    동적 배열 길이 = 케이스 `length` 줄(없으면 0), 정적 배열 = 선언 길이."""
    t = inp["type"]
    m = re.fullmatch(r"(.*)\[(\d*)\]", t)
    if m:
        inner = dict(inp, type=m.group(1))
        if inp.get("internalType"):
            inner["internalType"] = re.sub(r"\[\d*\]$", "", inp["internalType"])
        if m.group(2):
            n = int(m.group(2))
        else:
            n = lens.get(path, 0)
            if path in lens:
                used.add(path)
        return "[" + ",".join(_abi_arg(inner, f"{path}[{i}]", vals, lens, case, addr, idx, used, defaulted)
                              for i in range(n)) + "]"
    if t == "tuple":
        return "(" + ",".join(_abi_arg(c, f"{path}.{c['name']}", vals, lens, case, addr, idx, used, defaulted)
                              for c in inp["components"]) + ")"
    if path in vals:
        used.add(path)
    else:
        defaulted.append(path)
    return _leaf_arg(vals.get(path), inp, case, addr, idx)


def param_args(case, abi_inputs, addr, idx, srefs=None):
    """케이스 params → cast 인자 문자열들 + 기록 {defaulted: 케이스가 채우지 않아 0 으로 둔 잎, unused: 쓰이지 않은 케이스 경로}.
    storage 참조 파라미터(srefs)는 외부 인자가 아니다(하네스 상태변수로 넘김)."""
    srefs = srefs or {}
    plist = [p for i, p in enumerate(case["params"]) if i not in srefs]
    if len(abi_inputs) != len(plist):
        raise Stage("H2_materialize", "param_count", (len(abi_inputs), len(plist)))
    out, used, defaulted, given = [], set(), [], set()
    for p, inp in zip(plist, abi_inputs):
        if p.get("location"):
            raise Stage("H2_materialize", "storage_location_param", p.get("location"))
        vals, lens = {}, {}
        if "value" in p:
            vals[p["name"]] = p["value"]
        for f in p.get("fields") or []:
            if "value" in f:
                vals[f["path"]] = f["value"]
            if "length" in f:
                lens[f["path"]] = int(f["length"])
        given |= set(vals) | set(lens)
        out.append(_abi_arg(inp, p["name"], vals, lens, case, addr, idx, used, defaulted))
    return out, {"defaulted": defaulted, "unused": sorted(given - used)}


# ------------------------------------------------------------------ 함수 하나 실행

def run_function(tid, cases, key):
    """같은 함수의 케이스들 → 기록 목록. 하네스 코드의 예외는 그 함수의 실패(harness_error)로 기록하고 다음으로 간다.
    배포 영수증이 없는 비결정 실패(RuntimeError)만 전체를 멈춘다."""
    try:
        return _run_function(tid, cases, key)
    except X.Nondeterministic:
        raise
    except Exception:
        recs = [_case_rec(tid, c) for c in cases]
        for r in recs:
            r["H"]["H1_build"] = {"ok": False, "reason": "harness_error", "detail": traceback.format_exc()[-1500:]}
        return recs


def _case_rec(tid, c):
    """결과 레코드 머리: 케이스 식별 + 엔진 쪽 분류(CASE_SCHEMA d2-a.8 unsupported_reason, d2-a.9 unsupported_detail·yul kind)를 그대로 옮긴다."""
    ec = c.get("engine_check") or {}
    return {"function_id": f"{tid}::{c['contract']}.{c['sig']}", "case_id": c["case_id"], "case_kind": c["case_kind"],
            "variant": c.get("variant"), "engine_check": ec.get("status"), "engine_check_kind": ec.get("kind"),
            "completeness": c.get("completeness"), "unsupported_reason": c.get("unsupported_reason"),
            "unsupported_detail": c.get("unsupported_detail"), "H": {}}


def _run_function(tid, cases, key):
    c0 = cases[0]
    recs = [_case_rec(tid, c) for c in cases]

    def fail_all(stage, reason, detail=None):
        for r in recs:
            r["H"][stage] = {"ok": False, "reason": reason, "detail": detail}
        return recs

    file_rel = c0["file"].split("/", 2)[2]          # norm_sources/<tid>/<file>
    try:
        b, solc = build_target(tid, key)
    except Exception as e:
        return fail_all("H1_build", "harness_error", traceback.format_exc()[-800:])
    if not b["ok"]:
        return fail_all("H1_build", b.get("reason"), b.get("log"))
    idx = X.AstIndex(b)
    cdef = find_contract(idx, file_rel, c0["contract"])
    if cdef is None:
        return fail_all("H1_build", "contract_not_found")
    ptypes = [p["type"] for p in c0["params"]]
    fd = find_function(idx, cdef, c0["function"], ptypes)
    if fd is None:
        return fail_all("H1_build", "function_not_found", ptypes)
    # private 함수는 상속 하네스에서도 보이지 않는다 → 작업 사본에서만 그 함수 머리의 " private" 를 "internal" 로 바꾼다.
    # 둘 다 8 바이트라 소스 위치(문장 id·생성기 src)가 그대로다. 실행 의미도 같다(가시성만 다름).
    patches = []
    if fd.get("visibility") == "private":
        fs, _, ff = X._src(fd)
        path = idx.b["id2path"][ff]
        body_s = X._src(fd["body"])[0] if fd.get("body") else fs + X._src(fd)[1]
        head = idx.b["srcs"][path][fs:body_s]
        hits = [m.start() for m in re.finditer(rb"\sprivate\b", head)]
        if len(hits) != 1:
            return fail_all("H1_build", "private_patch_ambiguous", len(hits))
        patches.append((path[4:] if path.startswith("src/") else path, fs + hits[0], b" private", b"internal"))
    try:
        hsrc, srefs = harness_for(idx, cdef, fd, solc, file_rel,
                                  payable=fd.get("stateMutability") == "payable" or any(c["value"] for c in cases))
    except Stage as s:
        return fail_all(s.stage, s.reason, s.detail)
    deploy_name, call_name = cdef["name"], c0["function"]
    if hsrc:
        b, _ = build_target(tid, key, hsrc, patches)
        if not b["ok"]:
            return fail_all("H1_build", "harness_compile", b.get("log"))
        idx = X.AstIndex(b)
        cdef = find_contract(idx, file_rel, c0["contract"])
        fd = find_function(idx, cdef, c0["function"], ptypes)
        deploy_name = "__H"
        if fd.get("visibility") in ("internal", "private") or srefs:
            call_name = "__exposed"
    for r in recs:
        r["H"]["H1_build"] = {"ok": True, "reason": None}
        r["harness"] = bool(hsrc)
        r["private_patched"] = bool(patches)
    art_key = next((k for k, a in b["arts"].items() if a["name"] == deploy_name
                    and (deploy_name == "__H" or k.startswith("src/" + file_rel + ":"))), None)
    if art_key is None:
        return fail_all("H2_materialize", "no_deployable_artifact", deploy_name)
    abi = b["arts"][art_key]["abi"]
    layout = b["arts"][art_key].get("storage_layout")
    if srefs and not layout:
        return fail_all("H2_materialize", "no_storage_layout", deploy_name)
    ctor_inputs = next((x["inputs"] for x in abi if x.get("type") == "constructor"), [])
    n_ext = len(ptypes) - len(srefs)
    fabi = [x for x in abi if x.get("type") == "function" and x["name"] == call_name
            and len(x["inputs"]) == n_ext]
    if len(fabi) != 1:
        # 같은 이름·개수의 overload — ABI 타입으로 고른다
        want = [X._norm_t(t).replace("contract ", "") for i, t in enumerate(ptypes) if i not in srefs]
        fabi = [x for x in fabi if [_abi_type(i) for i in x["inputs"]] == want] or fabi
    if not fabi:
        return fail_all("H2_materialize", "function_not_in_abi", call_name)
    fabi = fabi[0]
    sig = f"{call_name}({','.join(_abi_type(i) for i in fabi['inputs'])})"
    imm_rows = [s for s in c0["state"] if "immutable" in s]
    chain = int(next((c["context"].get("block.chainid") for c in cases if "block.chainid" in c["context"]), 1))
    # optimizer off 빌드는 런타임 코드가 EIP-170 한도(24,576 B)를 넘을 수 있다(ve: 25,892 B) — 한도는 끈다(의미 변화 없음, 기록)
    with C.Anvil(chain_id=chain, manual_mining=True, no_code_size_limit=True) as anvil:
        try:
            addr, ctor_mode, h, n_libs = deploy_with_ctor(anvil, b, art_key, ctor_inputs)
            cleared = clear_ctor_storage(anvil, addr, h)
        except Stage as s:
            return fail_all(s.stage, s.reason, s.detail)
        imm = immutable_refs(b, idx, art_key)
        cmap = X.CodeMap(b)
        for r, case in zip(recs, cases):
            snap = C.rpc(anvil.url, "evm_snapshot", [])
            try:
                r.update(run_case(anvil, b, idx, cmap, case, addr, fd, sig, fabi, imm, imm_rows, srefs, layout))
                r["ctor_args"] = ctor_mode
                r["libraries_linked"] = n_libs
                r["ctor_storage_cleared"] = cleared
            except Stage as s:
                r["H"][s.stage] = {"ok": False, "reason": s.reason, "detail": s.detail}
            except X.Nondeterministic:
                raise
            except Exception:
                r["H"]["H2_materialize"] = {"ok": False, "reason": "harness_error", "detail": traceback.format_exc()[-1500:]}
            finally:
                C.rpc(anvil.url, "evm_revert", [snap])
    return recs


PERTURB_FILLS = (1, int("ab" * 32, 16), (1 << 256) - 1)   # 작은 값, 섞인 비트, 모든 비트 1(덧셈이 자리올림을 피할 수 없다 — 보존 비트 규칙이 우연히 속는 것을 막는다)
PERTURB_GAS = (4, 300_000)                   # 섭동 실행의 가스 상한 = max(원 실행 가스 × 4, 30 만)


def _outcome(r, logs):
    return {"exit": r["exit"]["kind"], "panic_code": r["exit"].get("panic_code"),
            "return_data": r["exit"].get("return_data"), "path_sig": r["path_sig"],
            "statements": [(s["id"], s["visits"]) for s in r["statements"]],
            "logs": logs, "sstores": r["sstore_seq"]}


def _writes_same(wb, wp, addr, slot, orig, fill):
    """쓰기 순서열 비교. 섭동한 slot 자신에 대한 쓰기만 비트 단위로 본다: 두 실행의 쓴 값이 다른 비트가 모두
    (가) 쓰기 직전 값이 두 실행에서 다른 비트이고 (나) 두 실행 모두 그 비트를 직전 값 그대로 보존했으면 같다.
    = 묶인 slot 의 read-modify-write 가 남긴 보존 비트만 다른 경우. 그 밖의 쓰기는 (주소, slot, 값) 이 같아야 한다."""
    if len(wb) != len(wp):
        return False
    pre_b, pre_p = orig, fill
    for (ab, sb, vb), (ap, sp, vp) in zip(wb, wp):
        if ab != ap or sb != sp:
            return False
        if ab == addr and int(sb, 16) == slot and vb is not None and vp is not None:
            xb, xp = int(vb, 16), int(vp, 16)
            ok_bits = (pre_b ^ pre_p) & ~(xb ^ pre_b) & ~(xp ^ pre_p)
            if (xb ^ xp) & ~ok_bits & ((1 << 256) - 1):
                return False
            pre_b, pre_p = xb, xp
        elif vb != vp:
            return False
    return True


def perturb_out_of_case(anvil, b, idx, cmap, tx, ov, addr, case_slots, fd, env_mocks, base, base_gas):
    """칸 밖 읽기 판정 (VERIFY_B-2026-12-11-09 §5·-11 §5, 사용자 승인 2026-12-11 두 번).
    원 지표 sload_summary.target_not_in_case_unwritten 의 slot 마다, 그 slot 하나만 PERTURB_FILLS 값으로 바꿔
    같은 tx 를 다시 추적하고 원 실행과 비교한다. 비교 대상: exit·panic·반환값·path_sig·문장 목록과 방문 수,
    이벤트 (주소, topics, data) 순서열(callTracer), storage 쓰기 (주소, slot, 값) 순서열. 섭동한 slot 자신의 쓰기는
    보존 비트만 다르면 같다고 본다(_writes_same). 모든 값에서 같으면 effect=False, 하나라도 다르면 True.
    debug_traceCall 은 상태를 바꾸지 않고, 끝나면 slot 을 원 실행에서 읽은 값으로 되돌린다. 원 지표 값은 그대로 둔다.
    섭동 실행은 가스 상한을 원 실행 가스에 비례하게 둔다(PERTURB_GAS). 바꾼 값이 길이 칸이면 실행이 끝없이 길어져
    추적이 RPC 시간을 넘고 anvil 이 묶이기 때문이다(History.find). 상한에 닿았는지는 시도마다 hit_gas_cap 으로 남긴다.
    한계: 시도한 값에서 같다는 것이지 모든 값에서 같다는 증명은 아니다."""
    slots = base["sload_summary"]["target_not_in_case_unwritten"]
    if not slots:
        return []
    if not isinstance(base_gas, int):
        raise Stage("H3_execute", "perturb_no_base_gas", repr(base_gas))
    ref = _outcome(base, X.trace_logs(anvil, tx, ov))
    cap = min(int(tx["gas"], 16), max(base_gas * PERTURB_GAS[0], PERTURB_GAS[1]))
    tx_p = dict(tx, gas=hex(cap))
    tgt = addr.lower()
    res = []
    for sl in slots:
        first = next((s for s in base["sloads"] if s["slot"] == sl and s["address"] == tgt), None)
        orig = int(first["value"], 16) if first and first.get("value") else 0     # 원 실행에서 처음 읽은 값으로 되돌린다
        trials = []
        for v in PERTURB_FILLS:
            C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(int(sl, 16)), C.u256_hex(v)])
            err = None
            try:
                tr2 = X.trace_call(anvil, tx_p, ov)
                r2 = X.analyze_trace(tr2, b, idx, cmap, anvil, addr, case_slots, fd, mock_addrs=env_mocks)
                o = _outcome(r2, X.trace_logs(anvil, tx_p, ov))
            except Exception as e:      # 바꾼 값이 실행을 바꿔 추적이 끝나지 않음(예: 길이 칸 → 긴 반복, RPC 60 s 초과)
                err = f"{type(e).__name__}: {str(e)[:200]}"
            finally:                    # 되돌리기 실패는 잡지 않는다 — anvil 상태를 믿을 수 없으면 함수 전체를 멈춘다
                C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(int(sl, 16)), C.u256_hex(orig)])
            if err is not None:
                trials.append({"fill": hex(v), "same": False, "diff": ["trace_error"], "error": err})
                continue
            diff = sorted(k for k in ref if k != "sstores" and o[k] != ref[k])
            if not _writes_same(ref["sstores"], o["sstores"], tgt, int(sl, 16), orig, v):
                diff.append("sstores")
            trials.append({"fill": hex(v), "same": not diff, "diff": diff,
                           "hit_gas_cap": isinstance(tr2.get("gas"), int) and tr2["gas"] >= cap})
        res.append({"slot": sl, "gas_cap": cap, "effect": not all(t["same"] for t in trials), "trials": trials,
                    "first_read_stmt": first["stmt"] if first else None,
                    "first_read_next_sstore": first["next_sstore"] if first else None})
    return res


def run_case(anvil, b, idx, cmap, case, addr, fd, sig, fabi, imm, imm_rows, srefs=None, layout=None):
    out = {"H": {"H1_build": {"ok": True, "reason": None}}}
    imm_rows = [s for s in case["state"] if "immutable" in s]
    imm_done, imm_missing = patch_immutables(anvil, addr, imm_rows, imm, case, idx, addr) if imm_rows else ([], [])
    srows, sref_unresolved = sref_rows(case, srefs, layout) if srefs else ([], [])
    words, unresolved, merged = storage_words(case, addr, idx, srows)
    unresolved += sref_unresolved
    for slot, w, _ in words:
        C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(slot), C.u256_hex(w)])
    # CG2 mock
    mocks, ext_unresolved = {}, []
    for e in case.get("externals", []):
        call = e.get("call") or {}
        ra = call.get("receiver_address")
        if not ra or call.get("returns"):
            ext_unresolved.append({"slot": e.get("slot"), "reason": "no_receiver" if not ra else "returns_member"})
            continue
        maddr = "0x" + format(_addr_int(ra, case, addr), "040x")
        v = encode_value(e["value"], "", 32, case, addr, idx)
        for _, sel in call.get("selectors", []):
            mocks.setdefault(maddr, {})[sel] = v
    for maddr, sv in mocks.items():
        install_mock(anvil, maddr, sv)
    params, pinfo = param_args(case, fabi["inputs"], addr, idx, srefs)
    data = calldata(sig, params)
    ov, unsup = X.block_overrides(case.get("context"))
    sender = case["addresses"][case["sender"]]["hex"]
    # 가스 가격 0 — sender 잔고(케이스 칸이 아님)에 기대지 않는다. msg.value 가 있으면 sender 잔고를 그 값으로 둔다(기록).
    value = int(case.get("value") or 0)
    tx = {"from": sender, "to": addr, "data": data, "gas": hex(30_000_000), "gasPrice": "0x0", "value": hex(value)}
    if value:
        C.rpc(anvil.url, "anvil_setBalance", [sender, hex(value)])
    out["sender_balance_set"] = value or None
    case_slots = {s for s, _, _ in words}
    out["H"]["H2_materialize"] = {"ok": True, "reason": None}
    env_mocks = list(mocks)
    # 코드 없는 호출 대상이 더 나오지 않을 때까지 EnvMock 을 놓고 다시 실행한다. 라운드마다 env_mocks 가 하나 이상 늘고
    # 호출 대상 주소는 유한하므로 끝난다. (2026-12-12, B-2026-12-12-09: 예전 상한 3 라운드는 대상이 넷 이상이면
    # 마지막 대상을 코드 없는 채로 두고도 H3 를 ok 로 남겼다 — a15 Keep3rV2OracleFactory.work·Pool.getUserAccountData)
    # 안전 상한 MOCK_ROUNDS_MAX: 기본 mock 반환이 다음 호출 대상 주소를 만들면 종료가 보장되지 않는다. 닿으면 마지막 trace 의
    # 관찰 필드는 진단용으로 남기되 H3 를 실패(mock_rounds_exceeded)로 둔다 — 조용히 ok 로 두지 않는다. 집계는 H 성공만 쓰므로
    # 그 관찰 필드는 집계에 들지 않는다(B-2026-12-12-16, 사용자 승인 2026-12-12).
    rounds, exceeded = 0, None
    while True:
        rounds += 1
        try:
            tr = X.trace_call(anvil, tx, ov)
        except RuntimeError as e:
            raise Stage("H3_execute", "rpc_error", str(e)[:300])
        r = X.analyze_trace(tr, b, idx, cmap, anvil, addr, case_slots, fd, mock_addrs=env_mocks)
        new = sorted({c["to"] for c in r["codeless_calls"]} - set(env_mocks))
        if not new:
            break
        if rounds >= MOCK_ROUNDS_MAX:
            exceeded = new
            break
        for a in new:
            install_mock(anvil, a)
            env_mocks.append(a)
    out.update(r)
    if exceeded is not None:
        out["H"]["H3_execute"] = {"ok": False, "reason": "mock_rounds_exceeded",
                                  "detail": {"rounds": rounds, "new_codeless": exceeded}}
    elif r["codeless_calls"]:
        # mock 을 놓은 주소인데도 코드 없는 호출로 남았다 — 조용히 ok 로 두지 않는다
        out["H"]["H3_execute"] = {"ok": False, "reason": "codeless_left",
                                  "detail": sorted({c["to"] for c in r["codeless_calls"]})}
    else:
        out["H"]["H3_execute"] = {"ok": r["n_steps"] > 0, "reason": None if r["n_steps"] else "no_steps"}
    out["out_of_case_perturb"] = perturb_out_of_case(anvil, b, idx, cmap, tx, ov, addr, case_slots, fd, env_mocks, r,
                                                     tr.get("gas"))
    tfile = case["file"].split("/", 2)[2]
    # H4: 하네스가 아닌 프로젝트 소스의 문장이 하나라도 대응됨 (상속 modifier 가 다른 파일에서 revert 해도 관찰은 된 것이다)
    out["H"]["H4_observe"] = {"ok": any(s["file"] and not s["file"].startswith("__harness__") for s in r["statements"]),
                              "reason": None}
    out["in_target_file"] = any(s["file"] == tfile for s in r["statements"])
    out["materialize"] = {"storage_words": len(words), "unresolved": unresolved, "same_cell_merged": merged,
                          "storage_ref_params": {case["params"][i]["name"]: v for i, v in (srefs or {}).items()},
                          "storage_ref_rows": len(srows),
                          "param_defaulted": pinfo["defaulted"], "param_unused": pinfo["unused"],
                          "immutables": imm_done, "immutable_missing": imm_missing,
                          "cg2_mocks": {k: list(v) for k, v in mocks.items()}, "cg2_unresolved": ext_unresolved,
                          "env_mocks_default": [a for a in env_mocks if a not in mocks],
                          "context_unsupported": unsup, "mock_rounds": rounds}
    out["case_same_cell"] = case.get("same_cell")
    return out
