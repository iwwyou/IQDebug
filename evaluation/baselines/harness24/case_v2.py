"""새 케이스 형식(CASE_SCHEMA d2-a.1, evaluation/Dataset/cases_v2/) → 실행 기록 장치(exec_record.py) 입력.

함수 하나에 대해:
  H1  빌드 — norm_sources/<타깃>/ 를 work/<타깃>/exec_v2/<함수키>/ 로 복사해 forge 로 빌드(AST·build-info 포함).
      대상이 internal/private 이거나 추상 컨트랙트·라이브러리면 상속(또는 호출) 하네스를 더해 다시 빌드한다.
  H2  구체화 —
      배포(B-2026-12-13-103, 사용자 결정 2026-12-13 "응 그렇게 진행해줘…" — 생성자 건너뛰기(A), 모든 함수):
            생성자를 돌리지 않는다. 외부 라이브러리는 배포 계정(sender 와 다른 계정)으로 배포해 링크하고, 대상 주소 =
            그 계정의 다음 CREATE 주소에 런타임 코드(deployedBytecode, 런타임 linkReferences 채움)를 anvil_setCode 로 놓는다.
            대상 nonce 는 1(배포된 계약과 같게 — 대상 안 CREATE 주소가 같아진다). storage 는 비어 있다 — 케이스 칸 밖 = 0
            (CASE_SCHEMA §1-2). 예전 판(생성자 인자 0 → 별칭 → 1 시도, 생성자 storage 되돌리기)은 생성자가 코드 없는 주소를
            부르는 9 함수에서 ctor_revert 로 멈췄다(B-2026-12-13-100). 세 도구도 기준 실행의 런타임 코드를 놓으므로 같은 방식이다.
      immutable: 우리 빌드의 immutableReferences 를 이름으로 찾아 런타임 코드에 32 바이트를 써 넣는다(anvil_setCode).
            케이스에 없는 immutable 자리는 0 이다. 기준 실행이 대상 코드에서 그 자리의 PUSH32 를 실행했으면 H3 명시 실패
            (immutable_unprovided_read), 아니면 immutable_unprovided 에 read=false 로 기록만 한다(VERIFY_B-2026-12-13-102 회신 동의).
      storage: 케이스 `storage` 위치에 값을 인코딩하고, 같은 slot 의 다른 offset 은 한 word 로 합친다.
               같은 (slot, offset) 에 다른 값이면 멈춘다(생성기 same_cell 버그 신호).
      CG2: 수신자 주소에 EnvMock 을 놓고 selector 별 값을 storage 에 둔다. 반환 접근(`[i]`·`.멤버`)은 AST 반환 타입으로 정한
            word 자리에 둔다. 수신자 주소가 케이스에 없으면 실행 중 그 selector 를 받은 주소가 하나일 때 거기에 둔다.
            케이스가 준 수신자 주소든 실행 중 찾은 주소든 이미 코드(EnvMock 밖)가 있으면 mock 을 놓지 않고
            cg2_receiver_has_code 로 멈춘다 — 대상 자신(self)·배포된 계약의 코드를 덮지 않는다(B-2026-12-14-31).
            수신자가 프리컴파일 주소(0x01–0x11, 0x100)면 놓은 코드가 실행되지 않으므로 cg2_receiver_precompile 로 멈춘다 —
            받아들이는 실패가 아니라 결함 신호(경보)다. mock 기본 반환의 address·contract 자리는 MOCK_DEFAULT_ADDRESS 라
            정상 경로에서는 나오지 않는다(B-2026-12-14-39).
            (B-2026-12-14-42) 실행 중 수신자는 selector 가 아니라 그 행의 호출 자리(원문 호출식 `수신자 식.멤버(…)` 의 FunctionCall —
            CALL 명령 source map 을 감싸는 가장 안쪽 FunctionCall)에서 나간 호출로 정한다. 한 라운드에 실행 순서로 가장 먼저 불린 행
            하나만 묶고 다시 실행한다(늦은 라운드 값이 앞 호출에 묶이지 않게). 원문 호출식을 찾지 못하면 cg2_callsite_unresolved.
            마지막 실행에서 행의 호출 자리가 실행됐는데 묶인 수신자를 그 selector 로 부르지 않았으면 cg2_receiver_mismatch(경보).
            못 정하면 H2 실패(cg2_return_layout·cg2_receiver_ambiguous·cg2_receiver_has_code·cg2_value_conflict,
            (B-2026-12-15-351) 놓을 행에 selector 가 하나도 없으면 cg2_selector_missing — `cg2_keys`),
            끝까지 호출되지 않은 행은 cg2_not_called 로 기록(DECISIONS 27-37 (3)(4), 2026-12-12).
      그 밖의 외부 호출 대상(코드 없는 주소): 한 번 실행해 코드 없는 호출 대상을 찾아 EnvMock(기본 반환 word = 1)을 놓고
            다시 실행한다 — 새 대상이 나오지 않을 때까지(2026-12-12 전에는 최대 3 회). 놓은 주소는 `env_mocks` 로 기록 —
            "환경이 정한 값"(F-20). 그래도 코드 없는 호출이 남으면 H3 실패(codeless_left), 라운드가 안전 상한
            MOCK_ROUNDS_MAX(64)에 닿으면 H3 실패(mock_rounds_exceeded).
      대상 잔고: context["address(this).balance"] = 실행 중 `address(this).balance` 값(B). msg.value 가 실행 전에 더해지므로
            호출 전 대상 주소 잔고를 B − value 로 둔다(anvil_setBalance). B < value 면 있을 수 없는 입력이라 H2 실패
            (target_balance_below_value). 필드가 없으면 잔고를 놓지 않는다(배포 직후 0). (DECISIONS C7, 2026-12-12)
  H3  실행 — debug_traceCall (from = sender = tx.origin, blockOverrides = context, anvil chain id = context 의 chainid 또는 1).
  H4  관찰 — 대상 소스 파일의 문장이 trace 에 대응됨.
"""
import collections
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
# (B-2026-12-14-39, 사용자 결정 (ㄴ)) 반환형이 address·contract 인 word 자리의 mock 기본값. 예전엔 모든 정적 word 가 1 이라 주소로 쓰이면
# 0x…01(ecrecover 프리컴파일)이 되어, 그 주소로 풀린 CG2 값이 전달되지 않았다(LossProvisionPool·CompoundLens·TrancheFactory, B-38).
# 프리컴파일(0x01–0x11, 0x100)·케이스 주소 풀(0x10000 + N)·생성자 별칭(CTOR_ALIAS_BASE + N)·PROBE_ADDR(0xfe0b1) 과 겹치지 않는 코드 없는 주소다.
MOCK_DEFAULT_ADDRESS = 0xD0001
PRECOMPILES = frozenset(range(0x01, 0x12)) | {0x100}
MOCK_ROUNDS_MAX = 64        # 코드 없는 호출 대상 mock 라운드 안전 상한 — 닿으면 H3 실패(mock_rounds_exceeded)
# (B-2026-12-15-15, 검증 세션 결정 VERIFY_B-2026-12-15-12 (가) ②) 기준 블록 문맥 고정.
# 대상 호출은 debug_traceCall(…, "latest") 이라 케이스가 덮지 않은 블록 값은 최신 블록 = deploy_runtime 이 마지막에 캐는 빈 블록
# (기준 블록)에서 온다(탐침 실측: block.number = 그 블록 번호, block.timestamp = 그 블록 시각). 예전에는 그 시각이 벽시계,
# prevrandao 가 anvil 이 블록마다 무작위로 정하는 mixHash 라 같은 입력도 실행마다 기록이 달랐다
# (tv4 대 tv4b15: exec_env timestamp 122·prevrandao 147 함수, ERC721VaultFactory.mint 의 sstore 값 하나).
# - 시각: genesis = BASE_BLOCK_TIMESTAMP − GENESIS_GAP. 라이브러리 배포 블록은 직전 블록 + 1 초, 기준 블록은 BASE_BLOCK_TIMESTAMP.
#   값은 생성기 기본 문맥(make_cases.CONTEXT block.timestamp)과 같다. GENESIS_GAP 은 라이브러리 블록 수보다 넉넉한 여유다.
# - prevrandao: anvil 1.9.0 에 블록 mixHash 를 정하는 RPC 가 없다(anvil_setPrevRandao·hardhat_setPrevRandao = Method not found).
#   그래서 케이스 context 가 주지 않으면 blockOverrides random = BASE_PREVRANDAO(생성기 기본 문맥 값 1)로 놓는다.
# IQDebug 쪽에서 케이스가 주지 않은 블록 값은 ⊤ 라 어떤 구체 값도 그 안에 든다(검증 세션 근거).
BASE_BLOCK_TIMESTAMP = 1700000000
GENESIS_GAP = 86400
BASE_PREVRANDAO = 1
# (B-2026-12-15-16) EVM 규칙 고정. anvil 은 --hardfork 가 없으면 블록 시각으로 규칙을 고른다(anvil 1.9.0 실측, chain id 1·56 같음):
# 벽시계(2026) 시각이면 Osaka 라 예전 실행은 모두 Osaka 규칙이었다. 기준 블록 시각을 1700000000(2023-11)으로 고정하면 Cancun 이전
# 규칙이 되어 solc 0.8.38(forge 기본 evmVersion osaka) 코드의 MCOPY 가 invalid opcode 가 된다(ERC721VaultFactory.mint 의
# new TokenVault, 첫 스모크). 그래서 규칙을 시각과 떼어 osaka 로 명시한다 — 하네스 빌드의 evmVersion 이자 예전 실행이 실제로 받은 규칙이다.
EVM_HARDFORK = "osaka"
# blockOverrides 키 → 탐침(PROBE_FIELDS) 칸. block_env_check 가 놓은 값이 실제 실행 환경에 들어갔는지 대조한다.
OV_PROBE_FIELD = {"time": "block.timestamp", "number": "block.number", "coinbase": "block.coinbase",
                  "gasLimit": "block.gaslimit", "baseFee": "block.basefee", "random": "block.prevrandao"}

ENV_MOCK_SRC = """// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;
/// 환경 mock (harness/case_v2.py). 열쇠 k 는 먼저 keccak(msg.data)(인자까지 정한 행, B-2026-12-15-302), 거기 놓은 것이 없으면
/// keccak(abi.encode(sel))(selector 로 고르는 옛 꼴의 행·선언 반환형의 기본 응답). storage[k] = 놓은 word 수 n(0 = 없음),
/// storage[k + 1 + i] = 반환 word i (i < n). 반환은 word max(n, 8) 개이고 놓지 않은 word 는 1 이다
/// (튜플 앞부분도 디코딩되게). n = 1 이면 예전 판(word 하나 + 1 일곱 개)과 같은 바이트다.
/// (2026-12-12 B-2026-12-12-34: 튜플·struct 반환의 i 번째 word 에 값을 둔다 — DECISIONS 27-37 (4))
contract EnvMock {
    fallback(bytes calldata) external payable returns (bytes memory) {
        bytes32 k = keccak256(msg.data);
        uint256 n;
        assembly {
            n := sload(k)
        }
        if (n == 0) {
            k = keccak256(abi.encode(msg.sig));
            assembly {
                n := sload(k)
            }
        }
        uint256 len = n > 8 ? n : 8;
        bytes memory out = new bytes(len * 32);
        for (uint256 i = 0; i < len; i++) {
            uint256 w = 1;
            if (i < n) {
                assembly {
                    w := sload(add(k, add(i, 1)))
                }
            }
            assembly {
                mstore(add(add(out, 32), mul(i, 32)), w)
            }
        }
        return out;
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


def is_precompile(to):
    """CG2 수신자 경보(B-2026-12-14-39, 사용자 결정 (ㄱ)): 프리컴파일 주소면 anvil_setCode 로 놓은 코드가 실행되지 않는다."""
    return int(to, 16) in PRECOMPILES


def unmocked_kind(to):
    """(B-2026-12-15-365, VERIFY_B §18) 이름 없는 지점(놓지 않은 행)의 호출이 대역이 아닌 주소로 갔을 때의 셈 이름 — 셈만 하고 동작은 바꾸지 않는다.
    코드 없는 주소 찾기(exec_record `> 0x0a`)가 주소 0x0–0x0a 를 빼므로 거기에는 대역을 놓지 않는다: 주소 0 은 그 호출에서 되돌리고,
    프리컴파일은 프리컴파일이 답한다. 그 밖은 실제 코드(대상 자신·라이브러리·배포한 계약)가 답한다."""
    a = int(to, 16)
    return "unnamed_unmocked_zero" if a == 0 else "unnamed_unmocked_precompile" if a in PRECOMPILES else "unnamed_unmocked_code"


def cg2_receiver_code_ok(anvil, to, mock_code):
    """CG2 값을 놓을 수신자 주소에 코드가 없거나 EnvMock 코드뿐인가. 케이스가 준 주소와 실행 중 찾은 주소에 같은 규칙을 쓴다.
    거짓이면 호출하는 쪽이 H2 cg2_receiver_has_code 로 멈춘다 — mock 을 놓으면 그 주소의 실제 코드(대상 자신 포함)를 덮는다.
    (B-2026-12-14-31, 사용자 결정 A — NFTPermit.permit `IERC721Ownable(address(this)).ownerOf()` 가 대상 코드를 덮은 결함)"""
    code = (C.rpc(anvil.url, "eth_getCode", [to, "latest"]) or "0x").lower()
    return code in ("0x", "0x" + mock_code.removeprefix("0x"), mock_code)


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


def _unprovided_ctors(idx, cdef):
    """상속 사슬(선형화 순서)에서 아직 인자를 받지 못한, 파라미터 있는 생성자 [(계약 id, 생성자 노드)] (대상 계약 자신 포함).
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
    out = []
    for cid in lin:
        cf = _ctor_of(idx, cid)
        if cid in provided or not cf or not cf["parameters"]["parameters"]:
            continue
        out.append((cid, cf))
    return out


def _harness_ctor(idx, cdef):
    """하네스 생성자: 상속 사슬에서 아직 인자를 받지 못한 생성자(대상 계약 자신 포함, _unprovided_ctors)마다 파라미터를 받아 넘긴다."""
    decls, calls, k = [], [], 0
    for cid, cf in _unprovided_ctors(idx, cdef):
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
    # (B-2026-12-13-161) 미구현 함수가 있는 계약은 예전엔 빌드 전에 멈췄다(abstract_unimplemented). 이제 하네스가 그 함수마다
    # 표지 revert stub override 를 만들어 빌드한다 — 미구현 함수에 닿지 않는 경로는 그대로 실행되고, 닿으면 run_case 가
    # H3 unimplemented_reached 로 둔다(반환은 소스가 정하지 않는다 = 엔진 미구현 요약 ⊤ 와 같은 한계).
    stubs = _unimplemented_stubs(idx, cdef, solc) if kind == "contract" and not cdef.get("fullyImplemented", True) else ""
    params = fd["parameters"]["parameters"]
    rets = fd["returnParameters"]["parameters"]
    srefs = {i: f"__s{i}" for i, p in enumerate(params) if _is_storage_ref(p)}
    if srefs and kind != "library":
        raise Stage("H1_build", "storage_ref_param_external")   # 계약의 external 함수는 storage 참조를 받을 수 없다(도달 불가)
    # public/external 라이브러리 함수가 storage 참조를 받으면 직접 부를 수 없다(인자 = 호출자 storage 의 slot 번호).
    # 하네스가 `Lib.f(__s0, ...)` 를 부르면 solc 가 링크된 라이브러리로 DELEGATECALL 한다 — storage 는 하네스 것.
    # (B-2026-12-15-65) storage 참조가 없어도 public/external 라이브러리 함수는 모두 이 감싸개 길로 부른다.
    #   - solc 는 컨트랙트·struct 타입 파라미터를 가진 라이브러리 함수를 ABI JSON 에서 뺀다(methodIdentifiers 에만 있음) — 직접
    #     부르면 H2 function_not_in_abi 로 멈췄다(tv10 ConfiguratorLogic.updateVariableDebtToken).
    #   - 직접 CALL 길은 runtime_setcode 로 생성자가 건너뛰어져 라이브러리 호출 보호(PUSH20 박힌 주소 대조)가 우연히 지나가던 꼴이다.
    #     감싸개 길(DELEGATECALL)은 실제 쓰임과 같은 문맥이다(address(this) = 케이스 self, msg.sender·value 그대로).
    lib_via_harness = kind == "library" and not internal
    svars = "".join(f"    {_storage_decl_type(params[i])} internal {v};\n" for i, v in srefs.items())
    # (B-2026-12-14-16, H-b) 대상이 calldata 파라미터를 받으면 감싸개도 calldata 로 받아 그대로 넘긴다 —
    #   memory 로 받으면 memory → calldata 암묵 변환이 없어 solc 9553 으로 빌드가 멈춘다(internal 대상, 예 ConsiderationInternal).
    def _wrap_type(p):
        t = _type_text(p, True)
        return t[:-len(" memory")] + " calldata" if p.get("storageLocation") == "calldata" and t.endswith(" memory") else t
    pdecl = ", ".join(f"{_wrap_type(p)} p{i}" for i, p in enumerate(params) if i not in srefs)
    pargs = ", ".join(srefs.get(i, f"p{i}") for i in range(len(params)))
    rdecl = f" returns ({', '.join(_type_text(r, False) for r in rets)})" if rets else ""
    name = cdef["name"]
    if kind == "library":
        call = f"{name}.{fd['name']}({pargs})"          # 라이브러리 함수는 모두 감싸개로 부른다(위 lib_via_harness)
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
            f"pragma solidity {solc};\nimport \"../{file_rel}\";\n\n{head} {{\n{svars}{ctor}{body}{stubs}}}\n"), srefs


UNIMPL_MARK = "__harness_unimplemented:"     # stub revert 문자열 머리 — run_case 가 하네스 소스에서 이 표지로 stub 문장을 찾는다


def _solc_ge(solc, major, minor):
    m = re.match(r"\D*(\d+)\.(\d+)", solc or "")
    return bool(m) and (int(m.group(1)), int(m.group(2))) >= (major, minor)


def _stub_type(vd):
    """stub 서명에 쓸 타입 — 선언 그대로의 데이터 위치(storage·memory·calldata)를 지킨다(override 는 위치까지 같아야 한다)."""
    ts = vd["typeDescriptions"]["typeString"]
    if " function " in f" {ts} " or ts.startswith("function"):
        raise Stage("H1_build", "stub_function_type", ts)
    base = re.sub(r"\s+(storage|memory|calldata)(\s+(ref|pointer))?$", "", ts)
    base = re.sub(r"\b(struct|enum|contract|interface) ", "", base)
    loc = vd.get("storageLocation", "default")
    return base + (f" {loc}" if loc in ("storage", "memory", "calldata") else "")


def _fn_key(fd):
    """같은 함수인지 가르는 열쇠 — 외부에서 보이면 selector, 아니면 (이름, 파라미터 타입 문자열)."""
    if fd.get("functionSelector"):
        return ("sel", fd["functionSelector"])
    return ("int", fd.get("name"), tuple(p["typeDescriptions"]["typeString"] for p in fd["parameters"]["parameters"]))


def _unimplemented_stubs(idx, cdef, solc):
    """선형화 순서(가장 파생된 계약부터)로 함수를 보고, 가장 파생된 선언이 미구현(implemented = false)인 것마다
    `revert("__harness_unimplemented:<이름>")` stub override 를 만든다. public 상태변수 getter 가 구현한 selector 는 구현으로 본다.
    같은 함수를 여러 기반이 미구현으로 선언하면 override(A, B) 로 적는다(0.6 미만은 override 를 쓰지 않는다).
    (B-2026-12-15-10) override 목록에는 다른 선언이 이미 덮지 않은 선언(살아 있는 선언 — 어느 선언의 baseFunctions 에도 없는 것)의
    소유 계약만 넣는다. 덮인 기반까지 넣으면 solc 가 2353(Invalid contract specified in override list)으로 거부한다
    (tv4 OracleAbstract.read: OracleAbstract 가 IOracle.read 를 본문 없이 `virtual override` 로 다시 선언).
    정할 수 없으면(살아 있는 선언에 구현·미구현이 섞임) Stage — 조용히 건너뛰지 않는다."""
    lin = cdef.get("linearizedBaseContracts", [cdef["id"]])
    first, decls = {}, {}
    for cid in lin:
        c = idx.by_id.get(cid) or {}
        for n in c.get("nodes", []):
            if n.get("nodeType") == "VariableDeclaration" and n.get("functionSelector"):
                first.setdefault(("sel", n["functionSelector"]), ("var", n, c))
            if n.get("nodeType") != "FunctionDefinition" or n.get("kind") not in ("function", None):
                continue
            k = _fn_key(n)
            first.setdefault(k, ("fn", n, c))
            decls.setdefault(k, []).append((n, c))
    out = []
    for k, (what, n, c) in first.items():
        if what != "fn" or n.get("implemented", True):
            continue
        covered = {b for d, _ in decls[k] for b in (d.get("baseFunctions") or [])}
        ds = [(d, cc) for d, cc in decls[k] if d.get("id") not in covered]
        if not ds:
            raise Stage("H1_build", "stub_override_cycle", n.get("name"))   # 모든 선언이 서로를 덮음 — AST 가 이상하다
        if any(d.get("implemented", True) for d, _ in ds):
            raise Stage("H1_build", "stub_override_ambiguous", n.get("name"))
        vis = n.get("visibility", "internal")
        mut = n.get("stateMutability", "nonpayable")
        ps = ", ".join(f"{_stub_type(p)} p{i}" for i, p in enumerate(n["parameters"]["parameters"]))
        rs = [_stub_type(r) for r in n["returnParameters"]["parameters"]]
        rdecl = f" returns ({', '.join(rs)})" if rs else ""
        ov = ""
        if _solc_ge(solc, 0, 6):
            owners = sorted({cc["name"] for _, cc in ds})
            ov = " override" if len(owners) == 1 else f" override({', '.join(owners)})"
        mut_s = "" if mut == "nonpayable" else f" {mut}"
        out.append(f"    function {n['name']}({ps}) {vis}{mut_s}{ov}{rdecl} {{ revert(\"{UNIMPL_MARK}{n['name']}\"); }}\n")
    if not out:
        # (B-2026-12-15-47) solc 의 fullyImplemented = false 원인은 둘이다 — 미구현 함수, 또는 인자를 받지 못한 기반 생성자
        # (`abstract contract P is O` 가 O(args) 를 주지 않음, tv7 Pausable). 뒤의 것은 _harness_ctor 가 하네스 생성자에서 받아
        # 넘기고 배포는 런타임 코드를 놓으므로(생성자를 돌리지 않음) stub 이 필요 없다. 둘 다 아니면 지금처럼 멈춘다.
        if any(cid != cdef["id"] for cid, _ in _unprovided_ctors(idx, cdef)):
            return ""
        raise Stage("H1_build", "stub_none_found")      # fullyImplemented = false 인데 미구현 함수도, 인자 못 받은 기반 생성자도 없다
    return "".join(out)


def unimplemented_reached(b, statements):
    """기록된 문장 중 하네스 stub 의 revert 문장 → 닿은 미구현 함수 이름 목록(정렬). catch 로 삼켜져도 닿은 것으로 센다."""
    src = (b.get("srcs") or {}).get(f"src/{C.HARNESS_DIR}/H.sol")
    if not src:
        return []
    marks = [(m.start(), m.group(1).decode()) for m in re.finditer(rb'revert\("' + UNIMPL_MARK.encode() + rb'(\w+)"\)', src)]
    hit = set()
    for s in statements or []:
        sid = s.get("id") or ""
        if not sid.startswith(f"{C.HARNESS_DIR}/"):
            continue
        _f, off, ln = sid.rsplit(":", 2)
        off, ln = int(off), int(ln)
        for p, name in marks:
            if off <= p < off + ln:
                hit.add(name)
    return sorted(hit)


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
                pin_next_block_time(anvil)                  # (B-2026-12-15-15) 라이브러리 블록 = 직전 블록 + 1 초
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


def pin_next_block_time(anvil, ts=None):
    """(B-2026-12-15-15) 다음에 캘 블록의 시각을 정한다. ts 가 없으면 최신 블록 시각 + 1 — genesis 가 고정이라 결정적이다."""
    if ts is None:
        ts = int(C.rpc(anvil.url, "eth_getBlockByNumber", ["latest", False])["timestamp"], 16) + 1
    C.rpc(anvil.url, "evm_setNextBlockTimestamp", [hex(ts)])
    return ts


def deploy_runtime(anvil, b, art_key):
    """(A) 생성자 건너뛰기: 라이브러리 배포·링크 → 배포 계정의 다음 CREATE 주소에 런타임 코드를 놓는다(nonce 1).
    반환 (주소, 링크한 라이브러리 수, 런타임 링크 자리 수). 생성 코드의 링크(link_creation)는 라이브러리를 배포하기 위해서만 쓴다."""
    acct = C.rpc(anvil.url, "eth_accounts", [])[DEPLOYER_IDX]
    linked = {}
    link_creation(anvil, b, art_key, acct, linked)          # 필요한 라이브러리 배포(재귀) — 생성 코드 자체는 보내지 않는다
    linked.pop("__visiting__", None)
    a = b["arts"][art_key]
    code = a["code"]                                        # deployedBytecode, "0x" 없음
    n_rt = 0
    for file, libs in (a.get("deployed_link_refs") or {}).items():
        for lib, refs in libs.items():
            k = f"{file}:{lib}"
            if k not in linked:
                raise Stage("H2_materialize", "runtime_library_not_linked", k)
            ah = linked[k][2:].lower()
            for r in refs:
                s = 2 * r["start"]
                assert r["length"] == 20 and code[s:s + 3] == "__$", (k, r)
                code = code[:s] + ah + code[s + 40:]
                n_rt += 1
    if "__$" in code:
        raise Stage("H2_materialize", "runtime_link_unresolved", art_key)
    nonce = int(C.rpc(anvil.url, "eth_getTransactionCount", [acct, "latest"]), 16)
    rc, out, _ = C.run([C.CAST, "compute-address", "--nonce", str(nonce), acct])
    m = re.search(r"0x[0-9a-fA-F]{40}", out or "")
    if rc != 0 or not m:
        raise Stage("H2_materialize", "compute_address_failed", (out or "")[-300:])
    addr = m.group(0).lower()                               # cast 는 체크섬 표기를 낸다 — 기록·계획의 주소 표기(소문자)와 맞춘다
    C.rpc(anvil.url, "anvil_setCode", [addr, "0x" + code])
    C.rpc(anvil.url, "anvil_setNonce", [addr, hex(1)])
    # 옛 판의 배포 트랜잭션 블록 자리에 빈 블록 하나를 캔다 — 기준 실행의 기본 블록 문맥(케이스가 덮지 않은 block.number·timestamp 의
    # 바탕인 최신 블록)을 옛 판과 같게 두고, genesis(0) 블록의 예외적 값(block.number − 1 등)을 피한다(B-2026-12-13-108).
    pin_next_block_time(anvil, BASE_BLOCK_TIMESTAMP)        # (B-2026-12-15-15) 기준 블록 시각 고정
    C.rpc(anvil.url, "evm_mine", [])
    ts = int(C.rpc(anvil.url, "eth_getBlockByNumber", ["latest", False])["timestamp"], 16)
    if ts != BASE_BLOCK_TIMESTAMP:
        raise Stage("H2_materialize", "base_block_timestamp_mismatch", {"want": BASE_BLOCK_TIMESTAMP, "got": ts})
    return addr, len(linked), n_rt


def _path_segments(path):
    """'a.b[k][f(x)].c' → [("name","a"), ("mem","b"), ("idx","k"), ("idx","f(x)"), ("mem","c")]."""
    segs, i, n, cur = [], 0, len(path), ""
    while i < n:
        ch = path[i]
        if ch == "[":
            if cur:
                segs.append(("mem" if segs else "name", cur)); cur = ""
            d, j = 1, i + 1
            while j < n and d:
                d += {"[": 1, "]": -1}.get(path[j], 0)
                j += 1
            segs.append(("idx", path[i + 1:j - 1]))
            i = j
            continue
        if ch == ".":
            if cur:
                segs.append(("mem" if segs else "name", cur)); cur = ""
            i += 1
            continue
        cur += ch
        i += 1
    if cur:
        segs.append(("mem" if segs else "name", cur))
    return segs


def slot_structure(path, layout, st=None, is_length=False):
    """C_slot(EXPERIMENT_PLAN B.1): 상태 줄 하나의 storage binding 구조 표지. 같은 줄이 여러 표지를 가질 수 있다.
    mapping(깊이)·dynamic(동적 배열 원소·길이)·static_array·struct·string(bytes 인코딩)·
    packed(slot 을 다른 값과 나눠 씀: 같은 컨테이너(상태변수 목록·struct 멤버)에 같은 slot 의 다른 항목이 있거나, 16 바이트 이하 원소(둘 이상이 한 slot 에 듦)의 배열 원소).
    layout 으로 경로를 따라가며 정한다. 풀지 못하면 unresolved."""
    f = collections.Counter()
    segs = _path_segments(path)
    if not segs or not layout:
        return {"unresolved": 1}
    types = layout.get("types") or {}
    root = next((v for v in layout.get("storage") or [] if v["label"] == segs[0][1]), None)
    if root is None:
        return {"unresolved": 1}
    t = root["type"]
    shares = sum(1 for v in layout.get("storage") or [] if v["slot"] == root["slot"]) > 1
    for kind, val in segs[1:]:
        T = types.get(t) or {}
        if kind == "idx":
            enc = T.get("encoding")
            if enc == "mapping":
                f["mapping"] += 1
                t = T.get("value")
                shares = False
            else:
                f["dynamic" if enc == "dynamic_array" else "static_array"] += 1
                t = T.get("base")
                shares = 2 * int((types.get(t) or {}).get("numberOfBytes") or 32) <= 32   # 원소 둘 이상이 한 slot 에 들어감
        else:
            mems = T.get("members") or []
            mem = next((m for m in mems if m["label"] == val), None)
            if mem is None:
                return {"unresolved": 1}
            f["struct"] += 1
            t = mem["type"]
            shares = sum(1 for m in mems if m["slot"] == mem["slot"]) > 1
    T = types.get(t) or {}
    if is_length:
        f["dynamic"] += 1
    else:
        if T.get("encoding") == "bytes":
            f["string"] += 1
        if shares:
            f["packed"] += 1
    return dict(f)


def base_prep(case, rec, layout, deploy, exposed):
    """기준 실행 층의 준비 요구량(EXPERIMENT_PLAN B.1, B-2026-12-13-103 / 사용자 결정 2026-12-13). 케이스 명세와 하네스가
    한 일만 센다 — 도구별 수(A_slot_tool·L_add·F_cli 등)는 워크플로 층(inject_v2.tool_prep)이 센다. 합산 점수는 만들지 않는다."""
    m = rec.get("materialize") or {}
    rows = [r for r in case["state"] if "immutable" not in r]
    imm_rows = [r for r in case["state"] if "immutable" in r]
    sref_fields = sum(len(p.get("fields") or []) for p in case["params"])
    c_slot = collections.Counter()
    for r in rows:
        f = slot_structure(r["path"], layout, r.get("storage"), is_length="length" in r and "value" not in r)
        if not f:
            c_slot["simple"] += 1
        for k, v in f.items():
            c_slot[k] += 1
        if f.get("mapping", 0) >= 2:
            c_slot["nested_mapping"] += 1
    n_cg2, n_env = len(m.get("cg2_mocks") or {}), len(m.get("env_mocks_default") or [])
    libs = (deploy or {}).get("libraries_linked") or 0
    tb = "address(this).balance" in (case.get("context") or {})
    out = {
        "layer": "base" if deploy is not None else "spec_only",     # spec_only = 빌드·배포 전에 멈춘 행 — 하네스가 한 일(A_*)은 없다
        "R_input": {"params": len(case["params"]), "sender": 1, "value": int(bool(case.get("value"))),
                    "total": len(case["params"]) + 1 + int(bool(case.get("value")))},
        "R_state": {"storage_rows": len(rows), "immutable_rows": len(imm_rows), "storage_ref_fields": sref_fields,
                    "total": len(rows) + len(imm_rows) + sref_fields},
        "R_env": {"context": len(case.get("context") or {}), "total": len(case.get("context") or {})},
        "R_dep": {"cg2_receivers": n_cg2, "env_mocks": n_env, "libraries": libs,
                  # 생성자 외부 의존(ctor_deps, 구현 세션 정적 집계) — run_exec_v2 가 채운다. 하네스는 (A)로 생성자를 돌리지 않으므로,
                  # 이 수는 도구가 실제 배포 경로를 쓸 때의 준비 요구량이다. 시간은 etch 경로로 재고, 이 수는 준비 요구량으로만 보고한다.
                  "ctor": None,
                  "total_runtime": n_cg2 + n_env + libs},
        "C_slot": {"rows": len(rows), **dict(c_slot)},
        "A_code_harness": 1 + libs + n_cg2 + n_env,      # 하네스가 놓은 실행 코드: 대상 + 라이브러리 + mock
        "A_env": {"node_start": 1, "code_set": 1 + libs + n_cg2 + n_env, "library_deploy": libs,
                  "runtime_link_refs": (deploy or {}).get("runtime_link_refs") or 0,
                  "immutable_patch": sum(1 for x in m.get("immutables") or [] if not x.get("fixed")),
                  "immutable_fixed_patch": sum(1 for x in m.get("immutables") or [] if x.get("fixed")),   # 입력 아님(d2-b.5)
                  "storage_words": m.get("storage_words") or 0,
                  "target_balance": int(tb), "target_nonce": 1, "mock_rounds": m.get("mock_rounds")},
        "A_access": {"harness_contract": int(bool(rec.get("harness"))), "exposed_call": int(bool(exposed)),
                     "public_entry": 0},
        "E_src": {"private_patch_lines": int(bool(rec.get("private_patched")))},
    }
    if deploy is None:
        for k in ("A_code_harness", "A_env", "A_access", "E_src"):
            out[k] = None
        out["C_slot"] = {"rows": len(rows), "unresolved": len(rows)}
    return out


def unprovided_immutables(imm, done, push32_pcs):
    """케이스가 주지 않은 immutable(빌드의 immutableReferences 중 patch_immutables 가 쓰지 않은 것) → [{name, declared_in,
    refs, read}]. read = 대상 코드에서 그 자리(start − 1)의 PUSH32 를 실행했는가(exec_record._target_push32_pcs)."""
    used = {(d["name"], d.get("declared_in")) for d in done}
    pcs = set(push32_pcs or [])
    out = []
    for nm, cands in sorted(imm.items()):
        for c in cands:
            if (nm, c["declared_in"]) in used:
                continue
            starts = [x["start"] for x in c["refs"]]
            out.append({"name": nm, "declared_in": c["declared_in"], "refs": starts,
                        "read": any(st - 1 in pcs for st in starts)})
    return out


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
        done.append({"name": nm, "declared_in": cands[0]["declared_in"], "value": hex(v), "fixed": bool(r.get("fixed")),
                     "refs": [x["start"] for x in cands[0]["refs"]],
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


def mock_key(k):
    """mock 의 열쇠 → ("sel", selector) | ("cd", calldata). 글 하나면 selector(옛 꼴과 선언 반환형의 기본 응답)."""
    return ("sel", k) if isinstance(k, str) else k


def key_text(k):
    """기록에 적는 열쇠의 글: selector 는 예전처럼 "0x…", calldata 는 "cd:0x…"(B-2026-12-15-302)."""
    kind, v = mock_key(k)
    return v if kind == "sel" else "cd:" + v


def merge_mock_words(dyn, sv):
    """(B-2026-12-14-39) 같은 selector 에 CG2 값(sv)과 기본 응답(dyn)이 둘 다 있으면 word 마다 CG2 값을 앞세우고 나머지 자리는
    기본 응답(주소 자리 MOCK_DEFAULT_ADDRESS·동적 offset)을 둔다. 예전엔 selector 단위로 sv 가 dyn 을 통째로 덮어 나머지 자리가 1 이었다.
    (B-2026-12-15-302) sv 의 열쇠가 calldata 면 그 앞 4 바이트의 selector 의 기본 응답을 바탕으로 한다."""
    out = {mock_key(k): v for k, v in dyn.items()}
    for key, val in sv.items():
        key = mock_key(key)
        words = list(val) if isinstance(val, list) else [val]
        base = list(dyn.get(key[1][:10]) or [])
        n = max(len(base), len(words))
        base += [None] * (n - len(base))
        words += [None] * (n - len(words))
        out[key] = [w if w is not None else b for w, b in zip(words, base)]
    return out


def install_mock(anvil, addr, sel_values=None):
    """sel_values = {열쇠: 반환 word 목록 또는 word 하나}. 열쇠는 selector 글(옛 꼴) 또는 ("sel"|"cd", 글). 목록의 None 자리는 기본 word 1.
    storage 자리: selector → keccak(abi.encode(bytes4)), calldata → keccak(calldata)(EnvMock 과 같음)."""
    C.rpc(anvil.url, "anvil_setCode", [addr, env_mock_code()])
    for key, val in (sel_values or {}).items():
        kind, v = mock_key(key)
        words = val if isinstance(val, list) else [val]
        k = int(X_keccak(bytes.fromhex(v[2:]).ljust(32, b"\0") if kind == "sel" else bytes.fromhex(v[2:])), 16)
        C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(k), C.u256_hex(len(words))])
        for i, w in enumerate(words):
            C.rpc(anvil.url, "anvil_setStorageAt",
                  [addr, C.u256_hex(k + 1 + i), C.u256_hex(MOCK_DEFAULT_WORD if w is None else w)])


# ------------------------------------------------------------------ 외부 반환 행(externals) 읽기 — 한 곳(B-2026-12-15-302)

def ext_rows(case):
    """(v24, CASE_SCHEMA 다음 판 — interface 조회 통째, DECISIONS D2-73) 케이스의 externals → 행 목록. 한 행 = 엔진 칸 하나 = 이름 하나.
    {slot, call, canonical, sites[{file, src, line}], site_named, function, selectors[(σ, selector 소문자)], tail(반환 접근), value, has_value, args}.
    옛 꼴(sites·site_named 가 없는 행 — selector·calldata·unnamed 행)은 H2 old_case_form 으로 멈춘다. 옛 꼴은 harness/(v23 재현용)가 읽는다."""
    out = []
    for e in case.get("externals") or []:
        call = e.get("call") or {}
        if "sites" not in e or "site_named" not in e or not call.get("canonical"):
            raise Stage("H2_materialize", "old_case_form", {"slot": e.get("slot", e.get("key"))})
        sel = call.get("selector")
        out.append({"slot": e["slot"], "call": call, "canonical": call["canonical"], "sites": e["sites"], "site_named": bool(e["site_named"]),
                    "function": call.get("function"), "selectors": [(call.get("sig") or call.get("function"), sel.lower())] if sel else [],
                    "tail": call.get("tail"), "value": e.get("value"), "has_value": e.get("value") is not None, "args": call.get("args")})
    return out


def site_ids(b, idx, sites, slot):
    """(v24) 행의 자리 목록 [{file(norm_sources/<타깃>/ 안 상대 경로), src "시작:길이"}] → 이 빌드의 FunctionCall id 집합.
    src 가 이 빌드의 FunctionCall 과 꼭 맞지 않으면 H2 cg2_site_unresolved — 생성기와 하네스의 소스가 어긋났다는 결함 신호다."""
    fid = {X._rel(p): f for f, p in b["id2path"].items()}
    ids = set()
    for s in sites or []:
        f = fid.get(s.get("file"))
        try:
            st, ln = (int(v) for v in str(s.get("src")).split(":")[:2])
        except ValueError:
            f = None
        hit = [n for (ss, ll, n) in idx.fcalls.get(f, ()) if ss == st and ll == ln] if f is not None else []
        if len(hit) != 1:
            raise Stage("H2_materialize", "cg2_site_unresolved", {"slot": slot, "site": s, "found": len(hit)})
        ids.add(hit[0]["id"])
    if not ids:
        raise Stage("H2_materialize", "cg2_site_unresolved", {"slot": slot, "site": None, "found": 0})
    return ids


def cg2_calls(case, b, idx, addr):
    """(v24, IRETURN_WHOLE_HARNESS 2 판 2 절) 행을 호출(정규 글 canonical) 단위로 모은다 — 같은 호출의 반환 접근(tail)이 다른 행은 한 호출의 다른 word 다.
    → (calls, site_calls {FunctionCall id: [호출]}, blank [{slot, sites}]). 호출 = {canonical, slots, sites, sels, words {자리: (값, slot)}, x, data, norow}.
    자리를 다른 호출과 나누는 호출만 인자로 calldata 를 계산한다(ext_calldata — 지금 EXT_ARG_MODE). 계산할 수 없으면 cg2_shared_site_args."""
    calls, blank = {}, []
    for x in ext_rows(case):
        ids = site_ids(b, idx, x["sites"], x["slot"])
        if not x["has_value"]:                   # 생성기가 비운 행(자리를 나누는데 인자를 계산하지 못함) — 놓지 않고 센다
            blank.append({"slot": x["slot"], "sites": ids})
            continue
        if not x["selectors"]:
            raise Stage("H2_materialize", "cg2_selector_missing", {"slot": x["slot"], "function": x["function"]})
        c = calls.get(x["canonical"])
        if c is None:
            ra = (x["call"] or {}).get("receiver_address")      # (B-2026-12-15-540, 뿌리 B) 케이스가 준 받는 주소 — 한 자리의 후보가 calldata 로 갈리지 않을 때 쓴다
            c = calls[x["canonical"]] = {"canonical": x["canonical"], "slots": [], "sites": ids, "sels": {s for _, s in x["selectors"]},
                                         "words": {}, "x": x, "data": None, "norow": None,
                                         "to": _addr_int(ra, case, addr) if isinstance(ra, str) and (ra in case["addresses"] or ra == "self") else None}
        elif c["sites"] != ids or c["sels"] != {s for _, s in x["selectors"]}:
            raise Stage("H2_materialize", "cg2_call_rows_differ", {"canonical": x["canonical"], "slot": x["slot"]})
        v = encode_value(x["value"], "", 32, case, addr, idx)
        de = return_dyn_elem(idx, x["selectors"], x["tail"], ids) if x["tail"] else None
        if de is not None:                       # (B-2026-12-15-540, 뿌리 A) 동적 배열 원소 — 호출을 다 모은 뒤 반환 전체를 ABI 로 만든다
            k_, i_, c["outs"] = de
            got = c.setdefault("dyn", {}).setdefault(k_, {})
            if i_ in got and got[i_][0] != v:
                raise Stage("H2_materialize", "cg2_site_collision", {"canonical": x["canonical"], "element": [k_, i_],
                                                                     "slots": [got[i_][1], x["slot"]]})
            got[i_] = (v, x["slot"])
            c["slots"].append(x["slot"])
            continue
        pos = return_word_index(idx, x["selectors"], x["tail"], ids) if x["tail"] else 0
        if pos in c["words"] and c["words"][pos][0] != v:
            raise Stage("H2_materialize", "cg2_site_collision", {"canonical": x["canonical"], "word": pos,
                                                                 "slots": [c["words"][pos][1], x["slot"]]})
        c["words"][pos] = (v, x["slot"])
        c["slots"].append(x["slot"])
    for c in calls.values():                     # (B-2026-12-15-540, 뿌리 A) 동적 배열 원소가 있는 호출의 반환 전체
        if not c.get("dyn"):
            continue
        for pos, v in dyn_return_words(idx, c["outs"], {k: {i: w[0] for i, w in e.items()} for k, e in c["dyn"].items()}, c["x"]["tail"]).items():
            if pos in c["words"] and c["words"][pos][0] != v:
                raise Stage("H2_materialize", "cg2_site_collision", {"canonical": c["canonical"], "word": pos, "slots": [c["words"][pos][1], "<abi>"]})
            c["words"].setdefault(pos, (v, "<abi>"))
    site_calls = collections.defaultdict(list)
    for c in calls.values():
        for i in c["sites"]:
            site_calls[i].append(c)
    shared = {i for i, cs in site_calls.items() if len(cs) > 1}
    for c in calls.values():
        if not c["sites"] & shared:
            continue
        if c["x"]["args"] is None:
            raise Stage("H2_materialize", "cg2_shared_site_args", {"canonical": c["canonical"], "why": "no_args"})
        try:
            c["data"] = ext_calldata(c["x"], case, addr, idx)
        except NoRow as why:                     # 이 돌림에서 인자 식이 되돌린다 — 그 자리에서 이 호출은 나가지 않아야 한다
            c["norow"] = str(why)
        except ArgObserve:
            raise Stage("H2_materialize", "cg2_shared_site_args", {"canonical": c["canonical"], "why": "expr_null"})
    return calls, site_calls, blank


def pick_call(cs, data, to=None):
    """한 자리의 호출 후보 cs 가운데 실행된 calldata 의 호출. 후보가 하나면 그것(인자를 보지 않는다 — 반복 안 자리도 같은 값).
    (B-2026-12-15-540, 뿌리 B) calldata 가 같은 후보가 둘 이상이면 케이스가 준 받는 주소(c["to"])가 실행의 to 와 같은 것으로 고른다.
    그런 후보가 둘 이상이고 값(word)이 서로 다르면 같은 (주소, calldata)에 다른 값 = C-51 cg2_site_collision. 고를 수 없으면 None(→ args_mismatch)."""
    if len(cs) == 1:
        return cs[0]
    m = [c for c in cs if c["data"] == data]
    if len(m) == 1:
        return m[0]
    if len(m) > 1 and to is not None:
        ti = int(to, 16) if isinstance(to, str) else to
        hit = [c for c in m if c.get("to") is not None and c["to"] == ti]
        if len(hit) == 1:
            return hit[0]
        if len(hit) > 1:
            if all(h["words"] == hit[0]["words"] for h in hit):
                return hit[0]
            raise Stage("H2_materialize", "cg2_site_collision", {"canonical": sorted(h["canonical"] for h in hit), "receiver": to,
                                                                 "calldata": (data or "")[:202]})
    return None


def answer_counts(execs, site_calls, placed, env_mocks, blank_sites):
    """(v24) 대역이 무엇으로 답했나. execs = [(자리, to, selector, data)]. 자리 값(site_value)·그중 받는 주소 0(site_zero_address)·
    생성기가 비운 행의 자리(blank_default)·그 밖의 기본 응답(default)·대역 밖 주소(unmocked_zero·unmocked_precompile·unmocked_code)."""
    out = collections.Counter()
    for site, to, sel, data in execs:
        if site in site_calls and (to, data) in placed:
            out["site_value"] += 1
            if int(to, 16) == 0:
                out["site_zero_address"] += 1
        elif to not in env_mocks:
            out[unmocked_kind(to).replace("unnamed_", "")] += 1
        else:
            out["blank_default" if site in blank_sites else "default"] += 1
    return dict(out)


def cg2_keys(x, data, observe):
    """(B-2026-12-15-351) 놓는 CG2 행(x = ext_rows 의 원소)의 mock 열쇠 목록. 관찰할 행 = [](열쇠는 실행에서 정함),
    calldata 가 있으면 [("cd", calldata)], 아니면 selector 마다 [("sel", selector)].
    selector 가 하나도 없으면 cg2_selector_missing 으로 명시 실패한다 — 예전 판은 열쇠가 [] 라 아무것도 놓지 않고 지나갔다:
    케이스가 받는 쪽 주소를 주면 빈 대역이 기본 word 1 을 돌려줘 IQDebug 입력과 조용히 어긋났고, 실행 중 찾는 쪽이면
    묶이지 않아 cg2_not_called(실패 아님)로 남았다(B-2026-12-15-349 2 (다), 검증 세션 동의 VERIFY_B §13).
    반환 접근이 있는 행은 이보다 앞서 return_word_index 가 cg2_return_layout no_function 으로, calldata 꼴은 ext_calldata 가
    cg2_args_selector 로 멈추므로 이 실패에 닿는 것은 옛 꼴(selector 꼴)·반환 접근 없음 행이다."""
    if observe:
        return []
    if data:
        return [("cd", data)]
    sels = [sel for _, sel in x["selectors"]]
    if not sels:
        raise Stage("H2_materialize", "cg2_selector_missing", {"slot": x["slot"], "function": x["function"], "form": x["form"]})
    return [("sel", s) for s in sels]


ARG_LEAF = re.compile(r"(u?int\d*|address|bool|bytes\d*|string)")

# (B-2026-12-15-331, B-308 4 (1)(2)(6)) 인자 값을 어떻게 정하나.
#   "fixed" = 기준 실행·시간 실험·준비 작업: 입력이 생성기의 기준점 그대로다. expr 가 있으면 계산해 value 와 견주고(다르면 cg2_expr_value_mismatch,
#             생성기 결함), 놓는 값은 value 다. expr 가 없으면(null) value.
#   "range" = 범위 실험(range_exec 의 느린 길·빠른 길): 칸 값이 조합마다 바뀐다. expr 를 그 돌림의 값으로 계산해 쓴다. expr 가 null 인 인자는
#             실행에서 관찰한다(ArgObserve → run_case 의 라운드 루프). value 는 쓰지 않는다.
EXT_ARG_MODE = "fixed"


class NoRow(Exception):
    """(B-308 4 (1)) 인자 식이 Solidity 0.8 에서 되돌린다(checked 넘침·0 나누기·enum 범위 밖) — 이 돌림에서는 호출 전에 대상이 되돌려지므로
    이 행을 놓지 않는다. 그런데도 그 자리에서 그 selector 로 호출이 나가면 run_case 가 cg2_args_mismatch 로 둔다."""


class ArgObserve(Exception):
    """(B-308 4 (6)) range 모드에서 expr 가 null 인 인자 — calldata 를 실행에서 관찰해 채운다."""


_TY_INT = re.compile(r"(u?)int(\d+)")
_TY_BYTES = re.compile(r"bytes(\d+)")


def _expr_fail(why, **kw):
    return Stage("H2_materialize", "cg2_expr_format", {"why": why, **kw})


def expr_type(t):
    """타입 글 → ("int", signed, bits) | ("addr", False, 160) | ("bool", False, 1) | ("bytes", False, 8N). 하네스는 이 넷만 안다(B-312 2)."""
    if t is None:
        return None
    m = _TY_INT.fullmatch(t)
    if m and 8 <= int(m.group(2)) <= 256 and int(m.group(2)) % 8 == 0:
        return ("int", m.group(1) == "", int(m.group(2)))
    if t == "address":
        return ("addr", False, 160)
    if t == "bool":
        return ("bool", False, 1)
    m = _TY_BYTES.fullmatch(t)
    if m and 1 <= int(m.group(1)) <= 32:
        return ("bytes", False, 8 * int(m.group(1)))
    raise _expr_fail("unknown_type", type=t)


def _rng(ty):
    k, signed, bits = ty
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed else (0, (1 << bits) - 1)


def _wrap(v, ty):
    """감아 돌림(unchecked·명시 형변환): 비트 수로 자르고 부호 있는 타입이면 2 의 보수로 읽는다."""
    k, signed, bits = ty
    v &= (1 << bits) - 1
    return v - (1 << bits) if signed and v >> (bits - 1) else v


def _checked(v, ty, unchecked):
    lo, hi = _rng(ty)
    if lo <= v <= hi:
        return v
    if unchecked:
        return _wrap(v, ty)
    raise NoRow("overflow")


def _tdiv(a, b):
    """0 쪽으로 자르는 나눗셈(Solidity)."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def _plain_value(v, ty_text, case, addr, idx):
    """케이스의 값 하나 → 정수(부호 있는 값은 음수 그대로). 타입을 모르면 값의 꼴로 읽는다(별칭·self = 주소, "0x…" = 정수, bool)."""
    if isinstance(v, bool) or v in ("true", "false"):
        return 1 if v in (True, "true") else 0
    t = ty_text or ""
    if t.startswith("enum "):
        return enum_index(idx, t, v) if isinstance(v, str) else int(v)
    if isinstance(v, str):
        if v == "self" or v in case["addresses"]:
            return _addr_int(v, case, addr)
        if re.fullmatch(r"0x[0-9a-fA-F]*", v):
            return int(v, 16)
        if re.fullmatch(r"-?\d+", v):
            return int(v)
        raise _expr_fail("untyped_value", value=v[:80], type=ty_text)
    if isinstance(v, int):
        return v
    raise _expr_fail("value_shape", value=str(v)[:80])


CTX_TYPES = {"msg.sender": "address", "tx.origin": "address", "block.coinbase": "address"}
SELF_KEYS = ("this", "address(this)")          # (B-2026-12-15-387) expr_slot 의 마지막 자리: 배포 주소(addresses.self)
SENDER_KEYS = ("msg.sender", "tx.origin")      # (B-2026-12-15-387) expr_slot 의 마지막 자리: 케이스 sender


def expr_slot(case, key, addr, idx):
    """(B-312 2, B-313 1) slot 마디의 열쇠 → (값, 타입 글 | None). 찾는 곳: state[].slot·params[].fields[].slot·externals[] 의 slot(키)
    → params[].name → context 열쇠. 모두 견주어 하나에만 걸려야 한다 — 둘 이상이거나 없으면 cg2_expr_slot_unknown(생성기 결함).
    (range.vars[].slot 은 늘 state·params 행 하나를 가리키므로 따로 보지 않는다 — range_exec.cells_of 가 그것을 검사한다.)"""
    hits = []
    for s in case.get("state") or []:
        if s.get("slot") == key:
            hits.append(("state", s.get("value"), (s.get("storage") or {}).get("type") or s.get("type")))
    for p in case.get("params") or []:
        for f in p.get("fields") or []:
            if f.get("slot") == key:
                hits.append(("field", f.get("value"), f.get("type")))
        if p.get("name") == key and "fields" not in p:
            hits.append(("param", p.get("value"), p.get("type")))
    for e in case.get("externals") or []:
        if e.get("slot", e.get("key")) == key:
            hits.append(("external", e.get("value"), None))
    ctx = case.get("context") or {}
    if key in ctx:
        hits.append(("context", ctx[key], CTX_TYPES.get(key, "uint256")))
    # (B-2026-12-15-387, VERIFY_B §29) 행·context 에 걸린 것이 없을 때만: 생성기는 인자 식에 this·address(this)·msg.sender 를 slot 마디로 적는데
    #   케이스의 그 값은 context 가 아니라 addresses.self(배포 주소)·맨 위 sender 에 있다(CASE_SCHEMA 188 행 — sender 는 msg.sender·tx.origin).
    #   그 밖의 전역은 지금처럼 missing 으로 멈춘다(조용히 0 으로 두지 않는다).
    if not hits and key in SELF_KEYS:
        hits.append(("self", "self", "address"))
    elif not hits and key in SENDER_KEYS:
        hits.append(("sender", case.get("sender"), "address"))
    if len(hits) != 1:
        raise Stage("H2_materialize", "cg2_expr_slot_unknown",
                    {"key": key, "why": "ambiguous" if hits else "missing", "where": [h[0] for h in hits]})
    where, v, t = hits[0]
    if v is None:
        raise Stage("H2_materialize", "cg2_expr_slot_unknown", {"key": key, "why": "no_value", "where": [where]})
    t = re.sub(r"^contract .*|^address payable$", "address", t) if t else t
    return _plain_value(v, t, case, addr, idx), (t if t and not t.startswith("enum ") else ("uint8" if t else None))


def expr_len(case, key):
    """len 마디: 동적 배열 칸의 길이(넣은 원소 수). state·params[].fields[] 의 길이 행 가운데 slot 이나 path 가 열쇠와 같은 것 하나."""
    hits = [x for x in (case.get("state") or []) if "length" in x and key in (x.get("slot"), x.get("path"))]
    hits += [f for p in case.get("params") or [] for f in p.get("fields") or [] if "length" in f and key in (f.get("slot"), f.get("path"))]
    if len(hits) != 1:
        raise Stage("H2_materialize", "cg2_expr_slot_unknown", {"key": key, "why": "len_ambiguous" if hits else "len_missing"})
    return int(hits[0]["length"])


ARITH_OPS = {"+", "-", "*", "/", "%", "**"}
BIT_OPS = {"&", "|", "^"}
CMP_OPS = {"==", "!=", "<", ">", "<=", ">="}


def expr_eval(n, case, addr, idx):
    """(B-308 4 (1), 규칙 B-312 2·B-313 2–4) expr 마디 → (정수 값, 타입 글 | None). bool 은 0/1, 주소·bytesN 은 정수(bytesN 은 큰 쪽이 앞).
    되돌리는 식이면 NoRow. 꼴이 틀리면 cg2_expr_format. 마디마다 그 마디의 type 으로 자르거나 넘침을 본다."""
    if not isinstance(n, dict):
        raise _expr_fail("node_shape", node=str(n)[:80])
    if "slot" in n:
        return expr_slot(case, n["slot"], addr, idx)
    if "len" in n:
        return expr_len(case, n["len"]), "uint256"
    if "const" in n:
        t = n.get("type")
        ty = expr_type(t)
        v = _plain_value(n["const"], t, case, addr, idx)
        lo, hi = _rng(ty)
        if not lo <= v <= hi:
            raise _expr_fail("const_out_of_type", const=str(n["const"])[:80], type=t)
        return v, t
    if "cond" in n:
        c, _ = expr_eval(n["cond"], case, addr, idx)
        return expr_eval(n["then"] if c else n["else"], case, addr, idx)
    if "cast" in n:
        t = n["cast"]
        ty = expr_type(t)
        v, st = expr_eval(n["arg"], case, addr, idx)
        sty = expr_type(st) if st else None
        if "enum_size" in n:                              # 정수 → enum: 범위 밖이면 Panic 0x21(B-313 3)
            if not 0 <= v < int(n["enum_size"]):
                raise NoRow("enum_range")
            return v, t
        if ty[0] == "int":
            if sty and sty[0] == "bytes" and sty[2] != ty[2]:
                raise _expr_fail("cast_width", frm=st, to=t)
            return _wrap(v, ty), t
        if ty[0] == "addr":
            if sty and (sty[0] == "bool" or sty[2] != 160):
                raise _expr_fail("cast_address", frm=st)
            if not 0 <= v < 1 << 160:
                raise _expr_fail("cast_address_value", frm=st)
            return v, t
        if ty[0] == "bytes":
            if sty is None:
                raise _expr_fail("cast_source_unknown", to=t)
            if sty[0] == "bytes":                         # bytesM → bytesN: 왼쪽 정렬(줄이면 앞을 남기고, 늘리면 오른쪽을 0 으로)
                return (v >> (sty[2] - ty[2])) if sty[2] >= ty[2] else (v << (ty[2] - sty[2])), t
            if sty[2] != ty[2] or sty[1]:
                raise _expr_fail("cast_width", frm=st, to=t)
            return v, t
        if ty[0] == "bool":
            if sty and sty[0] != "bool":
                raise _expr_fail("cast_bool", frm=st)
            return (1 if v else 0), t
    if "un" in n:
        t, op = n.get("type"), n["un"]
        if op == "!":
            v, _ = expr_eval(n["arg"], case, addr, idx)
            return (0 if v else 1), "bool"
        ty = expr_type(t)
        v, _ = expr_eval(n["arg"], case, addr, idx)
        if op == "-":
            if ty[0] != "int" or not ty[1]:
                raise _expr_fail("unary_minus_type", type=t)
            return _checked(-v, ty, bool(n.get("unchecked"))), t
        if op == "~":
            if ty[0] not in ("int", "bytes"):
                raise _expr_fail("bitnot_type", type=t)
            return _wrap(~v, ty) if ty[0] == "int" else (~v) & ((1 << ty[2]) - 1), t
        raise _expr_fail("unary_op", op=op)
    if "op" in n:
        op, t = n["op"], n.get("type")
        if op in ("&&", "||"):                            # 단락: 왼쪽으로 정해지면 오른쪽은 계산하지 않는다(되돌림도 없다)
            a, _ = expr_eval(n["l"], case, addr, idx)
            if bool(a) == (op == "||"):
                return (1 if a else 0), "bool"
            b, _ = expr_eval(n["r"], case, addr, idx)
            return (1 if b else 0), "bool"
        a, _ = expr_eval(n["l"], case, addr, idx)
        b, _ = expr_eval(n["r"], case, addr, idx)
        if op in CMP_OPS:
            return int({"==": a == b, "!=": a != b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]), "bool"
        ty = expr_type(t)
        unchecked = bool(n.get("unchecked"))
        if op in ("<<", ">>"):                            # 넘침 검사 없음. 오른쪽이 비트 수 이상이면 0(부호 있는 >> 는 부호를 채움)
            if b < 0:
                raise _expr_fail("negative_shift")
            if ty[0] == "bytes":
                m = (1 << ty[2]) - 1
                return ((a << b) & m if op == "<<" else a >> b) if b < ty[2] else 0, t
            if ty[0] != "int":
                raise _expr_fail("shift_type", type=t)
            if op == "<<":
                return (_wrap(a << b, ty) if b < ty[2] else 0), t
            return (a >> b if b < ty[2] else (-1 if a < 0 else 0)), t
        if op in BIT_OPS:
            if ty[0] not in ("int", "bytes"):
                raise _expr_fail("bit_type", type=t)
            m = (1 << ty[2]) - 1
            r = {"&": (a & m) & (b & m), "|": (a & m) | (b & m), "^": (a & m) ^ (b & m)}[op]
            return (_wrap(r, ty) if ty[0] == "int" else r), t
        if op in ARITH_OPS:
            if ty[0] != "int":
                raise _expr_fail("arith_type", type=t)
            if op in ("/", "%"):
                if b == 0:
                    raise NoRow("division_by_zero")       # unchecked 여도 되돌린다
                r = _tdiv(a, b) if op == "/" else a - b * _tdiv(a, b)
                return _checked(r, ty, unchecked), t       # 넘칠 수 있는 것은 type(intN).min / -1 뿐
            if op == "**":
                if b < 0:
                    raise _expr_fail("negative_exponent")
                if unchecked:
                    return _wrap(pow(a & ((1 << ty[2]) - 1), b, 1 << ty[2]), ty), t
                if abs(a) >= 2 and b > ty[2]:
                    raise NoRow("overflow")
                return _checked(a ** b, ty, False), t
            return _checked({"+": a + b, "-": a - b, "*": a * b}[op], ty, unchecked), t
        raise _expr_fail("binary_op", op=op)
    raise _expr_fail("node_kind", keys=sorted(n)[:6])


def ext_calldata(row, case, addr, idx, mode=None):
    """calldata 꼴 행 → 그 호출의 calldata(소문자 "0x…"). 인자가 없으면 selector 4 바이트. 인자 값이 비었거나 잎 타입이 아니면 명시 실패.
    (B-2026-12-15-331) 인자마다 expr 가 있으면: fixed 모드는 계산 값을 value 와 견주고(다르면 cg2_expr_value_mismatch) value 를 놓으며,
    range 모드는 계산 값을 놓는다. 되돌리는 식이면 NoRow(이 돌림에 행을 놓지 않음). range 모드에서 expr 가 null 이면 ArgObserve."""
    mode = mode or EXT_ARG_MODE
    if len(row["selectors"]) != 1:
        raise Stage("H2_materialize", "cg2_args_selector", {"slot": row["slot"], "selectors": len(row["selectors"])})
    sel, args = row["selectors"][0][1], row["args"]
    if not args:
        return sel
    if mode == "fixed" and any(a.get("value") is None for a in args):
        raise Stage("H2_materialize", "cg2_arg_value_missing", {"slot": row["slot"]})
    # (B-2026-12-15-354) type 이 글이 아니면(None·없음 — 생성기가 잎이 아닌 인자에 타입을 적지 못함) 예전엔 fullmatch 가 TypeError·KeyError 를 내
    #   harness_error 로 조용히 섞였다. 그것도 cg2_arg_type 으로 멈춘다.
    if any(not isinstance(a.get("type"), str) or not ARG_LEAF.fullmatch(a["type"]) for a in args):
        raise Stage("H2_materialize", "cg2_arg_type", {"slot": row["slot"], "types": [a.get("type") for a in args]})
    vals = []
    for i, a in enumerate(args):
        inp = {"type": a["type"]}
        e = a.get("expr")
        if e is None:
            if mode == "range":
                raise ArgObserve(row["slot"])
            vals.append(_leaf_arg(a["value"], inp, case, addr, idx))
            continue
        if a["type"] in ("string", "bytes"):
            raise _expr_fail("dynamic_arg_expr", slot=row["slot"], arg=i)
        try:
            got = _leaf_arg(expr_eval(e, case, addr, idx)[0], inp, case, addr, idx)
        except NoRow as why:
            if mode == "fixed":                            # 기준점에서 생성기는 값을 냈는데 식은 되돌린다 — 둘이 어긋남
                raise Stage("H2_materialize", "cg2_expr_value_mismatch", {"slot": row["slot"], "arg": i, "expr": str(why)})
            raise
        if mode == "fixed":
            want = _leaf_arg(a["value"], inp, case, addr, idx)
            if got != want:
                raise Stage("H2_materialize", "cg2_expr_value_mismatch", {"slot": row["slot"], "arg": i, "expr": got, "value": want})
            vals.append(want)
        else:
            vals.append(got)
    rc, out, _ = C.run([C.CAST, "abi-encode", f"f({','.join(a['type'] for a in args)})", *vals])
    if rc != 0:
        raise Stage("H2_materialize", "cg2_args_encode", {"slot": row["slot"], "out": out[-300:]})
    return (sel + out.strip().splitlines()[-1].strip()[2:]).lower()


def observe_pick(row, rows, execs):
    """(B-308 4 (6)) expr 가 null 인 인자가 있는 행(row, 수신자가 묶임)의 calldata 를 실행(execs = [(step, 자리, to, selector, data)])에서 고른다.
    → None(아직 그 자리에서 불리지 않음) | calldata. 그 자리·selector 의 다른 이름 행 가운데 관찰할 행이 또 있거나, 다른 행의 열쇠를 뺀
    calldata 가 둘 이상이면 cg2_observe_ambiguous."""
    others = [q for q in rows if q is not row and q["slot"] != row["slot"] and q["sites"] & row["sites"] and q["sels"] & row["sels"]]
    if any(q.get("observe") for q in others):
        raise Stage("H2_materialize", "cg2_observe_ambiguous", {"slot": row["slot"], "why": "other_observed_rows",
                                                                 "others": sorted(str(q["slot"]) for q in others if q.get("observe"))})
    taken = {q["data"] for q in others if q.get("data")}
    got = sorted({x[4] for x in execs if x[1] in row["sites"] and x[3] in row["sels"] and x[2] == row["bound"]} - taken)
    if len(got) > 1:
        raise Stage("H2_materialize", "cg2_observe_ambiguous", {"slot": row["slot"], "why": "several_calldata", "calls": len(got)})
    return got[0] if got else None


# ------------------------------------------------------------------ CG2 반환 자리·실행 중 수신자 (DECISIONS 27-37 (3)(4))

def _type_words(idx, tn):
    """ABI 머리(head)에서 타입 이름 노드가 차지하는 word 수와 정적 여부 → (words, static).
    동적 타입(bytes·string·동적 배열·동적 원소를 가진 struct)은 머리 1 word(offset)·static False."""
    nt = tn.get("nodeType")
    if nt == "ElementaryTypeName":
        name = tn.get("name") or (tn.get("typeDescriptions") or {}).get("typeString", "")
        return (1, False) if name in ("bytes", "string") else (1, True)
    if nt == "UserDefinedTypeName" or nt == "IdentifierPath":
        ref = idx.by_id.get(tn.get("referencedDeclaration"))
        if ref is None:
            ref = idx.by_id.get((tn.get("pathNode") or {}).get("referencedDeclaration"))
        if ref is None:
            return None, None
        if ref.get("nodeType") == "StructDefinition":
            tot = 0
            for m in ref.get("members", []):
                w, s = _type_words(idx, m["typeName"])
                if w is None:
                    return None, None
                if not s:
                    return 1, False
                tot += w
            return tot, True
        return 1, True              # enum·contract·사용자 값 타입
    if nt == "ArrayTypeName":
        ln = tn.get("length")
        if ln is None:
            return 1, False
        w, s = _type_words(idx, tn["baseType"])
        if w is None or not s or ln.get("nodeType") != "Literal":
            return (1, False) if w is not None and not s else (None, None)
        return w * int(ln["value"], 0), True
    return None, None


def _ret_decls(idx, selectors, site_ids=None):
    """CG2 행의 selector → 반환 매개변수 타입 노드 목록. 후보 선언의 반환 꼴이 갈리면 Stage(H2) return_types_differ.
    (B-2026-12-15-540, 뿌리 C) 행의 자리(site_ids = FunctionCall id)가 가리키는 선언이 후보 안에 있으면 그것만 남긴다 — 같은 selector 를
    가진 두 interface 를 한 빌드가 둘 다 부르면(CompoundLens getReceipt: GovernorAlpha·GovernorBravoInterface) 전역 MemberAccess 로는 줄지 않는다."""
    sels = {s[2:].lower() for _, s in selectors}
    fds = [n for n in idx.by_id.values() if n.get("nodeType") == "FunctionDefinition"
           and (n.get("functionSelector") or "").lower() in sels]
    if not fds:
        raise Stage("H2_materialize", "cg2_return_layout", {"why": "no_function", "selectors": sorted(sels)})
    # (B-2026-12-14-16, H-a) 다른 계약·인터페이스가 같은 selector 를 가질 수 있다(IPool·IPoolDataProvider 의 getReserveData
    #   35ea6a75 — 반환 꼴이 다르다). 외부 호출 지점(MemberAccess)이 실제로 가리키는 선언 = 호출 수신자 타입의 함수만 후보로 둔다.
    #   가리키는 선언이 하나도 없으면 후보를 줄이지 않는다(그때도 반환 꼴이 갈리면 아래에서 멈춘다).
    called = {n.get("referencedDeclaration") for n in idx.by_id.values() if n.get("nodeType") == "MemberAccess"}
    if any(fd["id"] in called for fd in fds):
        fds = [fd for fd in fds if fd["id"] in called]
    here = set()
    for i in site_ids or ():
        e = (idx.by_id.get(i) or {}).get("expression") or {}
        if e.get("nodeType") == "FunctionCallOptions":
            e = e.get("expression") or {}
        if e.get("nodeType") == "MemberAccess":
            here.add(e.get("referencedDeclaration"))
    if any(fd["id"] in here for fd in fds):
        fds = [fd for fd in fds if fd["id"] in here]
    outs = None
    for fd in fds:
        ps = [p["typeName"] for p in (fd.get("returnParameters") or {}).get("parameters", [])]
        sig = [(p.get("typeDescriptions") or {}).get("typeString") for p in ps]
        if outs is None:
            outs, outs_sig = ps, sig
        elif sig != outs_sig:
            raise Stage("H2_materialize", "cg2_return_layout", {"why": "return_types_differ", "selectors": sorted(sels)})
    return outs


def return_dyn_elem(idx, selectors, returns, site_ids=None):
    """(B-2026-12-15-540, 뿌리 A) 반환 접근이 동적 배열의 원소인가 → (반환 번호 k, 원소 번호 i, 반환 타입 목록) | None.
    반환이 하나이고 그것이 `T[]` 면 `[i]` 가 원소 i(튜플 자리가 아니다), 반환이 여럿이면 `[k][i]` 가 반환 k(`T[]`)의 원소 i.
    T 가 한 word 정적 타입이 아니면 Stage(H2) dyn_elem_not_word — 놓을 꼴을 만들지 않는다. 그 밖(정적 배열·struct 멤버 등)은 None(옛 길)."""
    steps = re.findall(r"\[(\d+)\]|\.(\w+)", returns or "")
    if not steps or any(m for _, m in steps):
        return None
    outs = _ret_decls(idx, selectors, site_ids)
    if len(outs) == 1 and len(steps) == 1:
        k, i = 0, int(steps[0][0])
    elif len(outs) > 1 and len(steps) == 2:
        k, i = int(steps[0][0]), int(steps[1][0])
    else:
        return None
    if k >= len(outs) or outs[k].get("nodeType") != "ArrayTypeName" or outs[k].get("length") is not None:
        return None
    w, s = _type_words(idx, outs[k]["baseType"])
    if w != 1 or not s:
        raise Stage("H2_materialize", "cg2_return_layout", {"why": "dyn_elem_not_word", "returns": returns})
    return k, i, outs


def dyn_return_words(idx, outs, dyn, returns=None):
    """(B-2026-12-15-540, 뿌리 A) 동적 배열 원소 값이 있는 호출의 반환 전체 ABI → {word 자리: 값}. dyn = {반환 번호: {원소 번호: 값}}.
    머리: 정적 반환은 자리만 차지(값은 같은 호출의 다른 행 또는 기본 응답), 동적 반환은 꼬리 offset. 꼬리: 값 있는 배열 = [길이, 원소…]
    (길이 = 가장 큰 원소 번호 + 1 — 엔진이 받는 원소 목록의 길이, 27-23 · 빈 원소 0), 값 없는 string·bytes·동적 배열 = [0].
    값 없는 동적 반환이 그 밖의 꼴(동적 struct·동적 원소 정적 배열)이면 길이 0 으로 디코딩할 수 없어 Stage(H2) dyn_return_unencodable."""
    kinds = []
    for tn in outs:
        w, s = _type_words(idx, tn)
        if w is None:
            raise Stage("H2_materialize", "cg2_return_layout", {"why": "unknown_type", "returns": returns})
        kinds.append((w, s))
    head_n = sum(w if s else 1 for w, s in kinds)
    words, tails, pos = {}, [], 0
    for k, ((w, s), tn) in enumerate(zip(kinds, outs)):
        if s:
            pos += w
            continue
        el = dyn.get(k) or {}
        if not el and not (tn.get("nodeType") == "ArrayTypeName" and tn.get("length") is None
                           or tn.get("nodeType") == "ElementaryTypeName" and (tn.get("name") or "") in ("bytes", "string")):
            raise Stage("H2_materialize", "cg2_return_layout", {"why": "dyn_return_unencodable", "returns": returns, "index": k})
        words[pos] = 32 * (head_n + len(tails))
        n = max(el) + 1 if el else 0
        tails += [n] + [el.get(i, 0) for i in range(n)]
        pos += 1
    for j, v in enumerate(tails):
        words[head_n + j] = v
    return words


def return_word_index(idx, selectors, returns, site_ids=None):
    """CG2 행의 반환 접근(`[i]`·`.멤버`·그 연쇄, None = 첫 반환값) → 반환 데이터의 word 위치.
    AST 의 FunctionDefinition(functionSelector) 반환 매개변수로 정한다. 정할 수 없으면 Stage(H2) — 조용히 0 으로 두지 않는다.
    (B-2026-12-15-540) 후보 선언 고르기는 _ret_decls(자리의 선언 우선)."""
    outs = _ret_decls(idx, selectors, site_ids)
    steps = re.findall(r"\[(\d+)\]|\.(\w+)", returns or "")
    # 맨 앞: `[i]` 는 i 번째 반환값, `.m` 은 반환값이 하나일 때 그 멤버, 없으면 첫 반환값
    pos, cur = 0, None
    if steps and steps[0][0] != "":
        i = int(steps.pop(0)[0])
        if i >= len(outs):
            raise Stage("H2_materialize", "cg2_return_layout", {"why": "index_out_of_range", "returns": returns})
        for p in outs[:i]:
            w, _s = _type_words(idx, p)
            if w is None:
                raise Stage("H2_materialize", "cg2_return_layout", {"why": "unknown_type", "returns": returns})
            pos += w
        cur = outs[i]
    else:
        if not outs:
            raise Stage("H2_materialize", "cg2_return_layout", {"why": "no_return", "returns": returns})
        if steps and len(outs) != 1:
            raise Stage("H2_materialize", "cg2_return_layout", {"why": "member_of_tuple", "returns": returns})
        cur = outs[0]
    for idx_s, mem in steps:
        w, s = _type_words(idx, cur)
        if w is None or not s:
            raise Stage("H2_materialize", "cg2_return_layout", {"why": "dynamic_or_unknown", "returns": returns})
        if mem:
            ref = idx.by_id.get(cur.get("referencedDeclaration")) or \
                idx.by_id.get((cur.get("pathNode") or {}).get("referencedDeclaration"))
            if ref is None or ref.get("nodeType") != "StructDefinition":
                raise Stage("H2_materialize", "cg2_return_layout", {"why": "not_struct", "returns": returns})
            names = [m["name"] for m in ref["members"]]
            if mem not in names:
                raise Stage("H2_materialize", "cg2_return_layout", {"why": "no_member", "returns": returns})
            for m in ref["members"][:names.index(mem)]:
                pos += _type_words(idx, m["typeName"])[0]
            cur = ref["members"][names.index(mem)]["typeName"]
        else:
            if cur.get("nodeType") != "ArrayTypeName":
                raise Stage("H2_materialize", "cg2_return_layout", {"why": "not_array", "returns": returns})
            ew, _s = _type_words(idx, cur["baseType"])
            pos += ew * int(idx_s)
            cur = cur["baseType"]
    w, s = _type_words(idx, cur)
    if w != 1 or not s:
        raise Stage("H2_materialize", "cg2_return_layout", {"why": "not_single_word", "returns": returns})
    return pos


def _addr_positions(idx, tn):
    """(B-2026-12-14-39) 정적 반환 타입 → word 마다 address·contract 자리인지(bool 목록, _type_words 와 같은 word 수). 모르면 None."""
    w, s = _type_words(idx, tn)
    if w is None or not s:
        return None
    ts = (tn.get("typeDescriptions") or {}).get("typeString") or ""
    nt = tn.get("nodeType")
    if nt in ("UserDefinedTypeName", "IdentifierPath"):
        ref = idx.by_id.get(tn.get("referencedDeclaration"))
        if ref is None:
            ref = idx.by_id.get((tn.get("pathNode") or {}).get("referencedDeclaration"))
        if ref is not None and ref.get("nodeType") == "StructDefinition":
            out = []
            for m in ref.get("members", []):
                p = _addr_positions(idx, m["typeName"])
                if p is None:
                    return None
                out.extend(p)
            return out if len(out) == w else None
        return [ref is not None and ref.get("nodeType") == "ContractDefinition"]
    if nt == "ArrayTypeName":
        p = _addr_positions(idx, tn["baseType"])
        if p is None or not p or w % len(p):
            return None
        return p * (w // len(p))
    if nt == "ElementaryTypeName":
        return [ts.startswith("address")]
    return [False] * w


def _dyn_kind(idx, tn):
    """반환 타입 → ("static", word 수) | ("dyn",) (bytes·string·동적 배열: 길이 0 꼬리로 디코딩된다) | ("unenc", 이유)."""
    nt = tn.get("nodeType")
    if nt == "ElementaryTypeName" and (tn.get("name") or "") in ("bytes", "string"):
        return ("dyn",)
    if nt == "ArrayTypeName" and tn.get("length") is None:
        return ("dyn",)
    w, s = _type_words(idx, tn)
    if w is None:
        return ("unenc", "unknown_type")
    if not s:
        return ("unenc", "dynamic_tuple_or_fixed_array_of_dynamic")
    return ("static", w)


def _decl_returns(idx, n):
    """(B-2026-12-14-39) selector 를 가진 선언 → 반환 타입 이름 노드 목록. FunctionDefinition 은 반환 매개변수,
    public 상태변수(VariableDeclaration, 자동 getter)는 mapping 값·배열 원소를 따라간 타입이고 struct 면 getter 가 돌려주는
    멤버(mapping·배열 멤버는 빠짐)다. 예전엔 FunctionDefinition 만 보아 `comptroller()` 같은 getter 의 주소 반환이 기본 1(0x…01)이었다."""
    if n.get("nodeType") == "FunctionDefinition":
        return [q["typeName"] for q in (n.get("returnParameters") or {}).get("parameters", [])]
    t = n.get("typeName") or {}
    while t.get("nodeType") in ("Mapping", "ArrayTypeName"):
        t = t["valueType"] if t["nodeType"] == "Mapping" else t["baseType"]
    if t.get("nodeType") in ("UserDefinedTypeName", "IdentifierPath"):
        ref = idx.by_id.get(t.get("referencedDeclaration"))
        if ref is None:
            ref = idx.by_id.get((t.get("pathNode") or {}).get("referencedDeclaration"))
        if ref is not None and ref.get("nodeType") == "StructDefinition":
            return [m["typeName"] for m in ref.get("members", []) if m["typeName"].get("nodeType") not in ("Mapping", "ArrayTypeName")]
    return [t]


def _ret_sig(tn):
    ts = (tn.get("typeDescriptions") or {}).get("typeString") or ""
    for loc in (" memory", " calldata", " storage pointer", " storage ref", " storage"):
        ts = ts.replace(loc, "")
    return ts


def dyn_default_returns(idx):
    """(B-2026-12-13-161) 환경 mock 기본 응답을 선언 반환형에 맞춘다. 예전 기본 응답(word 1 × 8)은 동적 반환(uint[]·bytes·string)의
    offset 자리에 1 을 두어 ABI 디코딩이 실패했다(b9 ArthPoolRouter, swapExactTokensForTokens → uint[]).
    대상 빌드 AST 에서 반환에 동적 타입이 하나라도 있는 selector 마다 word 목록을 만든다: 정적 자리는 None(= mock 기본 1, 예전과 같음),
    동적 자리는 꼬리를 가리키는 offset, 꼬리는 길이 0 word 하나. 반환 값은 케이스 입력이 아니다(env 기본값, 예전에도 지어낸 1).
    같은 selector 의 반환 타입이 선언마다 다르거나 길이 0 으로 디코딩할 수 없는 꼴(동적 struct 등)은 넣지 않고 skipped 에 남긴다.
    반환: ({selector: [word…]}, [{selector, why}])."""
    by_sel = {}
    for n in idx.by_id.values():
        if n.get("nodeType") in ("FunctionDefinition", "VariableDeclaration") and n.get("functionSelector"):
            by_sel.setdefault("0x" + n["functionSelector"].lower(), []).append(n)
    out, skipped = {}, []
    for sel in sorted(by_sel):
        fds = by_sel[sel]
        decl_rets = [_decl_returns(idx, fd) for fd in fds]
        sigs = {tuple(_ret_sig(t) for t in rs) for rs in decl_rets}
        rets = decl_rets[0]
        kinds = [_dyn_kind(idx, t) for t in rets]
        apos = [_addr_positions(idx, t) if k[0] == "static" else None for t, k in zip(rets, kinds)]
        has_addr = any(p and any(p) for p in apos)
        if not any(k[0] == "dyn" for k in kinds) and not any(k[0] == "unenc" for k in kinds) and not has_addr:
            continue                                   # 정적 반환뿐이고 주소 자리가 없다 — 예전 기본 응답(word 1)으로 디코딩된다
        if len(sigs) > 1:
            skipped.append({"selector": sel, "why": "return_types_differ"})
            continue
        bad = [k[1] for k in kinds if k[0] == "unenc"]
        if bad:
            skipped.append({"selector": sel, "why": bad[0]})
            continue
        head_n = sum(k[1] if k[0] == "static" else 1 for k in kinds)
        heads, tails = [], []
        for k, p in zip(kinds, apos):
            if k[0] == "static":
                # address·contract 자리는 MOCK_DEFAULT_ADDRESS, 그 밖은 None(= 기본 word 1) — B-2026-12-14-39
                heads.extend([MOCK_DEFAULT_ADDRESS if a else None for a in p] if p else [None] * k[1])
            else:
                heads.append(32 * (head_n + len(tails)))
                tails.append(0)
        out[sel] = heads + tails
    return out, skipped


def call_frames(anvil, tx, overrides=None):
    """(B-2026-12-14-42) 같은 호출의 하위 호출 프레임(callTracer 선행 순서 = structLog 의 CALL·CREATE 명령 순서, 맨 위 프레임 제외):
    [{type, to(소문자), sel(CALL 류 input 앞 4 바이트), input(CREATE 류만)}]."""
    opt = {"tracer": "callTracer"}
    if overrides:
        opt["blockOverrides"] = overrides
    root = C.rpc(anvil.url, "debug_traceCall", [tx, "latest", opt])
    out = []

    def walk(fr, top):
        if not top:
            t = (fr.get("type") or "").upper()
            inp = (fr.get("input") or "").lower()
            out.append({"type": t, "to": (fr.get("to") or "").lower() or None,
                        "sel": inp[:10] if len(inp) >= 10 and t not in ("CREATE", "CREATE2") else None,
                        "input": inp if t in ("CREATE", "CREATE2") else None,
                        "data": inp if t not in ("CREATE", "CREATE2") else None})
        for c in fr.get("calls") or []:
            walk(c, False)
    walk(root, True)
    return out


def cg2_execs(r_calls, frames, idx, data=False):
    """(B-2026-12-14-42) structLog 의 CALL·CREATE 명령(analyze_trace `_calls`)과 callTracer 프레임을 순서로 짝지어
    [(step, 호출 자리 FunctionCall id 또는 None, to, selector)] 를 낸다(CALL 류만). 짝이 맞지 않으면(개수·종류·주소) H3 명시 실패.
    data=True 면 다섯째 칸에 calldata(소문자)를 더한다(B-2026-12-15-302). range_exec 는 넷 칸을 그대로 쓴다."""
    if len(r_calls) != len(frames):
        raise Stage("H3_execute", "call_trace_mismatch", {"structlog": len(r_calls), "calltracer": len(frames)})
    out = []
    for c, f in zip(r_calls, frames):
        if c["op"] != f["type"] or (c["to"] is not None and f["to"] is not None and c["to"] != f["to"]):
            raise Stage("H3_execute", "call_trace_mismatch", {"step": c["step"], "structlog": [c["op"], c["to"]],
                                                              "calltracer": [f["type"], f["to"]]})
        if c["op"] in ("CREATE", "CREATE2"):
            continue
        node = idx.call_at(*c["src"]) if c["src"] else None
        out.append((c["step"], node["id"] if node else None, c["to"], f["sel"]) + ((f.get("data"),) if data else ()))
    return out


def _norm_expr(t):
    return re.sub(r"\s+", "", t or "")


def cg2_sites(b, idx, call):
    """(B-2026-12-14-42) CG2 행의 호출 자리 = 원문 호출식 `수신자 식.멤버(…)` 의 FunctionCall id 집합.
    (원문 일치, 멤버 일치): 원문 일치 = MemberAccess.memberName == 행의 function 이고 그 앞 식의 원문(공백 무시)이 행의 receiver 와 같다.
    멤버 일치 = 앞 식과 상관없이 memberName 이 같다(원문 일치가 없을 때 케이스가 준 수신자 행의 경보에만 쓴다)."""
    recv, fn = _norm_expr(call.get("receiver")), call.get("function")
    text, member = set(), set()
    for f, lst in idx.fcalls.items():
        path = b["id2path"].get(f)
        src = b["srcs"].get(path) if path else None
        raw = src.encode("utf-8") if isinstance(src, str) else src if isinstance(src, (bytes, bytearray)) else None   # 빌드의 srcs 는 bytes
        for (_s, _l, n) in lst:
            e = n.get("expression") or {}
            if e.get("nodeType") != "MemberAccess" or e.get("memberName") != fn:
                continue
            member.add(n["id"])
            base = e.get("expression") or {}
            if raw is not None and base.get("src"):
                bs, bl, _bf = (int(x) for x in base["src"].split(":")[:3])
                if _norm_expr(raw[bs:bs + bl].decode("utf-8", "replace")) == recv:
                    text.add(n["id"])
    return text, member


def cg2_site_texts(b, idx, ids):
    """진단용: 호출 자리 FunctionCall 의 앞 식 원문."""
    out = []
    for i in sorted(ids):
        n = idx.by_id.get(i) or {}
        base = (n.get("expression") or {}).get("expression") or {}
        if not base.get("src"):
            continue
        bs, bl, bf = (int(x) for x in base["src"].split(":")[:3])
        path = b["id2path"].get(bf)
        src = b["srcs"].get(path) if path else None
        raw = src.encode("utf-8") if isinstance(src, str) else src if isinstance(src, (bytes, bytearray)) else None
        out.append([path, raw[bs:bs + bl].decode("utf-8", "replace") if raw is not None else None])
    return out


def call_targets(anvil, tx, overrides=None):
    """같은 호출의 하위 호출 [(받는 주소 소문자, selector 소문자)] — callTracer 로 받는다(structLog 는 메모리를 끈다)."""
    opt = {"tracer": "callTracer"}
    if overrides:
        opt["blockOverrides"] = overrides
    root = C.rpc(anvil.url, "debug_traceCall", [tx, "latest", opt])
    out = []

    def walk(fr, top):
        if not top and fr.get("type") in ("CALL", "STATICCALL") and len(fr.get("input") or "") >= 10:
            out.append((fr["to"].lower(), fr["input"][:10].lower()))
        for c in fr.get("calls") or []:
            walk(c, False)
    walk(root, True)
    return out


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
        if fd.get("visibility") in ("internal", "private") or srefs or cdef.get("contractKind") == "library":
            call_name = "__exposed"                     # (B-2026-12-15-65) 라이브러리 함수는 모두 __H.__exposed 로 부른다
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
    with C.Anvil(chain_id=chain, manual_mining=True, no_code_size_limit=True,
                 genesis_timestamp=BASE_BLOCK_TIMESTAMP - GENESIS_GAP, hardfork=EVM_HARDFORK) as anvil:
        try:
            addr, n_libs, n_rt_links = deploy_runtime(anvil, b, art_key)
        except Stage as s:
            return fail_all(s.stage, s.reason, s.detail)
        imm = immutable_refs(b, idx, art_key)
        cmap = X.CodeMap(b)
        for r, case in zip(recs, cases):
            snap = C.rpc(anvil.url, "evm_snapshot", [])
            r["deploy"] = {"mode": "runtime_setcode", "libraries_linked": n_libs, "runtime_link_refs": n_rt_links,
                           "ctor_inputs": len(ctor_inputs), "target_nonce": 1, "empty_block_mined": 1,
                           "base_block_timestamp": BASE_BLOCK_TIMESTAMP, "genesis_timestamp": BASE_BLOCK_TIMESTAMP - GENESIS_GAP,
                           "hardfork": EVM_HARDFORK}
            try:
                r.update(run_case(anvil, b, idx, cmap, case, addr, fd, sig, fabi, imm, imm_rows, srefs, layout))
            except Stage as s:
                r["H"][s.stage] = {"ok": False, "reason": s.reason, "detail": s.detail}
            except X.Nondeterministic:
                raise
            except Exception:
                r["H"]["H2_materialize"] = {"ok": False, "reason": "harness_error", "detail": traceback.format_exc()[-1500:]}
            finally:
                C.rpc(anvil.url, "evm_revert", [snap])
            r["prep"] = base_prep(case, r, layout, r["deploy"], call_name == "__exposed")
    return recs


PERTURB_FILLS = (1, int("ab" * 32, 16), (1 << 256) - 1)   # 작은 값, 섞인 비트, 모든 비트 1(덧셈이 자리올림을 피할 수 없다 — 보존 비트 규칙이 우연히 속는 것을 막는다)
PERTURB_GAS = (4, 300_000)                   # 섭동 실행의 가스 상한 = max(원 실행 가스 × 4, 30 만)
# 케이스당 섭동 추적 수 상한 (사용자 결정 2026-12-12: 함수 하나가 나머지 99 함수 실행 전체를 넘지 않게).
# K = 31 로 고정(사용자 결정 2026-12-13 "일단 그렇게 진행해줘. 논리는 고민해봐야겠다.", 검증 세션 전달, B-2026-12-13-99):
#   시간으로 한 번 정하고 횟수로 고정한다(시간 예산을 그대로 쓰면 멈추는 자리가 기계 속도에 따라 달라져 판정이 비결정적이다, B-98).
#   근거 = b4_proj100(이 판 직전 판 case_v2 267d855f9bc2·exec_record 5506c702172c, cases_b d2-b.4)의 rpc.jsonl:
#   나머지 99 함수 sec_function 합 ≈ 874.0 − 533.0 = 341 s. ve.merge 섭동 누적 시간 31 회째 335.6 s ≤ 341 < 32 회째 345.8 s.
#   상한에 걸리는 함수는 ve.merge 하나. 하네스 판이 바뀌어 회당 시간이 달라지면 같은 방법으로 다시 정한다.
PERTURB_TRACES_MAX = 31
# 케이스 밖 칸 점검(섭동)을 돌릴지 (B-2026-12-13-146). 기본 True. run_exec_v2 --no-perturb 가 False 로 바꾸고 meta 에 남긴다.
# 끄면 기록은 out_of_case_perturb = None, out_of_case_perturb_stat = {"disabled": True} — 점검 안 함을 "효과 없음"과 가른다.
PERTURB_ENABLED = True


def _outcome(r, logs):
    return {"exit": r["exit"]["kind"], "panic_code": r["exit"].get("panic_code"),
            "return_data": r["exit"].get("return_data"), "path_sig": r["path_sig"],
            "statements": [(s["id"], s["visits"]) for s in r["statements"]],
            "logs": logs, "sstores": r["sstore_seq"]}


def _writes_same(wb, wp, addr, perturbed):
    """쓰기 순서열 비교. perturbed = {slot(int): (원 값, 섭동 값)}. 섭동한 slot 에 대한 쓰기만 비트 단위로 본다:
    두 실행의 쓴 값이 다른 비트가 모두 (가) 쓰기 직전 값이 두 실행에서 다른 비트이고 (나) 두 실행 모두 그 비트를
    직전 값 그대로 보존했으면 같다 = 묶인 slot 의 read-modify-write 가 남긴 보존 비트만 다른 경우. slot 마다 따로 추적한다.
    그 밖의 쓰기는 (주소, slot, 값) 이 같아야 한다."""
    if len(wb) != len(wp):
        return False
    pre = dict(perturbed)
    for (ab, sb, vb), (ap, sp, vp) in zip(wb, wp):
        if ab != ap or sb != sp:
            return False
        s = int(sb, 16)
        if ab == addr and s in pre and vb is not None and vp is not None:
            pre_b, pre_p = pre[s]
            xb, xp = int(vb, 16), int(vp, 16)
            ok_bits = (pre_b ^ pre_p) & ~(xb ^ pre_b) & ~(xp ^ pre_p)
            if (xb ^ xp) & ~ok_bits & ((1 << 256) - 1):
                return False
            pre[s] = (xb, xp)
        elif vb != vp:
            return False
    return True


def perturb_out_of_case(anvil, b, idx, cmap, tx, ov, addr, case_slots, fd, env_mocks, base, base_gas):
    """칸 밖 읽기 판정 (VERIFY_B-2026-12-11-09 §5·-11 §5, 사용자 승인 2026-12-11 두 번).
    원 지표 sload_summary.target_not_in_case_unwritten 의 slot 들을 PERTURB_FILLS 값으로 바꿔 같은 tx 를 다시 추적하고
    원 실행과 비교한다. 비교 대상: exit·panic·반환값·path_sig·문장 목록과 방문 수, 이벤트 (주소, topics, data) 순서열
    (callTracer), storage 쓰기 (주소, slot, 값) 순서열. 섭동한 slot 자신의 쓰기는 보존 비트만 다르면 같다고 본다(_writes_same).

    묶음 + 이분 (사용자 결정 2026-12-12, VERIFY_B-2026-12-12-38, B-2026-12-12-40): 값마다 아직 판정 안 된 slot 전체를
    한 번에 바꿔 추적한다. 같으면 그 묶음의 slot 은 모두 그 값에서 같다(묶음 크기 > 1 이면 by_group). 다르면 반으로
    나눠 다시 본다. slot 하나에서 다르면 그 slot 은 effect. 비용 = 값마다 1 + (효과 slot 수)·log N 번 추적.
    한계: 묶음 안 변화가 서로 상쇄되면 놓칠 수 있다(값 셋을 쓰므로 줄어든다). 한 slot 만 바꾼 판정과 같다는 보장은 없다.
    추적 수 상한 PERTURB_TRACES_MAX: 닿으면 남은 판정을 멈추고 판정이 안 끝난 slot 은 effect = None("모름")이다.
    그 사실은 두 번째 반환값 capped 로 남긴다(조용히 효과 없음으로 두지 않는다).
    debug_traceCall 은 상태를 바꾸지 않고, 추적마다 바꾼 slot 을 원 실행에서 처음 읽은 값으로 되돌린다.
    섭동 실행은 가스 상한을 원 실행 가스에 비례하게 둔다(PERTURB_GAS). 바꾼 값이 길이 칸이면 실행이 끝없이 길어져
    추적이 RPC 시간을 넘고 anvil 이 묶이기 때문이다(History.find). 상한에 닿았는지는 시도마다 hit_gas_cap 으로 남긴다.
    한계: 시도한 값에서 같다는 것이지 모든 값에서 같다는 증명은 아니다.
    반환: (slot 별 결과 목록, capped 또는 None)."""
    import time as _time
    slots = base["sload_summary"]["target_not_in_case_unwritten"]
    if not slots:
        return [], None
    if not isinstance(base_gas, int):
        raise Stage("H3_execute", "perturb_no_base_gas", repr(base_gas))
    ref = _outcome(base, X.trace_logs(anvil, tx, ov))
    cap = min(int(tx["gas"], 16), max(base_gas * PERTURB_GAS[0], PERTURB_GAS[1]))
    tx_p = dict(tx, gas=hex(cap))
    tgt = addr.lower()
    orig = {}
    first = {}
    for sl in slots:
        f0 = next((s for s in base["sloads"] if s["slot"] == sl and s["address"] == tgt), None)
        first[sl] = f0
        orig[sl] = int(f0["value"], 16) if f0 and f0.get("value") else 0   # 원 실행에서 처음 읽은 값으로 되돌린다
    trials = {sl: [] for sl in slots}
    stat = {"traces": 0, "sec": 0.0, "max_trace_sec": 0.0}

    def try_group(group, v):
        """group 의 slot 을 모두 v 로 바꿔 한 번 추적. 반환 (same, diff, error, hit_gas_cap)."""
        stat["traces"] += 1
        t0 = _time.perf_counter()
        err, tr2 = None, {}
        for sl in group:
            C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(int(sl, 16)), C.u256_hex(v)])
        try:
            tr2 = X.trace_call(anvil, tx_p, ov)
            r2 = X.analyze_trace(tr2, b, idx, cmap, anvil, addr, case_slots, fd, mock_addrs=env_mocks)
            o = _outcome(r2, X.trace_logs(anvil, tx_p, ov))
        except Exception as e:      # 바꾼 값이 실행을 바꿔 추적이 끝나지 않음(예: 길이 칸 → 긴 반복, RPC 60 s 초과)
            err = f"{type(e).__name__}: {str(e)[:200]}"
        finally:                    # 되돌리기 실패는 잡지 않는다 — anvil 상태를 믿을 수 없으면 함수 전체를 멈춘다
            for sl in group:
                C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(int(sl, 16)), C.u256_hex(orig[sl])])
        dt = _time.perf_counter() - t0
        stat["sec"] += dt
        stat["max_trace_sec"] = max(stat["max_trace_sec"], dt)
        if err is not None:
            return False, ["trace_error"], err, None
        diff = sorted(k for k in ref if k != "sstores" and o[k] != ref[k])
        if not _writes_same(ref["sstores"], o["sstores"], tgt, {int(sl, 16): (orig[sl], v) for sl in group}):
            diff.append("sstores")
        return not diff, diff, None, isinstance(tr2.get("gas"), int) and tr2["gas"] >= cap

    capped = None
    for v in PERTURB_FILLS:
        stack = [list(slots)]
        while stack:
            group = stack.pop()
            if stat["traces"] >= PERTURB_TRACES_MAX:
                capped = {"n_slots": len(slots), "traces": stat["traces"], "cap": PERTURB_TRACES_MAX,
                          "stopped_at_fill": hex(v)}
                break
            same, diff, err, hit = try_group(group, v)
            if same or len(group) == 1:
                t = {"fill": hex(v), "same": same, "diff": diff, "group_size": len(group), "hit_gas_cap": hit}
                if err is not None:
                    t["error"] = err
                for sl in group:
                    trials[sl].append(t)
                continue
            half = len(group) // 2
            stack.append(group[half:])
            stack.append(group[:half])
        if capped:
            break
    res = []
    for sl in slots:
        ts = trials[sl]
        if any(not t["same"] for t in ts):
            eff = True
        elif len(ts) == len(PERTURB_FILLS):
            eff = False
        else:
            eff = None                      # 상한에 닿아 모든 값에서 판정하지 못했다 — 모름
        res.append({"slot": sl, "gas_cap": cap, "effect": eff, "trials": ts,
                    "by_group": any(t["group_size"] > 1 for t in ts),
                    "first_read_stmt": first[sl]["stmt"] if first[sl] else None,
                    "first_read_next_sstore": first[sl]["next_sstore"] if first[sl] else None})
    if capped is not None:
        capped["undecided_slots"] = sum(1 for x in res if x["effect"] is None)
    summary = {"n_slots": len(slots), "traces": stat["traces"], "sec": round(stat["sec"], 2),
               "max_trace_sec": round(stat["max_trace_sec"], 2), "capped": capped}
    return res, summary


def block_env_check(anvil, tx, ov):
    """(B-2026-12-15-15) 대상 호출과 같은 from·value·blockOverrides 로 탐침을 불러, 놓은 블록 값이 실제 실행 환경에 들어갔는지 본다.
    anvil 1.9.0 실측: gasPrice 0 호출에서는 baseFee override 가 0 으로 바뀐다(하네스는 gasPrice 0 으로 부른다).
    어긋나면 H2 실패(block_override_not_applied) — 케이스 값을 조용히 다른 값으로 실행하지 않는다. 탐침 설치는 스냅샷 안에서 하고 되돌린다."""
    snap = C.rpc(anvil.url, "evm_snapshot", [])
    try:
        C.rpc(anvil.url, "anvil_setCode", [C.PROBE_ADDR, C.PROBE_CODE])
        ptx = {"from": tx["from"], "to": C.PROBE_ADDR, "data": "0x", "value": tx.get("value", "0x0"),
               "gas": hex(100_000), "gasPrice": "0x0"}
        pr = C.rpc(anvil.url, "debug_traceCall", [ptx, "latest", {"tracer": "callTracer", "blockOverrides": ov}])
        env = C.probe_decode(pr.get("output"))
    finally:
        C.rpc(anvil.url, "evm_revert", [snap])
    bad = {k: {"set": v, "seen": hex(env[OV_PROBE_FIELD[k]])} for k, v in ov.items()
           if env[OV_PROBE_FIELD[k]] != int(v, 16)}
    if bad:
        raise Stage("H2_materialize", "block_override_not_applied", bad)


def inject_plan(anvil, tx, ov, addr, r):
    """기준 실행(anvil debug_traceCall)의 입력 전체를 도구 중립 꼴로 낸다 — W1·W2·W3b 가 같은 입력을 받는지 대조할 정본.
    prestate = 이 tx 가 건드리는 계정의 실행 직전 {balance, nonce, code, storage(읽거나 쓴 slot)}.
    reference = 기준 실행의 종료 형태·반환 데이터·storage 쓰기 순서열(마지막 값이 사후 상태)."""
    opt = {"tracer": "prestateTracer", "tracerConfig": {"diffMode": False}}
    if ov:
        opt["blockOverrides"] = ov
    pre = C.rpc(anvil.url, "debug_traceCall", [tx, "latest", opt])
    blk = C.rpc(anvil.url, "eth_getBlockByNumber", ["latest", False])
    # 실행 환경 값(블록 문맥 전체·chain id·msg.value): 같은 from·value·blockOverrides 로 탐침을 불러 읽는다. override 하지 않은
    # 블록 값(coinbase·gaslimit·basefee·prevrandao 등)도 기준 실행이 본 값을 기대값으로 삼기 위해서다(VERIFY_B-2026-12-12-40 1).
    # 탐침 코드는 읽은 뒤 지운다(대상 tx 는 이 주소를 건드리지 않으므로 prestate 에 없다).
    C.rpc(anvil.url, "anvil_setCode", [C.PROBE_ADDR, C.PROBE_CODE])
    popt = {"tracer": "callTracer"}
    if ov:
        popt["blockOverrides"] = ov
    try:
        ptx = {"from": tx["from"], "to": C.PROBE_ADDR, "data": "0x", "value": tx.get("value", "0x0"),
               "gas": hex(100_000), "gasPrice": "0x0"}
        pr = C.rpc(anvil.url, "debug_traceCall", [ptx, "latest", popt])
        env = C.probe_decode(pr.get("output"))
    finally:
        C.rpc(anvil.url, "anvil_setCode", [C.PROBE_ADDR, "0x"])
    return {"version": 2,
            "chain_id": int(C.rpc(anvil.url, "eth_chainId", []), 16),
            "block": dict(ov or {}),
            "exec_env": env,
            "latest_block": {"number": blk.get("number"), "timestamp": blk.get("timestamp")},
            "tx": dict(tx), "target": addr.lower(),
            "prestate": pre,
            "reference": {"exit": r["exit"]["kind"], "return_data": r["exit"].get("return_data"),
                          "panic_code": r["exit"].get("panic_code"), "error_string": r["exit"].get("error_string"),
                          "sstore_seq": r["sstore_seq"]}}


def run_case(anvil, b, idx, cmap, case, addr, fd, sig, fabi, imm, imm_rows, srefs=None, layout=None):
    out = {"H": {"H1_build": {"ok": True, "reason": None}}}
    imm_rows = [s for s in case["state"] if "immutable" in s]
    # CASE_SCHEMA d2-b.5 `immutable_fixed`: 값이 소스로 정해지는 immutable(상수 초기식·address(this)) 가운데 입력 칸이 아닌 것 —
    # IQDebug 입력은 아니지만 생성자를 건너뛰므로(C-26) 하네스가 써 넣어야 한다. 우리 빌드의 immutableReferences 로 이름을 찾는다
    # (케이스의 code_refs 는 대상 빌드 기준이라 하네스(__H) 빌드와 다를 수 있다). (B-2026-12-13-108)
    fixed_rows = [{"path": x["name"], "value": x["value"], "type": x.get("type", ""), "fixed": True,
                   "immutable": {"name": x["name"], "declared_in": x.get("declared_in")}}
                  for x in case.get("immutable_fixed") or []]
    all_imm = list(imm_rows) + fixed_rows
    imm_done, imm_missing = patch_immutables(anvil, addr, all_imm, imm, case, idx, addr) if all_imm else ([], [])
    srows, sref_unresolved = sref_rows(case, srefs, layout) if srefs else ([], [])
    words, unresolved, merged = storage_words(case, addr, idx, srows)
    unresolved += sref_unresolved
    for slot, w, _ in words:
        C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(slot), C.u256_hex(w)])
    # (v24, DECISIONS D2-73·C-51, IRETURN_WHOLE_HARNESS 2 판 2 절) interface 조회: 한 행 = 이름 하나 = 자리 목록. 받는 쪽 주소로 나누지 않고
    #   실행된 호출을 자리(AST src → FunctionCall id)로 호출(정규 글)에 묶어 (to, calldata) 열쇠로 그 호출의 word 들을 놓는다(아래 라운드 고리).
    #   반환 접근(`[i]`·`.멤버`)은 반환 데이터의 그 word 자리다(27-37 (4)).
    calls, site_calls, blank = cg2_calls(case, b, idx, addr)
    mocks = {}                                   # 대역 주소 → {("cd", calldata): [word | None]}
    placed = {}                                  # (to, calldata) → 놓은 호출의 정규 글

    def _put(to, data, c):
        ws = mocks.setdefault(to, {}).setdefault(("cd", data), [])
        for pos, (v, slot) in sorted(c["words"].items()):
            ws.extend([None] * (pos + 1 - len(ws)))
            ws[pos] = v
        placed[to, data] = c["canonical"]
    mock_code = env_mock_code().lower()
    dyn, dyn_skipped = dyn_default_returns(idx)       # (B-2026-12-13-161) 선언 반환형에 맞춘 기본 응답(케이스 값이 우선)
    out["mock_dyn_default"] = {"selectors": len(dyn), "skipped": dyn_skipped}
    params, pinfo = param_args(case, fabi["inputs"], addr, idx, srefs)
    data = calldata(sig, params)
    ov, unsup = X.block_overrides(case.get("context"))
    # (B-2026-12-15-15) 케이스가 prevrandao(·difficulty)를 주지 않으면 하네스 고정 값 — anvil 블록 mixHash 는 실행마다 무작위다
    out["block_harness_default"] = {}
    if "random" not in ov:
        ov["random"] = f"0x{BASE_PREVRANDAO:064x}"
        out["block_harness_default"]["random"] = ov["random"]
    sender = case["addresses"][case["sender"]]["hex"]
    # 가스 가격 0 — sender 잔고(케이스 칸이 아님)에 기대지 않는다. msg.value 가 있으면 sender 잔고를 그 값으로 둔다(기록).
    value = int(case.get("value") or 0)
    ctx_value = (case.get("context") or {}).get("msg.value")
    if ctx_value is not None and int(ctx_value) != value:     # CASE_SCHEMA d2-b.2: value = context["msg.value"]
        raise Stage("H2_materialize", "msg_value_mismatch", {"value": value, "context": ctx_value})
    tx = {"from": sender, "to": addr, "data": data, "gas": hex(30_000_000), "gasPrice": "0x0", "value": hex(value)}
    if value:
        C.rpc(anvil.url, "anvil_setBalance", [sender, hex(value)])
    out["sender_balance_set"] = value or None
    tbal = (case.get("context") or {}).get(X.CTX_TARGET_BALANCE)
    if tbal is not None:
        tbal = int(tbal)
        if tbal < value:
            raise Stage("H2_materialize", "target_balance_below_value", {"balance": tbal, "value": value})
        C.rpc(anvil.url, "anvil_setBalance", [addr, hex(tbal - value)])
    out["target_balance_set"] = tbal
    block_env_check(anvil, tx, ov)                          # (B-2026-12-15-15) 놓은 블록 값이 실행 환경에 들어갔는지
    case_slots = {s for s, _, _ in words}
    out["H"]["H2_materialize"] = {"ok": True, "reason": None}
    env_mocks = []
    # 코드 없는 호출 대상이 더 나오지 않을 때까지 EnvMock 을 놓고 다시 실행한다(2026-12-12, B-2026-12-12-09). 안전 상한 MOCK_ROUNDS_MAX —
    #   닿으면 H3 mock_rounds_exceeded(B-2026-12-12-16).
    # (v24) 자리 값: 라운드마다 실행 순서로 보아 아직 답을 받지 못한 첫 자리 호출 하나만 묶고 다시 실행한다 — 그 뒤 호출의 흐름·인자는
    #   이 답에 따라 바뀔 수 있다. 한 자리의 호출 후보가 하나면 그 호출(인자를 보지 않음 — 반복 안 자리는 바퀴마다 같은 값), 둘 이상이면
    #   계산한 calldata 로 고른다(못 고르면 마지막에 cg2_args_mismatch). 이미 놓인 (to, calldata)에 다른 호출이 닿으면 word 가 모두 같을 때만
    #   받아들이고, 다르면 cg2_site_collision(C-51 — 대역에 차례 수를 두지 않는다).
    rounds, exceeded, base_gas = 0, None, None
    bound_log = []
    while True:
        rounds += 1
        # (B-0, B-2026-12-13-88) trace 는 analyze_trace 와 가스 읽기에만 쓰고 바로 놓는다
        try:
            frames_ct = call_frames(anvil, tx, ov) if calls or blank else None
            tr = X.trace_call(anvil, tx, ov)
        except RuntimeError as e:
            raise Stage("H3_execute", "rpc_error", str(e)[:300])
        r = X.analyze_trace(tr, b, idx, cmap, anvil, addr, case_slots, fd, mock_addrs=env_mocks,
                            create_inits=[f["input"] for f in frames_ct if f["type"] in ("CREATE", "CREATE2")]
                            if frames_ct is not None else None)
        base_gas = tr.get("gas")
        tr = None
        r_calls = r.pop("_calls", None)
        execs = cg2_execs(r_calls, frames_ct, idx, data=True) if frames_ct is not None else []
        new = sorted({c["to"] for c in r["codeless_calls"]} - set(env_mocks))
        touched = None
        for (_step, site, to, sel, data) in execs:
            cs = site_calls.get(site)
            if not cs:
                continue
            c = pick_call(cs, data, to)
            if c is None:
                continue                         # 고를 수 없는 호출 — 마지막 검사가 cg2_args_mismatch 로 멈춘다
            if sel not in c["sels"]:
                raise Stage("H2_materialize", "cg2_site_selector_mismatch", {"canonical": c["canonical"], "selector": sel})
            if (to, data) in placed:
                if placed[to, data] != c["canonical"]:
                    have = mocks[to][("cd", data)]
                    if any(pos < len(have) and have[pos] is not None and have[pos] != v for pos, (v, _s) in c["words"].items()):
                        raise Stage("H2_materialize", "cg2_site_collision", {"canonical": [placed[to, data], c["canonical"]],
                                                                             "receiver": to, "calldata": data[:202]})
                continue
            if is_precompile(to):
                raise Stage("H2_materialize", "cg2_receiver_precompile", {"canonical": c["canonical"], "receiver": to})
            if not cg2_receiver_code_ok(anvil, to, mock_code):
                raise Stage("H2_materialize", "cg2_receiver_has_code", {"canonical": c["canonical"], "receiver": to,
                                                                        "is_target": to == addr.lower()})
            _put(to, data, c)
            bound_log.append({"canonical": c["canonical"], "receiver": to, "round": rounds})
            touched = to
            break
        if touched is not None:
            install_mock(anvil, touched, merge_mock_words(dyn, mocks[touched]))
            if touched not in env_mocks:
                env_mocks.append(touched)
        if not new and touched is None:
            break
        if rounds >= MOCK_ROUNDS_MAX:
            exceeded = new or [touched]
            break
        for a in new:
            if a in mocks:
                continue                         # 같은 라운드에 자리 값으로 이미 놓았다
            install_mock(anvil, a, dyn)
            env_mocks.append(a)
    # 마지막 실행의 검사 — 조용히 넘기지 않는다
    if exceeded is None:
        for (_step, site, to, sel, data) in execs:
            cs = site_calls.get(site)
            if not cs:
                continue
            c = pick_call(cs, data, to)
            if c is None:
                nr = [x for x in cs if x["norow"]]
                raise Stage("H2_materialize", "cg2_args_mismatch",
                            {"canonical": sorted(x["canonical"] for x in cs), "selector": sel, "got": data[:202],
                             "want": sorted(x["data"][:202] for x in cs if x["data"])[:3], **({"expr_reverts": True} if nr else {})})
            if placed.get((to, data)) is None:   # 구성상 나오면 안 된다(자리 값을 받지 못한 자리 호출)
                raise Stage("H2_materialize", "cg2_receiver_mismatch", {"canonical": c["canonical"], "receiver": to})
    blank_sites = {s for q in blank for s in q["sites"]}
    answers = answer_counts([x[1:] for x in execs], site_calls, placed, set(env_mocks), blank_sites) if exceeded is None else {}
    called_sites = {x[1] for x in execs}
    push32 = r.pop("_target_push32_pcs", [])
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
    # 케이스가 주지 않은 immutable(자리 = 0): 읽었으면 명시 실패, 아니면 기록만(B-2026-12-13-103)
    out["immutable_unprovided"] = unprovided_immutables(imm, imm_done, push32)
    read = [u["name"] for u in out["immutable_unprovided"] if u["read"]]
    if read and out["H"]["H3_execute"]["ok"]:
        out["H"]["H3_execute"] = {"ok": False, "reason": "immutable_unprovided_read", "detail": read}
    # (B-2026-12-13-161) 하네스 stub(미구현 함수)에 닿았으면 명시 실패 — 그 반환은 소스가 정하지 않는다
    out["unimplemented_reached"] = unimplemented_reached(b, r["statements"])
    if out["unimplemented_reached"] and out["H"]["H3_execute"]["ok"]:
        out["H"]["H3_execute"] = {"ok": False, "reason": "unimplemented_reached", "detail": out["unimplemented_reached"]}
    # 워크플로 주입 계획(⑷, B-2026-12-12-41): 이 tx 를 실행하기 직전 상태 = prestateTracer(비 diff)가 내는 계정별
    # code·balance·nonce·읽거나 쓴 storage. 섭동 전에 뜬다(섭동은 끝나면 되돌리지만 순서로 분명히 한다).
    # run_exec_v2 가 파일로 빼고 기록에는 경로·해시만 남긴다.
    out["_inject_plan"] = inject_plan(anvil, tx, ov, addr, r)
    if PERTURB_ENABLED:
        out["out_of_case_perturb"], pstat = perturb_out_of_case(anvil, b, idx, cmap, tx, ov, addr, case_slots, fd,
                                                                env_mocks, r, base_gas)
    else:
        out["out_of_case_perturb"], pstat = None, {"disabled": True}
    out["out_of_case_perturb_stat"] = pstat
    out["out_of_case_perturb_capped"] = (pstat or {}).get("capped")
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
                          "cg2_mocks": {k: [key_text(y) for y in v] for k, v in mocks.items()},
                          "cg2_calls": [{"canonical": c["canonical"], "slots": c["slots"], "sites": len(c["sites"]),
                                         "shared": any(len(site_calls[i]) > 1 for i in c["sites"]),
                                         **({"norow": c["norow"]} if c["norow"] else {})} for c in calls.values()],
                          "cg2_bound": bound_log,
                          "cg2_not_called": sorted(c["canonical"] for c in calls.values() if not c["sites"] & called_sites),
                          **({"cg2_blank_rows": [q["slot"] for q in blank]} if blank else {}),
                          **({"cg2_answers": answers} if calls or blank else {}),
                          **({"cg2_arg_mode": EXT_ARG_MODE} if any(c["data"] or c["norow"] for c in calls.values()) else {}),
                          "env_mocks_default": [a for a in env_mocks if a not in mocks],
                          "context_unsupported": unsup, "mock_rounds": rounds}
    out["case_same_cell"] = case.get("same_cell")
    return out
