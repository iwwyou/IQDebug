"""⑷ 워크플로별 입력 주입 확인 (B-2026-12-12-41, 사용자 승인 2026-12-12 "응 그렇게 baseline에 요청해줘",
EXPERIMENT_PLAN §0.6a-2·3 통합 파일럿의 입력 주입 부분). 시간 측정이 아니다 — 같은 입력이 들어가는지만 본다.

정본 = 기준 실행(case_v2, anvil debug_traceCall)이 낸 주입 계획(`<exec>.plans/<hash>.json`, case_v2.inject_plan):
  prestate (tx 직전 계정별 code·balance·nonce·읽거나 쓴 storage), 블록 문맥(blockOverrides), chain id, tx(from·to·data·value·gas),
  reference (종료 형태·반환 데이터·storage 쓰기 순서열).
세 도구가 각자의 수단으로 같은 계획을 넣는다.
  W1   forge test: vm.etch·vm.deal·vm.setNonceUnsafe·vm.store·vm.warp·vm.roll·vm.chainId·vm.prank(from, from) + call{value, gas}
  W2   anvil(--chain-id) + RPC anvil_setCode·anvil_setBalance·anvil_setNonce·anvil_setStorageAt + cast call --block.number·--block.time
  W3b  Hardhat 3 EDR: hardhat_setCode·setBalance·setNonce·setStorageAt + hardhat_mine·evm_setNextBlockTimestamp + 사칭 tx
대조:
  (a) 주입 직후 값 — 도구 안에서 다시 읽는다(W1 vm.load·.code·.balance / W2·W3b eth_getStorageAt·eth_getCode·eth_getBalance).
      실행 환경(블록 문맥 7 값·chain id·msg.value)은 기준 실행이 탐침(common.PROBE_CODE: TIMESTAMP NUMBER CHAINID COINBASE
      GASLIMIT BASEFEE PREVRANDAO CALLVALUE GASPRICE ORIGIN)으로 읽은 값(plan.exec_env)을 기대값으로 삼는다 — override 하지 않은 블록 값도
      도구 기본값에 맡기지 않는다(VERIFY_B-2026-12-12-40 1). W1·W2 는 같은 from·value 로 탐침을 불러 읽고, W3b 는 tx 가 든
      블록의 필드·eth_chainId·tx.value·tx.gasPrice·tx.from 으로 읽는다. msg.value 도 실제로 다시 읽는다(같은 검증 2).
  (b) 종료 형태 (c) 반환 데이터(revert 면 revert 데이터) (d) 사후 상태 = 기준 실행이 쓴 slot 의 호출 뒤 값(W2 cast call 은 상태를
      바꾸지 않으므로 없음 — 도구 성질, 실패가 아님).
  케이스에 관찰 지점(observe.points)이 없으므로(observe = {"exit": ["ret", "state"]}) 지점 값 대조는 없다.
  W3b 의 console.log 계측 빌드에 기준 코드를 맞추는 것(계측 빌드의 immutable 자리)은 관찰 지점이 생길 때 한다 — 지금은 기준 코드를
  그대로 놓는다(W1·W2 와 같다).
넣을 수 없는 입력은 (케이스, 도구, 항목) 별 명시적 실패로 센다(같은 입력 원칙 B.1-1). 조용히 기본값으로 두지 않는다.
"""
import datetime
import json
import os
import re

import common as C

W1_SOLC = "0.8.38"
PROBE_ADDR, PROBE_CODE, PROBE_FIELDS = C.PROBE_ADDR, C.PROBE_CODE, C.PROBE_FIELDS


def _i(x):
    if x is None:
        return 0
    if isinstance(x, int):
        return x
    return int(x, 16) if str(x).startswith("0x") else int(x)


def _hex32(v):
    return "0x" + format(v, "064x")


# ------------------------------------------------------------------ 계획 → 주입 항목

def plan_items(plan, rec):
    """주입 항목 = [{kind, key, expected}]. kind 는 집계 단위(입력 종류).
    key = ("code"|"balance"|"nonce", 주소) · ("storage", 주소, slot) · ("context", 이름) · ("chainid",) · ("msg_value",)."""
    m = rec.get("materialize") or {}
    tgt = plan["target"]
    cg2 = {a.lower() for a in (m.get("cg2_mocks") or {})}
    env = {a.lower() for a in (m.get("env_mocks_default") or [])}
    sender = plan["tx"]["from"].lower()
    items = []
    for a, acc in sorted(plan["prestate"].items()):
        a = a.lower()
        role = ("target" if a == tgt else "cg2_mock" if a in cg2 else "env_mock" if a in env
                else "sender" if a == sender else "other")
        code = (acc.get("code") or "0x").lower()
        if code not in ("0x", ""):
            kind = {"target": "immutable" if m.get("immutables") else "target_code",
                    "cg2_mock": "cg2_mock", "env_mock": "env_mock"}.get(role, "other_code")
            items.append({"kind": kind, "key": ["code", a], "expected": code})
        bal = _i(acc.get("balance"))
        if bal or role in ("target", "sender"):
            kind = {"target": "target_balance", "sender": "sender_balance"}.get(role, "other_balance")
            items.append({"kind": kind, "key": ["balance", a], "expected": bal})
        if acc.get("nonce") is not None and code not in ("0x", ""):
            items.append({"kind": "nonce", "key": ["nonce", a], "expected": _i(acc.get("nonce"))})
        for s, v in sorted((acc.get("storage") or {}).items()):
            kind = {"target": "storage", "cg2_mock": "cg2_mock", "env_mock": "env_mock"}.get(role, "other_storage")
            items.append({"kind": kind, "key": ["storage", a, _hex32(_i(s))], "expected": _i(v)})
    env = plan["exec_env"]
    for k in PROBE_FIELDS:
        kind = {"block.chainid": "chainid", "msg.value": "msg_value"}.get(k, k)   # 블록 값·tx.gasprice·tx.origin 은 필드별로 센다
        items.append({"kind": kind, "key": ["env", k], "expected": env[k]})
    return items


def reference_post(plan):
    """기준 실행 뒤 값: 정상 종료면 쓰기 순서열의 slot 별 마지막 값, 아니면(되돌려짐) 실행 전 값."""
    ref = plan["reference"]
    pre = {}
    for a, acc in plan["prestate"].items():
        for s, v in (acc.get("storage") or {}).items():
            pre[(a.lower(), _hex32(_i(s)))] = _i(v)
    post = {}
    for a, s, v in ref["sstore_seq"]:
        k = (a.lower(), _hex32(_i(s)))
        post[k] = _i(v) if ref["exit"] == "normal" else pre.get(k, 0)
    return post


def compare(plan, rec, got):
    """got = 도구 결과 {setup_error?, readback{key(json): 값}, injected_fail{key: 사유}, exit_ok, return_data, post{(a,s): v}}.
    반환 = {items[{kind, key, status(넣음|다름|못 넣음), expected, got?, why?}], exit_same, return_same, post_same, ...}."""
    out = {"items": []}
    if got.get("setup_error"):
        out["setup_error"] = got["setup_error"]
    rb = got.get("readback") or {}
    fails = got.get("injected_fail") or {}
    for it in plan_items(plan, rec):
        k = json.dumps(it["key"])
        row = {"kind": it["kind"], "key": it["key"], "expected": it["expected"]}
        if k in fails:
            row.update(status="못 넣음", why=fails[k])
        elif k in rb:
            row["got"] = rb[k]
            row["status"] = "넣음" if rb[k] == it["expected"] else "다름"
        elif got.get("setup_error"):
            row.update(status="못 넣음", why="setup_error")
        else:
            row.update(status="못 넣음", why="no_readback")
        out["items"].append(row)
    ref = plan["reference"]
    if "exit_ok" in got:
        out["exit_ref"] = ref["exit"]
        out["exit_same"] = got["exit_ok"] == (ref["exit"] == "normal")
        rd_ref = (ref.get("return_data") or "0x").lower()
        rd = (got.get("return_data") or "0x").lower()
        out["return_same"] = rd == rd_ref
        if not out["return_same"]:
            out["return_ref"], out["return_got"] = rd_ref[:200], rd[:200]
        # 종료는 정상/비정상 두 값뿐이다 — revert 이유·panic 코드는 반환 데이터로 가른다(VERIFY_B-2026-12-12-40 3)
        out["outcome"] = ("same" if out["exit_same"] and out["return_same"]
                          else "exit_same_data_differs" if out["exit_same"] else "exit_differs")
    if got.get("post") is not None:
        exp = reference_post(plan)
        diff = {f"{a}:{s}": [v, got["post"].get(f"{a}:{s}")] for (a, s), v in exp.items()
                if got["post"].get(f"{a}:{s}") != v}
        out["post_same"] = not diff
        if diff:
            out["post_diff"] = dict(list(diff.items())[:20])
    else:
        out["post_same"] = None                 # 도구가 사후 상태를 내지 않음(W2 cast call)
    return out


# ------------------------------------------------------------------ 준비 요구량(B.1) 워크플로 층 (B-2026-12-13-103)
# 사용자 결정 2026-12-13(보수적 비교): 도구 시간은 최선 경로(기준 실행의 실행 코드를 etch·setCode)로 재고, 준비 작업은 빠짐없이 따로 센다.
# 기준 실행 층(case_v2.base_prep: R_*, C_slot, 하네스가 한 일)과 짝이다. 여기서는 도구마다 실제로 한 일을 계획·생성물에서 센다.
TOOL_ENV_ACTIONS = {
    # 블록 문맥·tx 문맥을 맞추는 동작 수(도구 수단 기준). W2 는 prevrandao 를 맞출 수단이 없다(0, 다시 읽은 값이 '다름' 이면 못 넣음으로 셈).
    "W1": ["vm.chainId", "vm.warp", "vm.roll", "vm.coinbase", "vm.fee", "vm.prevrandao", "vm.txGasPrice", "vm.prank",
           "foundry.toml block_gas_limit"],
    "W2": ["--chain-id", "--gas-limit", "--block-base-fee-per-gas", "anvil_setCoinbase", "--block.time", "--block.number",
           "--from", "--gas-price"],
    "W3b": ["config chainId", "config blockGasLimit", "config transactionGasCap", "hardhat_mine", "evm_setNextBlockTimestamp", "hardhat_setCoinbase",
            "hardhat_setPrevRandao", "hardhat_setNextBlockBaseFeePerGas", "hardhat_impersonateAccount", "sender fee balance"],
}
# 도구에 맞출 수단이 없는 실행 환경 항목(cause = tool_unsupported 의 근거). 수단이 있는데 못 넣은 것은 harness_incomplete 다.
TOOL_NO_MEANS = {"W1": set(), "W2": {"block.prevrandao"}, "W3b": set()}
# (B-2026-12-15-18) W2 anvil 의 EVM 규칙 — 기준 실행 case_v2.EVM_HARDFORK 와 같은 값. case_v2 를 import 하지 않고 값을 둔다
# (inject_v2 는 case_v2 에 기대지 않는다). 두 값이 다르면 check_w2_hardfork 점검이 잡는다.
W2_HARDFORK = "osaka"
# 문맥 값(PROBE_FIELDS) → 그 값을 읽는 opcode(기준 실행 opcodes 와 대조, tool_prep). None = 늘 쓰임(msg.value 는 값 이동).
# NUMBER 와 BLOCKHASH(현재 번호 기준 창), PREVRANDAO 는 옛 이름 DIFFICULTY 도 함께 본다.
# tx.gasprice·block.basefee 에는 BALANCE 도 둔다(B-2026-12-13-118, 검증 세션 제안): 실행 시작 때 보낸 사람 잔액에서 가스 선불
# (gas × 실효 가스 가격)이 빠지므로 BALANCE 로 보낸 사람·tx.origin 잔액을 읽으면 값이 보인다. 잘못 '안 읽음' 으로 빼지 않는 보수적 쪽이다.
# block.coinbase 는 수수료가 실행 뒤에 들어오므로 COINBASE 만으로 된다.
ENV_OPCODES = {"block.number": {"NUMBER", "BLOCKHASH"}, "block.timestamp": {"TIMESTAMP"}, "block.coinbase": {"COINBASE"},
               "block.prevrandao": {"PREVRANDAO", "DIFFICULTY"}, "block.basefee": {"BASEFEE", "BALANCE"},
               "block.gaslimit": {"GASLIMIT"}, "block.chainid": {"CHAINID"}, "tx.gasprice": {"GASPRICE", "BALANCE"},
               "tx.origin": {"ORIGIN"}, "msg.value": None}
TOOL_NODE = {"W1": 0, "W2": 1, "W3b": 1}          # 따로 띄우는 노드(W1 은 forge test 안의 EVM)
TOOL_ENTRY = {"W1": 1, "W2": 0, "W3b": 1}         # 도구가 요구하는 진입 산출물(테스트 계약·스크립트). W2 는 cast call 한 줄
def project_actions(tool, facts):
    """프로젝트(타깃 작업 사본)마다 1 회 하는 준비(A_proj) — 프로젝트 사실(facts = run_inject_v2.project_facts: norm_sources
    manifest 의 비상대 import 뿌리 수, 외부 라이브러리 유무)에서 계산한다. 함수별 비용과 나눠 보고한다. IQDebug deps pkl 의 짝이다.
    대상 빌드(실행 코드를 얻는 빌드)는 세 도구 공통이라 target_build 로 따로 낸다. 도구별 합계 = target_build + 도구만의 추가분
    (VERIFY_B-2026-12-13-105 2 — W1 은 대상과 테스트를 같은 forge 프로젝트에서, W3b 는 Hardhat 프로젝트 하나에서 빌드하므로
    project_create·solc_pin 은 target_build 에서만 센다). W2 는 하네스가 만든 그 빌드를 그대로 쓴다(--with-local-artifacts) —
    사용자라면 직접 해야 하므로 target_build_by_harness 로 표시한다."""
    if tool == "target_build":
        return {"project_create": 1, "solc_pin": 1, "remappings": facts["remappings"],
                "lib_precompile": int(facts["libraries"] > 0)}
    if tool == "W1":     # 추가분: forge-std 설치·그 remapping·테스트 파일
        return {"dep_install": 1, "remappings": 1, "test_file": 1}
    if tool == "W2":     # 추가분 없음 — 대상 빌드를 하네스가 대신 만들었다는 표시만
        return {"target_build_by_harness": 1}
    if tool == "W3b":    # 추가분: 스크립트
        return {"script": 1}
    raise SystemExit("모르는 도구: " + tool)
_READBACK_TAGS = ("__C__", "__B__", "__N__", "__S__", "__E__", "__P__")   # 주입 확인용 다시 읽기 — 실제 사용자는 쓰지 않는다


def _gen_lines(fp, skip_tags=()):
    """L_add: 생성물 줄 수. 빈 줄·주석 줄·import·pragma·SPDX 와 다시 읽기(확인용) 줄은 뺀다."""
    if not os.path.exists(fp):
        return 0
    n = 0
    with open(fp, encoding="utf-8") as f:
        for line in f:
            t = line.strip()
            if not t or t.startswith("//") or t.startswith("import ") or t.startswith("pragma ") or "SPDX" in t:
                continue
            if any(tag in t for tag in skip_tags):
                continue
            n += 1
    return n


def tool_prep(plan, rec, tool, d, got, cmp_):
    """도구 한 번의 준비 요구량과 실행 결과 필드(B.1). A_slot_tool = 0 — v2 는 모든 storage 를 기준 실행 prestate 의
    (주소, slot) 로 놓는다(stdstore·cast index 를 쓰지 않음). 그 slot 은 하네스가 계산한 것이라 A_slot_harness 로 센다."""
    accts = _accounts(plan)
    tgt = plan["target"]
    m = rec.get("materialize") or {}
    n_code = sum(1 for x in accts if x["code"])
    n_nonce = sum(1 for x in accts if x["code"] and x["nonce"] is not None)
    slots_t = sum(len(x["storage"]) for x in accts if x["addr"] == tgt)
    slots_o = sum(len(x["storage"]) for x in accts if x["addr"] != tgt)
    env_acts = TOOL_ENV_ACTIONS[tool]
    prep = {
        "A_slot_tool": 0,
        "A_slot_harness": {"target": slots_t, "other": slots_o, "total": slots_t + slots_o},
        "A_code_harness": n_code,
        # env_required = 케이스·함수가 쓰는 문맥 항목(기준 실행 층 R_env 와 같은 수), env_emitted = 도구가 케이스와 무관하게 늘 하는 동작.
        # 주입 확인용 탐침(probe)은 세지 않는다 — 실제 사용자는 하지 않는다(L_add 에서 다시 읽기 줄을 뺀 것과 같은 이유).
        "A_env": {"node_start": TOOL_NODE[tool], "code_set": n_code, "nonce_set": n_nonce,
                  "env_required": ((rec.get("prep") or {}).get("R_env") or {}).get("context"),
                  "env_emitted": len(env_acts) + len(accts),
                  "env_emitted_detail": {"context_actions": len(env_acts), "balance_set": len(accts)}},
        "A_access": {"entry_artifact": TOOL_ENTRY[tool], "harness_contract": int(bool(rec.get("harness"))),
                     "public_entry": 0},
        "E_src": 0,                          # 대상 소스를 고치지 않는다(관찰 지점 없음 — console.log 계측 없음)
        "L_add": (_gen_lines(os.path.join(d, "test", "Inject.t.sol"), _READBACK_TAGS) if tool == "W1"
                  else _gen_lines(os.path.join(d, "hardhat.config.mjs")) if tool == "W3b" else 0),
        "F_cli": ({"commands": 1 + n_code + n_nonce + len(accts) + slots_t + slots_o + 1,
                   "slot_args": slots_t + slots_o} if tool == "W2" else None),
    }
    # 실행 결과 필드(B.1): setup·termination·goal_reached·cause·dep_mode
    err = got.get("setup_error") or ""
    stage = got.get("setup_stage")
    bad = [x for x in cmp_["items"] if x["status"] != "넣음"]
    # 기준 실행이 읽지 않은 문맥 값의 차이는 준비 실패가 아니다(B-2026-12-13-115, 검증 세션 지적): 그 값을 읽는 opcode 가 기준 실행의
    # 어느 프레임(target·mock·other)에서도 실행되지 않았으면, 다른 입력이 모두 같을 때 도구 실행도 그 값을 읽지 않는다.
    # 항목 상태(다름·못 넣음)는 그대로 두고 env_mismatch_unread 로 따로 남긴다. msg.value 는 값 이동이라 늘 쓰인다(None).
    ops_read = set()
    if "opcodes" not in rec:
        raise SystemExit(f"기준 실행 기록에 opcodes 가 없다: {rec.get('case_id')}")
    for fr in rec["opcodes"].values():
        ops_read |= set(fr)
    unread = [x for x in bad if x["key"][0] == "env" and ENV_OPCODES[x["key"][1]] is not None
              and not (ENV_OPCODES[x["key"][1]] & ops_read)]
    bad = [x for x in bad if x not in unread]
    env_kinds = {"chainid", "msg_value", "tx.gasprice", "tx.origin"}
    code_kinds = {"immutable", "target_code", "cg2_mock_code", "other_code", "nonce"}
    is_env = lambda x: x["kind"].startswith("block.") or x["kind"] in env_kinds
    is_code = lambda x: x["kind"] in code_kinds or (x["key"][0] in ("code", "nonce"))
    # setup 은 실패한 단계로 가른다(VERIFY_B-2026-12-13-104 2(b)): 도구 실행 자체의 실패는 setup_stage, 그 밖은 다시 읽은 항목 종류.
    if err:
        smap = {"compile": "F_COMPILE", "timeout": "F_TIMEOUT", "invoke": "F_ACCESS", "harness": "F_HARNESS",
                "tool_setup": "F_DEPLOY"}
        if stage not in smap:                   # 모르는 단계를 조용히 다른 값에 넣지 않는다(VERIFY_B-2026-12-13-105 1)
            raise SystemExit(f"모르는 setup_stage {stage!r}: {err[:200]}")
        setup = smap[stage]
    elif any(is_code(x) for x in bad):
        setup = "F_DEPLOY"
    elif any(is_env(x) for x in bad):
        setup = "F_PRECOND"
    elif bad:
        setup = "F_STATE"
    else:
        setup = "OK"
    term = "return" if got.get("exit_ok") is True else "revert" if got.get("exit_ok") is False else "none"
    goal = cmp_.get("outcome") == "same" and cmp_.get("post_same") is not False
    cause, manual = None, False
    if setup != "OK" or not goal:
        no_means = TOOL_NO_MEANS.get(tool, set())
        if setup == "F_TIMEOUT":
            cause = "resource"
        elif bad and all(x["key"][0] == "env" and x["key"][1] in no_means for x in bad):
            cause = "tool_unsupported"          # 도구에 그 항목을 맞출 수단이 없다(TOOL_NO_MEANS)
        else:
            cause = "harness_incomplete"        # 수단이 있는데 못 넣었거나(우리 쪽), 하네스·도구 실행 오류
        # 입력이 모두 같게 들어갔는데 결과가 다르면 모델링하지 않은 무언가가 있다 — harness_incomplete 로 두고 수동 확인 대상으로 표시한다
        # (사례별 설명은 INPUT_MISMATCH_RECORDS). dataset(케이스 결함)은 여기서 판정할 수 없어 쓰지 않는다.
        manual = not bad and not err
    mocks = bool(m.get("cg2_mocks")) or bool(m.get("env_mocks_default"))
    other = any(x["kind"] == "other_code" for x in plan_items(plan, rec))
    prep.update(env_mismatch_unread=sorted(x["key"][1] for x in unread),
                setup=setup, setup_stage=stage, termination=term, goal_reached=goal, cause=cause, manual_check=manual,
                dep_mode="mocked" if mocks else "real" if other else "none")
    return prep


def _accounts(plan):
    """주입할 계정: 코드가 있거나, 잔고가 있거나, storage 가 있는 계정."""
    acc = []
    for a, x in sorted(plan["prestate"].items()):
        code = (x.get("code") or "0x").lower()
        st = {_hex32(_i(s)): _i(v) for s, v in (x.get("storage") or {}).items()}
        if code in ("0x", "") and not _i(x.get("balance")) and not st:
            continue
        acc.append({"addr": a.lower(), "code": code if code not in ("", "0x") else None,
                    "balance": _i(x.get("balance")), "nonce": _i(x.get("nonce")) if x.get("nonce") is not None else None,
                    "storage": st})
    return acc


def _post_keys(plan):
    return sorted(reference_post(plan))


# ------------------------------------------------------------------ W1 (forge test)

W1_TEST = """// SPDX-License-Identifier: UNLICENSED
// 생성물 (harness/inject_v2.py W1) — 주입 계획을 forge cheatcode 로 넣고 다시 읽은 뒤 호출한다.
pragma solidity {solc};
import {{Test, console}} from "forge-std/Test.sol";

contract InjectTest is Test {{
    function _words(bytes memory blob, uint256 o) internal pure returns (address a, bytes32 s, bytes32 v) {{
        assembly {{
            let p := add(add(blob, 32), o)
            a := shr(96, mload(p))
            s := mload(add(p, 20))
            v := mload(add(p, 52))
        }}
    }}

    function test_inject() public {{
{setup}
        bytes memory st = vm.readFileBinary("plan/storage.bin");
        for (uint256 o = 0; o < st.length; o += 84) {{
            (address a, bytes32 s, bytes32 v) = _words(st, o);
            vm.store(a, s, v);
        }}
{readback}
        for (uint256 o = 0; o < st.length; o += 84) {{
            (address a, bytes32 s, ) = _words(st, o);
            console.log("__S__", a, uint256(s), uint256(vm.load(a, s)));
        }}
        // 실행 환경 탐침: 대상 호출과 같은 prank·value 로 부른다. 보낸 value 는 뒤에서 잔고를 되돌린다.
        vm.etch({probe}, hex"{probe_code}");
        vm.prank({frm}, {frm});
        (bool pok, bytes memory pr) = {probe}.call{{value: {value}}}("");
        require(pok && pr.length == {probe_len}, "probe");
        for (uint256 i = 0; i < {probe_n}; i++) {{
            uint256 w;
            assembly {{
                w := mload(add(add(pr, 32), mul(i, 32)))
            }}
            console.log("__E__", i, w);
        }}
        vm.deal({frm}, {sender_balance});
        vm.deal({probe}, 0);
        bytes memory data = vm.readFileBinary("plan/data.bin");
        vm.prank({frm}, {frm});
        (bool ok, bytes memory ret) = {to}.call{{value: {value}, gas: {gas}}}(data);
        console.log("__EXIT__", ok);
        console.logBytes(ret);
        bytes memory ps = vm.readFileBinary("plan/post.bin");
        for (uint256 o = 0; o < ps.length; o += 84) {{
            (address a, bytes32 s, ) = _words(ps, o);
            console.log("__P__", a, uint256(s), uint256(vm.load(a, s)));
        }}
    }}
}}
"""


def _sol_addr(a):
    """40 자리 hex 리터럴은 Solidity 에서 주소 리터럴(체크섬 검사)이 되므로 64 자리로 채워 정수로 쓴다."""
    return f"address(uint160(uint256(0x{a[2:].lower().rjust(64, '0')})))"


def _blob(rows):
    out = bytearray()
    for a, s, v in rows:
        out += bytes.fromhex(a[2:].rjust(40, "0")) + _i(s).to_bytes(32, "big") + (_i(v) & ((1 << 256) - 1)).to_bytes(32, "big")
    return bytes(out)


def _sender_balance(plan):
    return _i((plan["prestate"].get(plan["tx"]["from"].lower()) or {}).get("balance"))


def _env_words(pairs):
    """[(i, word)] → {["env", 필드] json: 값}"""
    return {json.dumps(["env", PROBE_FIELDS[i]]): w for i, w in pairs}


def w1(plan, d):
    os.makedirs(os.path.join(d, "src"), exist_ok=True)
    os.makedirs(os.path.join(d, "test"), exist_ok=True)
    pd = os.path.join(d, "plan")
    os.makedirs(pd, exist_ok=True)
    env = plan["exec_env"]
    accts = _accounts(plan)
    # 실행 환경: 기준 값 전체를 cheatcode 로 맞춘다. block gas limit 은 cheatcode 가 없어 foundry.toml block_gas_limit 로 둔다.
    setup = [f"        vm.chainId({env['block.chainid']});",
             f"        vm.warp({env['block.timestamp']});",
             f"        vm.roll({env['block.number']});",
             f"        vm.coinbase({_sol_addr(hex(env['block.coinbase']))});",
             f"        vm.fee({env['block.basefee']});",
             f"        vm.prevrandao(bytes32(uint256({env['block.prevrandao']})));",
             f"        vm.txGasPrice({env['tx.gasprice']});"]
    rb = []
    for i, x in enumerate(accts):
        A = _sol_addr(x["addr"])
        if x["code"]:
            with open(os.path.join(pd, f"code_{i}.bin"), "wb") as f:
                f.write(bytes.fromhex(x["code"][2:]))
            setup.append(f'        vm.etch({A}, vm.readFileBinary("plan/code_{i}.bin"));')
            rb.append(f'        console.log("__C__", {A}, keccak256({A}.code) == keccak256(vm.readFileBinary("plan/code_{i}.bin")));')
            if x["nonce"] is not None:
                setup.append(f"        vm.setNonceUnsafe({A}, {x['nonce']});")
                rb.append(f'        console.log("__N__", {A}, uint256(vm.getNonce({A})));')
        setup.append(f"        vm.deal({A}, {x['balance']});")
        rb.append(f'        console.log("__B__", {A}, {A}.balance);')
    with open(os.path.join(pd, "storage.bin"), "wb") as f:
        f.write(_blob([(x["addr"], s, v) for x in accts for s, v in sorted(x["storage"].items())]))
    with open(os.path.join(pd, "post.bin"), "wb") as f:
        f.write(_blob([(a, s, 0) for a, s in _post_keys(plan)]))
    with open(os.path.join(pd, "data.bin"), "wb") as f:
        f.write(bytes.fromhex(plan["tx"]["data"][2:]))
    tx = plan["tx"]
    test = W1_TEST.format(solc=W1_SOLC, setup="\n".join(setup), readback="\n".join(rb), probe=_sol_addr(PROBE_ADDR),
                          probe_code=PROBE_CODE[2:], frm=_sol_addr(tx["from"]), to=_sol_addr(tx["to"]),
                          value=_i(tx.get("value")), gas=_i(tx.get("gas")), sender_balance=_sender_balance(plan),
                          probe_len=32 * len(PROBE_FIELDS), probe_n=len(PROBE_FIELDS))
    with open(os.path.join(d, "test", "Inject.t.sol"), "w", encoding="utf-8", newline="\n") as f:
        f.write(test)
    std = C.posix(C.FORGE_STD)
    toml = ("[profile.default]\nsrc = \"src\"\ntest = \"test\"\nout = \"out\"\nlibs = []\n"
            f"solc = \"{C.solc_path(W1_SOLC)}\"\noptimizer = false\nbytecode_hash = \"none\"\n"
            f"auto_detect_remappings = false\nremappings = [\"forge-std/={std}/\"]\n"
            f"allow_paths = [\"{C.posix(os.path.dirname(C.FORGE_STD))}\"]\n"
            "fs_permissions = [{ access = \"read\", path = \"./plan\" }]\n"
            f"gas_limit = 9223372036854775807\nblock_gas_limit = {env['block.gaslimit']}\ndisable_block_gas_limit = true\n"
            "\n[lint]\nlint_on_build = false\n")
    with open(os.path.join(d, "foundry.toml"), "w", encoding="utf-8") as f:
        f.write(toml)
    rc, out, sec = C.run([C.FORGE, "test", "--offline", "--match-test", "test_inject", "-vv"], cwd=d, timeout=900)
    with open(os.path.join(d, "forge_test.log"), "w", encoding="utf-8") as f:
        f.write(out)
    if "[PASS]" not in out:
        stage = "compile" if ("Compiler run failed" in out or "Error (" in out) else \
            "tool_setup"
        return {"setup_error": "W1 test did not pass: " + out[-600:], "setup_stage": stage, "sec": round(sec, 2)}
    return _parse_w1(out, accts, sec)


def _parse_w1(out, accts, sec):
    rb = {}
    for a, v in re.findall(r"__C__ (0x[0-9a-fA-F]{40}) (true|false)", out):
        a = a.lower()
        code = next(x["code"] for x in accts if x["addr"] == a)
        rb[json.dumps(["code", a])] = code if v == "true" else "code_hash_differs"
    for a, v in re.findall(r"__B__ (0x[0-9a-fA-F]{40}) (\d+)", out):
        rb[json.dumps(["balance", a.lower()])] = int(v)
    for a, v in re.findall(r"__N__ (0x[0-9a-fA-F]{40}) (\d+)", out):
        rb[json.dumps(["nonce", a.lower()])] = int(v)
    for a, s, v in re.findall(r"__S__ (0x[0-9a-fA-F]{40}) (\d+) (\d+)", out):
        rb[json.dumps(["storage", a.lower(), _hex32(int(s))])] = int(v)
    rb.update(_env_words((int(i), int(w)) for i, w in re.findall(r"__E__ (\d+) (\d+)", out)))
    m = re.search(r"__EXIT__ (true|false)\s+(0x[0-9a-fA-F]*)", out)
    post = {f"{a.lower()}:{_hex32(int(s))}": int(v) for a, s, v in re.findall(r"__P__ (0x[0-9a-fA-F]{40}) (\d+) (\d+)", out)}
    res = {"readback": rb, "post": post, "sec": round(sec, 2)}
    if m:
        res["exit_ok"] = m.group(1) == "true"
        res["return_data"] = m.group(2)
    else:
        res["setup_error"] = "W1: no __EXIT__ line"
        res["setup_stage"] = "invoke"
    return res


# ------------------------------------------------------------------ W2 (anvil + cast call)

def w2(plan, build_dir):
    """블록 문맥: timestamp·number 는 cast call --block.time·--block.number, block gas limit·base fee 는 anvil 시작 옵션
    (--gas-limit·--block-base-fee-per-gas, 블록을 캐지 않으므로 최신 블록 = genesis 값), coinbase 는 anvil_setCoinbase,
    chain id 는 --chain-id. prevrandao 는 맞출 수단을 아직 모른다 — 다시 읽은 값이 다르면 '다름' 으로 남는다."""
    env = plan["exec_env"]
    accts = _accounts(plan)
    flags = ["--block.time", str(env["block.timestamp"]), "--block.number", str(env["block.number"])]
    # (B-2026-12-15-18, 검증 세션 결정) EVM 규칙을 기준 실행(case_v2.EVM_HARDFORK)과 같게 명시한다. 주지 않으면 anvil 이
    # 시작 때 genesis(벽시계) 시각으로 규칙을 골라, W2 를 돌리는 날에 따라 규칙이 바뀐다(B-2026-12-15-17 6: 그날은 Bpo1).
    anvil = C.Anvil(chain_id=env["block.chainid"], no_code_size_limit=True, hardfork=W2_HARDFORK)
    anvil.extra += ["--gas-limit", str(env["block.gaslimit"]), "--block-base-fee-per-gas", str(env["block.basefee"])]
    with anvil:
        u = anvil.url
        C.rpc(u, "anvil_setCoinbase", ["0x" + format(env["block.coinbase"], "040x")])
        for x in accts:
            if x["code"]:
                C.rpc(u, "anvil_setCode", [x["addr"], x["code"]])
                if x["nonce"] is not None:
                    C.rpc(u, "anvil_setNonce", [x["addr"], hex(x["nonce"])])
            C.rpc(u, "anvil_setBalance", [x["addr"], hex(x["balance"])])
            for s, v in x["storage"].items():
                C.rpc(u, "anvil_setStorageAt", [x["addr"], s, _hex32(v)])
        C.rpc(u, "anvil_setCode", [PROBE_ADDR, PROBE_CODE])
        rb = {}
        for x in accts:
            if x["code"]:
                rb[json.dumps(["code", x["addr"]])] = C.rpc(u, "eth_getCode", [x["addr"], "latest"]).lower()
                if x["nonce"] is not None:
                    rb[json.dumps(["nonce", x["addr"]])] = _i(C.rpc(u, "eth_getTransactionCount", [x["addr"], "latest"]))
            rb[json.dumps(["balance", x["addr"]])] = _i(C.rpc(u, "eth_getBalance", [x["addr"], "latest"]))
            for s in x["storage"]:
                rb[json.dumps(["storage", x["addr"], s])] = _i(C.rpc(u, "eth_getStorageAt", [x["addr"], s, "latest"]))
        tx = plan["tx"]
        who = ["--from", tx["from"], "--value", str(_i(tx.get("value"))), "--gas-price", str(env["tx.gasprice"])]
        res = {"readback": rb, "post": None}
        rc, out, _ = C.run([C.CAST, "call", PROBE_ADDR, "0x", *who, "--rpc-url", u, *flags])
        words = re.findall(r"0x[0-9a-fA-F]+", out)
        if rc == 0 and words and len(words[-1]) == 2 + 64 * len(PROBE_FIELDS):
            rb.update(_env_words(enumerate(C.probe_decode(words[-1]).values())))
        else:
            res["probe_error"] = out[-300:]
        base = [C.CAST, "call", tx["to"], tx["data"], *who, "--gas-limit", str(_i(tx.get("gas"))), "--rpc-url", u, *flags]
        rc, out, sec = C.run(base, timeout=900)
        res.update(sec=round(sec, 2), cast_out=out[-400:])
        if rc == 0:
            hx = re.findall(r"0x[0-9a-fA-F]*", out.strip().splitlines()[-1] if out.strip() else "")
            res["exit_ok"], res["return_data"] = True, (hx[-1] if hx else "0x")
        else:
            m = re.search(r'data: "?(0x[0-9a-fA-F]*)', out)
            res["exit_ok"], res["return_data"] = False, (m.group(1) if m else None)
            if m is None:
                res["exit_note"] = "revert data not found in cast output"
        # 소스 대응: 기준 빌드 폴더에서 --trace --with-local-artifacts 로 대상 호출이 이름으로 풀리는가(immutable 패치 코드 포함)
        if build_dir and os.path.isdir(build_dir):
            rc_t, out_t, _ = C.run(base + ["--trace", "--with-local-artifacts"], cwd=build_dir, timeout=900)
            first = next((l for l in out_t.splitlines() if "::" in l or tx["to"][2:].lower() in l.lower()), "")
            res["trace_decoded"] = "::" in first and tx["to"][2:].lower() not in first.lower().split("::")[0]
            res["trace_head"] = first.strip()[:200]
    return res


# ------------------------------------------------------------------ W3b (Hardhat 3 EDR)

# transactionGasCap: false — Hardhat 3.21.1 의 기본 hardfork(Osaka)는 EIP-7825 tx 가스 상한(2^24 = 16,777,216)을 걸고, 기준 실행의
# tx 가스(30,000,000)를 받지 않는다. 기준 실행의 anvil 1.9.0 은 hardfork Bpo1(Osaka 와 EVM 같음, blob 값만 다름)이지만 이 검사를 기본으로
# 끈다(--enable-tx-gas-limit 를 줘야 켬). 같은 tx 가스를 넣으려면 Hardhat 쪽도 끈다(B-2026-12-13-113). 준비 동작으로 센다(TOOL_ENV_ACTIONS).
HH_CONFIG = """import {{ defineConfig }} from "hardhat/config";
export default defineConfig({{
  networks: {{ sim: {{ type: "edr-simulated", chainType: "l1", chainId: {chain}, initialBaseFeePerGas: 0,
    allowUnlimitedContractSize: true, blockGasLimit: {gaslimit}, transactionGasCap: false, initialDate: "{initial_date}" }} }},
}});
"""

HH_SCRIPT = """// 생성물 (harness/inject_v2.py W3b) — 주입 계획을 hardhat_* RPC 로 넣고 다시 읽은 뒤 사칭 tx 로 호출한다.
// 실행 환경: tx 가 들어갈 블록의 번호(hardhat_mine)·시각(evm_setNextBlockTimestamp)·coinbase(hardhat_setCoinbase)·
// prevrandao(hardhat_setPrevRandao)·base fee(hardhat_setNextBlockBaseFeePerGas)를 맞춘다. gasPrice = base fee 이고, 선불 가스비
// (gas × base fee)만큼 sender 잔고를 더 줘 실행 중 sender 잔고가 계획 값과 같게 한다. 다시 읽기는 그 블록의 필드·eth_chainId·tx.value.
import {{ network }} from "hardhat";
import fs from "node:fs";
const {{ provider }} = await network.create();
const P = JSON.parse(fs.readFileSync("plan_w3b.json", "utf8"));
const rq = (method, params) => provider.request({{ method, params }});
const hx = (v) => "0x" + BigInt(v).toString(16);
const R = {{ readback: {{}}, fails: {{}} }};
const tryRq = async (key, method, params) => {{
  try {{ await rq(method, params); }} catch (e) {{ R.fails[JSON.stringify(key)] = "W3b " + method + ": " + String(e.message).slice(0, 200); }}
}};
for (const a of P.accounts) {{
  if (a.code) {{ await rq("hardhat_setCode", [a.addr, a.code]); if (a.nonce !== null) await rq("hardhat_setNonce", [a.addr, hx(a.nonce)]); }}
  await rq("hardhat_setBalance", [a.addr, hx(a.balance)]);
  for (const [s, v] of a.storage) await rq("hardhat_setStorageAt", [a.addr, s, "0x" + BigInt(v).toString(16).padStart(64, "0")]);
}}
for (const a of P.accounts) {{
  if (a.code) {{
    R.readback[JSON.stringify(["code", a.addr])] = (await rq("eth_getCode", [a.addr, "latest"])).toLowerCase();
    if (a.nonce !== null) R.readback[JSON.stringify(["nonce", a.addr])] = BigInt(await rq("eth_getTransactionCount", [a.addr, "latest"])).toString();
  }}
  R.readback[JSON.stringify(["balance", a.addr])] = BigInt(await rq("eth_getBalance", [a.addr, "latest"])).toString();
  for (const [s] of a.storage) R.readback[JSON.stringify(["storage", a.addr, s])] = BigInt(await rq("eth_getStorageAt", [a.addr, s, "latest"])).toString();
}}
const E = P.env;
const cur = Number(BigInt(await rq("eth_blockNumber", [])));
const k = Number(BigInt(E["block.number"])) - 1 - cur;
if (k < 0) R.fails[JSON.stringify(["env", "block.number"])] = "W3b: current block " + cur + " >= target";
else if (k > 0) await tryRq(["env", "block.number"], "hardhat_mine", [hx(k), "0x1"]);
await tryRq(["env", "block.timestamp"], "evm_setNextBlockTimestamp", [hx(E["block.timestamp"])]);
await tryRq(["env", "block.coinbase"], "hardhat_setCoinbase", ["0x" + BigInt(E["block.coinbase"]).toString(16).padStart(40, "0")]);
await tryRq(["env", "block.prevrandao"], "hardhat_setPrevRandao", ["0x" + BigInt(E["block.prevrandao"]).toString(16).padStart(64, "0")]);
await tryRq(["env", "block.basefee"], "hardhat_setNextBlockBaseFeePerGas", [hx(E["block.basefee"])]);
const fee = BigInt(P.tx.gas) * BigInt(E["block.basefee"]);
await rq("hardhat_setBalance", [P.tx.from, hx(BigInt(P.sender_balance) + fee)]);
await rq("hardhat_impersonateAccount", [P.tx.from]);
let txh = null;
try {{
  txh = await rq("eth_sendTransaction", [{{ from: P.tx.from, to: P.tx.to, data: P.tx.data, value: P.tx.value,
    gas: P.tx.gas, gasPrice: hx(E["block.basefee"]) }}]);
}} catch (e) {{ R.send_error = String(e.message).slice(0, 400); }}
if (txh === null) {{
  // 실패한 tx 는 오류로 돌아오지만 자동 채굴로 블록에 들어간다 — 최신 블록의 마지막 tx 를 쓴다
  const b = await rq("eth_getBlockByNumber", ["latest", true]);
  if (b && b.transactions.length && b.transactions[b.transactions.length - 1].from.toLowerCase() === P.tx.from.toLowerCase())
    txh = b.transactions[b.transactions.length - 1].hash;
}}
if (txh !== null) {{
  const rc = await rq("eth_getTransactionReceipt", [txh]);
  const t = await rq("eth_getTransactionByHash", [txh]);
  const blk = await rq("eth_getBlockByNumber", [rc.blockNumber, false]);
  const put = (f, v) => {{ R.readback[JSON.stringify(["env", f])] = BigInt(v).toString(); }};
  put("block.number", blk.number); put("block.timestamp", blk.timestamp); put("block.coinbase", blk.miner);
  put("block.gaslimit", blk.gasLimit); put("block.basefee", blk.baseFeePerGas ?? 0); put("block.prevrandao", blk.mixHash);
  put("msg.value", t.value); put("tx.gasprice", t.gasPrice); put("tx.origin", t.from);
  const tr = await rq("debug_traceTransaction", [txh, {{ disableMemory: true, disableStack: true, disableStorage: true }}]);
  R.exit_ok = !tr.failed;
  R.return_data = "0x" + String(tr.returnValue || "").replace(/^0x/, "");
}}
R.readback[JSON.stringify(["env", "block.chainid"])] = BigInt(await rq("eth_chainId", [])).toString();
R.post = {{}};
for (const [a, s] of P.post) R.post[a + ":" + s] = BigInt(await rq("eth_getStorageAt", [a, s, "latest"])).toString();
console.log("__RESULT__" + JSON.stringify(R));
"""


def w3b(plan, d):
    os.makedirs(os.path.join(d, "scripts"), exist_ok=True)
    os.makedirs(os.path.join(d, "contracts"), exist_ok=True)
    env = plan["exec_env"]
    # 채굴할 블록(간격 1 초)이 모두 목표 시각보다 앞서게 시작 시각을 잡는다
    start = env["block.timestamp"] - env["block.number"] - 3600
    init = datetime.datetime.fromtimestamp(max(start, 0), datetime.timezone.utc).isoformat()
    with open(os.path.join(d, "hardhat.config.mjs"), "w", encoding="utf-8") as f:
        f.write(HH_CONFIG.format(chain=env["block.chainid"], gaslimit=env["block.gaslimit"], initial_date=init))
    with open(os.path.join(d, "package.json"), "w", encoding="utf-8") as f:
        f.write('{"name":"inject","private":true,"type":"module"}\n')
    tx = plan["tx"]
    p = {"accounts": [{**x, "balance": str(x["balance"]), "storage": [[s, str(v)] for s, v in sorted(x["storage"].items())]}
                      for x in _accounts(plan)],
         "env": {k: str(v) for k, v in env.items()}, "sender_balance": str(_sender_balance(plan)),
         "post": [[a, s] for a, s in _post_keys(plan)],
         "tx": {"from": tx["from"], "to": tx["to"], "data": tx["data"], "value": hex(_i(tx.get("value"))),
                "gas": hex(_i(tx.get("gas")))}}
    with open(os.path.join(d, "plan_w3b.json"), "w", encoding="utf-8") as f:
        json.dump(p, f)
    with open(os.path.join(d, "scripts", "inject.js"), "w", encoding="utf-8") as f:
        f.write(HH_SCRIPT.format())
    cli = os.path.join(C.WORK, "node_modules", "hardhat", "dist", "src", "cli.js")
    rc, out, sec = C.run(["node", cli, "run", "scripts/inject.js", "--network", "sim", "--config", "hardhat.config.mjs"],
                         cwd=d, timeout=900)
    with open(os.path.join(d, "run.log"), "w", encoding="utf-8") as f:
        f.write(out)
    m = re.search(r"__RESULT__(\{.*\})", out)
    if rc != 0 or not m:
        stage = "tool_setup"
        return {"setup_error": "W3b script failed: " + out[-600:], "setup_stage": stage, "sec": round(sec, 2)}
    r = json.loads(m.group(1))
    # 키 정규형: 스크립트는 JS JSON.stringify(공백 없음 '["code","0x.."]'), compare 는 Python json.dumps(공백 있음)로 찾는다.
    # 같은 목록이므로 한 번 풀어 Python 형식으로 다시 쓴다(B-2026-12-13-115 — 고치기 전에는 W3b 항목이 모두 no_readback 이었다).
    canon = lambda d: {json.dumps(json.loads(k)): v for k, v in d.items()}
    rb = {k: (v if isinstance(v, str) and v.startswith("0x") else int(v)) for k, v in canon(r["readback"]).items()}
    res = {"readback": rb, "injected_fail": canon(r.get("fails") or {}),
           "post": {k: int(v) for k, v in (r.get("post") or {}).items()}, "sec": round(sec, 2)}
    if "exit_ok" in r:
        res["exit_ok"], res["return_data"] = r["exit_ok"], r["return_data"]
    else:
        res["setup_error"] = "W3b: tx not sent/mined: " + str(r.get("send_error"))[:300]
        res["setup_stage"] = "invoke"
    return res
