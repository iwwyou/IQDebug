"""입력별 구체 실행 기록 장치 (구현 세션 요청 2026-12-07, 회신 evaluation/reviews/REPLY_baseline_inputs_c0c2c3.md).

W1–W3(비용 측정용 워크플로)와 분리된 단일 실행 장치다. anvil 에 대상 계약을 배포하고, 케이스마다
evm_snapshot → storage 주입 → debug_traceCall(structLog) → evm_revert 로 독립 초기 상태에서 실행한다.
한 번의 trace 에서 다음을 낸다.

  종료 양상   normal / revert / panic(코드) + revert 위치(파일·줄·문장) + 기인(target / environment)
  실행 깊이   solc AST 문장 단위 — pc → deployed source map → 그 범위를 포함하는 가장 안쪽 문장 노드.
              IQDebug CFG 는 쓰지 않는다(27-15). 서로 다른 문장 수 / 총 방문 수, 대상 계약 안 / 밖.
  E1          대상 함수 본문에 들어갔는가 (modifier·ABI 디코딩 통과) = 본문 범위 안의 문장 방문 또는 정상 종료
  E2          본문 앞머리 검사 구간을 지났는가. 검사 구간 = 본문 맨 앞에서 검사 문장과 지역 변수 선언문만으로
              이어진 구간의 마지막 검사 문장까지. 검사 문장:
              require/assert 호출 문장, revert 문장, `if (…) revert…`(else 없음), 그리고 "검사 전용 내부 호출"
              (반환값 없는 내부 함수 호출 문장이고, 그 함수 본문이 다시 검사 문장만으로 되어 있음, 재귀 깊이 3).
              판정은 AST 구문만으로 하며 실행 결과를 보지 않는다.
  SLOAD       (storage 주소, slot, 값, 이 실행에서 먼저 쓰였는가, 케이스 칸에 있는가)
  경로 서명   (종료 양상, 방문한 문장 id 집합) 의 해시 — 반복 횟수 차이는 같은 경로로 본다.

문장 id = "<원본 소스 기준 상대경로>:<시작 바이트>:<길이>" (solc 소스 번호가 아니라 경로로 바꾼다).
빌드는 legacy 파이프라인(via-ir 끔), optimizer off, bytecode_hash none 으로 고정한다(common.write_foundry_toml).
"""
import hashlib
import json
import os
import re
import shutil

import common as C

STMT_TYPES = {
    "ExpressionStatement", "VariableDeclarationStatement", "Return", "EmitStatement", "RevertStatement",
    "IfStatement", "ForStatement", "WhileStatement", "DoWhileStatement", "Break", "Continue", "Throw",
    "InlineAssembly", "PlaceholderStatement", "TryStatement",
}
CALL_OPS = {"CALL", "STATICCALL", "DELEGATECALL", "CALLCODE"}
CREATE_OPS = {"CREATE", "CREATE2"}
PANIC_SEL, ERROR_SEL = "4e487b71", "08c379a0"


# ------------------------------------------------------------------ 빌드: AST + source map

def build(case, base):
    """base 작업 사본을 복사해 AST 를 포함해 다시 빌드한다. 반환: 빌드 정보 dict 또는 실패 사유."""
    d = C.fresh_dir(case["case_id"], "exec")
    shutil.copytree(os.path.join(base["dir"], "src"), os.path.join(d, "src"))
    C.write_foundry_toml(d, case)
    with open(os.path.join(d, "foundry.toml"), "a", encoding="utf-8") as f:
        f.write("ast = true\nbuild_info = true\nvia_ir = false\n")
    return build_dir(d)


def build_dir(d):
    """foundry.toml 이 이미 있는 디렉터리에서 빌드하고 AST·source map·build-info 를 모은다."""
    rc, out, sec = C.run([C.FORGE, "build", "--offline"], cwd=d, timeout=900)
    if rc != 0:
        return {"ok": False, "reason": "build_failed", "log": out[-2000:]}
    bi_dir = os.path.join(d, "out", "build-info")
    id2path, srcs = {}, {}
    if len(os.listdir(bi_dir)) != 1:
        # 소스 번호는 컴파일 단위마다 다르다 — 여러 단위가 섞이면 source map 해석이 틀릴 수 있어 멈춘다
        return {"ok": False, "reason": "multiple_build_info", "log": ", ".join(os.listdir(bi_dir))}
    for fn in os.listdir(bi_dir):
        with open(os.path.join(bi_dir, fn), encoding="utf-8") as f:
            bi = json.load(f)
        id2path.update({int(k): v for k, v in bi.get("source_id_to_path", {}).items()})
        # 줄 번호는 컴파일러가 실제로 받은 입력으로 센다 — forge 는 CRLF 를 LF 로 바꿔 넘기므로 디스크 파일의 바이트 위치와 다르다
        for p, ent in bi.get("input", {}).get("sources", {}).items():
            if "content" in ent:
                srcs[p] = ent["content"].encode("utf-8")
    arts, asts = {}, {}
    for root, _, files in os.walk(os.path.join(d, "out")):
        if "build-info" in root:
            continue
        for fn in files:
            if not fn.endswith(".json"):
                continue
            with open(os.path.join(root, fn), encoding="utf-8") as f:
                a = json.load(f)
            ast = a.get("ast")
            if ast:
                asts[ast["absolutePath"]] = ast
            name = fn[:-5]
            code = a.get("deployedBytecode", {}).get("object", "")
            if code and code != "0x":
                arts[(ast or {}).get("absolutePath", "?") + ":" + name] = {
                    "name": name, "code": code[2:].lower(), "srcmap": a["deployedBytecode"].get("sourceMap", ""),
                    "creation": a.get("bytecode", {}).get("object", ""), "abi": a.get("abi", []),
                    "creation_srcmap": a.get("bytecode", {}).get("sourceMap", ""),
                    "immutable_refs": a["deployedBytecode"].get("immutableReferences"),
                    "link_refs": a.get("bytecode", {}).get("linkReferences") or {},
                    "deployed_link_refs": a.get("deployedBytecode", {}).get("linkReferences") or {},
                    "storage_layout": a.get("storageLayout")}
    missing = [p for p in asts if p not in srcs]
    if missing:
        return {"ok": False, "reason": "build_info_without_source", "log": ", ".join(missing[:5])}
    return {"ok": True, "dir": d, "id2path": id2path, "arts": arts, "asts": asts, "srcs": srcs, "build_sec": sec}


def _rel(path):
    """forge 경로 'src/X.sol' → 원본 소스 디렉터리 기준 상대경로 'X.sol'."""
    return path[4:] if path.startswith("src/") else path


def line_of(b, path, start):
    return b["srcs"][path][:start].count(b"\n") + 1


# ------------------------------------------------------------------ AST 색인

def _walk(n, parent=None):
    if isinstance(n, dict):
        if "nodeType" in n:
            yield n, parent
            parent = n
        for v in n.values():
            yield from _walk(v, parent)
    elif isinstance(n, list):
        for v in n:
            yield from _walk(v, parent)


def _src(n):
    s, l, f = (int(x) for x in n["src"].split(":")[:3])
    return s, l, f


class AstIndex:
    def __init__(self, b):
        self.b = b
        self.stmts = {}       # file id → [(start, len, node)] — 문장 노드
        self.funcs = {}       # name → [FunctionDefinition]
        self.contracts = {}   # name → ContractDefinition
        self.by_id = {}
        self.modifiers = []   # (start, len, file id) — ModifierDefinition 범위
        self.fcalls = {}      # file id → [(start, len, FunctionCall)] — CG2 호출 자리(B-2026-12-14-42)
        for path, ast in b["asts"].items():
            for n, _ in _walk(ast):
                if "id" in n:                 # Yul AST 노드에는 id 가 없다
                    self.by_id[n["id"]] = n
                nt = n["nodeType"]
                if nt in STMT_TYPES:
                    s, l, f = _src(n)
                    self.stmts.setdefault(f, []).append((s, l, n))
                elif nt == "FunctionDefinition":
                    self.funcs.setdefault(n["name"], []).append(n)
                elif nt == "ModifierDefinition":
                    self.modifiers.append(_src(n))
                elif nt == "FunctionCall":
                    s, l, f = _src(n)
                    self.fcalls.setdefault(f, []).append((s, l, n))
                elif nt == "ContractDefinition":
                    self.contracts.setdefault(n["name"], n)
        self._cache = {}

    def stmt_at(self, s, l, f):
        """범위 [s, s+l) 을 포함하는 가장 안쪽 문장 노드. 없으면 None (함수·계약 전체 범위, 생성 코드)."""
        key = (s, l, f)
        if key in self._cache:
            return self._cache[key]
        best = None
        for (ss, ll, n) in self.stmts.get(f, ()):
            if ss <= s and s + l <= ss + ll and (best is None or ll < best[1]):
                best = (ss, ll, n)
        r = best[2] if best else None
        self._cache[key] = r
        return r

    def call_at(self, s, l, f):
        """(B-2026-12-14-42) 범위 [s, s+l) 을 포함하는 가장 안쪽 FunctionCall 노드. 바깥 호출식이 안쪽 호출을 덮으므로
        CALL 명령의 source map 범위로 그 호출의 자리를 정한다(if 문 id 처럼 블록 전체를 덮는 문장 단위를 쓰지 않는다)."""
        key = ("call", s, l, f)
        if key in self._cache:
            return self._cache[key]
        best = None
        for (ss, ll, n) in self.fcalls.get(f, ()):
            if ss <= s and s + l <= ss + ll and (best is None or ll < best[1]):
                best = (ss, ll, n)
        r = best[2] if best else None
        self._cache[key] = r
        return r

    def stmt_id(self, n):
        s, l, f = _src(n)
        return f"{_rel(self.b['id2path'].get(f, str(f)))}:{s}:{l}"

    def stmt_loc(self, n):
        s, l, f = _src(n)
        p = self.b["id2path"].get(f)
        return {"id": self.stmt_id(n), "file": _rel(p) if p else None,
                "line": line_of(self.b, p, s) if p in self.b["srcs"] else None, "kind": n["nodeType"]}

    # --- 대상 함수와 검사 구간

    def target_function(self, contract, fname, ptypes):
        """contract 와 그 상속 사슬에서 이름·파라미터 타입이 맞는 FunctionDefinition (가장 파생된 것)."""
        c = self.contracts.get(contract)
        if c is None:
            return None
        for cid in c.get("linearizedBaseContracts", [c["id"]]):
            cn = self.by_id.get(cid)
            if not cn:
                continue
            for n in cn.get("nodes", []):
                if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fname:
                    pt = [p["typeDescriptions"]["typeString"] for p in n["parameters"]["parameters"]]
                    if [_norm_t(t) for t in pt] == [_norm_t(t) for t in ptypes]:
                        return n
        return None

    def is_guard(self, st, depth=0):
        nt = st["nodeType"]
        if nt == "RevertStatement":
            return True
        if nt == "ExpressionStatement":
            e = st["expression"]
            if e.get("nodeType") != "FunctionCall":
                return False
            callee = e["expression"]
            if callee.get("nodeType") == "Identifier" and callee.get("name") in ("require", "assert", "revert"):
                return True
            # 검사 전용 내부 호출: 반환값 없는 내부 함수, 본문이 검사 문장만
            if depth >= 3 or callee.get("nodeType") != "Identifier":
                return False
            fd = self.by_id.get(callee.get("referencedDeclaration"))
            if not fd or fd.get("nodeType") != "FunctionDefinition" or fd.get("visibility") not in ("internal", "private"):
                return False
            if fd["returnParameters"]["parameters"] or fd.get("modifiers") or not fd.get("body"):
                return False
            sts = fd["body"]["statements"]
            return bool(sts) and all(self.is_guard(x, depth + 1) for x in sts)
        if nt == "IfStatement" and not st.get("falseBody"):
            tb = st["trueBody"]
            body = tb["statements"] if tb["nodeType"] == "Block" else [tb]
            return bool(body) and all(
                x["nodeType"] == "RevertStatement" or
                (x["nodeType"] == "ExpressionStatement" and x["expression"].get("nodeType") == "FunctionCall"
                 and x["expression"]["expression"].get("name") == "revert") for x in body)
        return False

    def guard_prefix(self, fd):
        """본문 앞에서 검사 문장과 지역 변수 선언문만으로 이어진 구간 중, 마지막 검사 문장까지의 길이.
        (`uint bal = shares[msg.sender]; require(amt <= bal);` 처럼 읽고 나서 검사하는 흔한 형태를 넣는다.)"""
        sts = (fd.get("body") or {}).get("statements") or []
        k, last = 0, 0
        while k < len(sts) and (self.is_guard(sts[k]) or sts[k]["nodeType"] == "VariableDeclarationStatement"):
            if self.is_guard(sts[k]):
                last = k + 1
            k += 1
        return sts, last


def _norm_t(t):
    return re.sub(r"\s+(storage|memory|calldata)(\s+pointer|\s+ref)?$", "", t).replace("contract ", "").strip()


# ------------------------------------------------------------------ bytecode: pc → 명령 번호, source map 풀기

def pc_to_index(code_hex):
    code = bytes.fromhex(code_hex)
    m, i, k = {}, 0, 0
    while i < len(code):
        m[i] = k
        op = code[i]
        i += 1 + (op - 0x5f if 0x60 <= op <= 0x7f else 0)
        k += 1
    return m


def decode_srcmap(sm):
    out, prev = [], ["0", "0", "-1", "-", "0"]
    for ent in sm.split(";"):
        parts = ent.split(":")
        cur = list(prev)
        for i, p in enumerate(parts[:5]):
            if p != "":
                cur[i] = p
        out.append((int(cur[0]), int(cur[1]), int(cur[2]), cur[3]))
        prev = cur
    return out


class CodeMap:
    """배포된 주소의 런타임 코드 → 산출물. immutable·라이브러리 링크 자리는 길이가 같고 바이트만 달라 근사 일치로 찾는다."""

    def __init__(self, b):
        self.b = b
        self.arts = list(b["arts"].values())
        self.prep = {}

    def match(self, code_hex):
        code_hex = code_hex[2:].lower() if code_hex.startswith("0x") else code_hex.lower()
        if code_hex in self.prep:
            return self.prep[code_hex]
        best = None
        for a in self.arts:
            if len(a["code"]) != len(code_hex):
                continue
            same = sum(1 for x, y in zip(a["code"][::2], code_hex[::2]) if x == y) / max(1, len(code_hex) // 2)
            if same >= 0.97 and (best is None or same > best[0]):
                best = (same, a)
        r = None
        if best:
            a = best[1]
            r = {"art": a, "pc2i": pc_to_index(code_hex), "sm": decode_srcmap(a["srcmap"])}
        self.prep[code_hex] = r
        return r

    def match_creation(self, init_hex):
        """(B-2026-12-14-42) CREATE 의 initcode(생성 코드 + 생성자 인자) → 생성 코드 산출물의 source map.
        생성 코드 길이만큼의 앞부분을 match 와 같은 근사 일치(짝수 자리 97 %)로 찾는다. 실행 중 수신자의 호출 자리를 정할 때만 쓴다."""
        init_hex = init_hex[2:].lower() if init_hex.startswith("0x") else init_hex.lower()
        key = ("creation", init_hex)
        if key in self.prep:
            return self.prep[key]
        best = None
        for a in self.arts:
            cc = (a.get("creation") or "").lower().removeprefix("0x")
            if not cc or len(cc) > len(init_hex) or not a.get("creation_srcmap"):
                continue
            head = init_hex[:len(cc)]
            same = sum(1 for x, y in zip(cc[::2], head[::2]) if x == y) / max(1, len(cc) // 2)
            if same >= 0.97 and (best is None or same > best[0] or (same == best[0] and len(cc) > best[2])):
                best = (same, a, len(cc))
        r = None
        if best:
            a, n = best[1], best[2]
            r = {"art": a, "pc2i": pc_to_index(init_hex[:n]), "sm": decode_srcmap(a["creation_srcmap"])}
        self.prep[key] = r
        return r


# ------------------------------------------------------------------ 배포 · 실행

class Nondeterministic(Exception):
    """설명되지 않은 비결정 상태 — 실행 전체를 멈춘다(재시도하지 않는다). 그 밖의 RPC 오류는 케이스 실패로 기록한다."""


def send_and_mine(anvil, tx):
    """트랜잭션을 보내고 evm_mine 으로 직접 채굴한 뒤 영수증을 읽는다 (anvil 은 Anvil(manual_mining=True) 로 띄운다).
    evm_mine 이 끝난 뒤에도 영수증이 없으면 설명되지 않은 상태라 멈춘다(재시도하지 않는다)."""
    h = C.rpc(anvil.url, "eth_sendTransaction", [tx])
    C.rpc(anvil.url, "evm_mine", [])
    rc = C.rpc(anvil.url, "eth_getTransactionReceipt", [h])
    if rc is None:
        raise Nondeterministic(f"no receipt after evm_mine for {h} (anvil {anvil.url}) — 원인 조사 필요")
    return h, rc


def deploy(anvil, b, art_key, ctor_hex=""):
    a = b["arts"][art_key]
    acct = C.rpc(anvil.url, "eth_accounts", [])[0]
    h, rc = send_and_mine(anvil, {"from": acct, "data": a["creation"] + ctor_hex, "gas": hex(30_000_000)})
    if rc.get("status") != "0x1" or not rc.get("contractAddress"):
        return None, f"deploy_reverted: gasUsed={rc.get('gasUsed')}"   # 생성자 revert = 결정적 실패, H2 사유로 센다
    return rc["contractAddress"], None


CTX_TARGET_BALANCE = "address(this).balance"   # 블록 값이 아니다 — case_v2 가 대상 주소 잔고로 놓는다(C7)


def block_overrides(context):
    """케이스 context → debug_traceCall blockOverrides. chainid 는 덮어쓸 수 없어 anvil 을 --chain-id 로 띄운다(Anvil(chain_id=…)).
    대상 잔고(CTX_TARGET_BALANCE)는 case_v2 가 anvil_setBalance 로 놓으므로 여기서 건너뛴다."""
    m = {"block.timestamp": "time", "block.number": "number", "block.coinbase": "coinbase",
         "block.gaslimit": "gasLimit", "block.basefee": "baseFee", "block.difficulty": "random",
         "block.prevrandao": "random"}
    # (B-2026-12-15-15, anvil 1.9.0 실측) coinbase·random 은 고정 길이 바이트(20·32)로만 받는다 — 짧은 16 진("0x1")은
    # "odd number of digits" 로 거부된다. 병합 뒤 block.difficulty 는 0x44(PREVRANDAO)를 읽으므로 random 으로 놓는다
    # (difficulty override 는 0x44 에 닿지 않는다). 두 칸이 함께 오면 같은 값이어야 한다.
    width = {"coinbase": 20, "random": 32}
    ov, unsupported = {}, []
    for k, v in (context or {}).items():
        if k in m:
            key = m[k]
            if isinstance(v, str) and not v.lower().startswith("0x"):
                val = v                                     # 16 진이 아닌 문자열은 예전대로 그대로 넘긴다(anvil 이 거부하면 그 오류가 남는다)
            else:
                iv = int(v, 16) if isinstance(v, str) else int(v)
                val = f"0x{iv:0{2 * width[key]}x}" if key in width else hex(iv)
            if key in ov and ov[key] != val:
                raise ValueError(f"block.difficulty·block.prevrandao 가 다른 값이다(둘 다 0x44): {ov[key]} / {val}")
            ov[key] = val
        elif k not in ("block.chainid", CTX_TARGET_BALANCE, "msg.value"):   # msg.value = 케이스 `value` 로 보낸다(case_v2)
            unsupported.append(k)
    return ov, unsupported


# 투영 추적기(B-3′, B-2026-12-13-88, 사용자 결정 2026-12-13 "응 제안한대로 해줘", 검증 세션 전달 — VERIFY_B-2026-12-13-86 §5).
# structLog(stack 켬)는 ve.merge 한 번에 응답 187 MB·anvil 최고 1.5 GiB·python 1.6 GiB 라 (가) 실행이 메모리 부족으로 죽었다(B-83).
# anvil JS 추적기가 analyze_trace 가 읽는 것만 넘긴다: step 마다 [pc, op 이름, depth, stack 아래→위 16 진(0x 없음)].
# stack 개수 = min(필요, 실제 길이) — SLOAD·EXTCODESIZE 1, SSTORE 2, CALL·CALLCODE·DELEGATECALL·STATICCALL 3,
# 직전 step 의 op 가 SLOAD·EXTCODESIZE 면 최소 1(읽은 값·코드 크기 = 다음 step 꼭대기, analyze_trace pending 해소).
# anvil 은 REVERT step 을 step() 이 아니라 fault() 로만 부르므로 fault() 도 같은 기록을 남긴다(B-86 탐침에서 발견).
# 코드 주소는 넘기지 않는다 — contract.getAddress() 는 DELEGATECALL 에서 문맥 주소라, analyze_trace 처럼 CALL 류 stack 으로 정한다.
# 같은 tx 에서 structLog 와 step 마다 같음을 확인: 합성 3 실행·ve.merge 6 회·가스 소진 1 회 차이 0(B-86), 그림자 100(B-88 뒤).
PROJ_TRACER = """{out: [], prev: "",
 need: {SLOAD: 1, EXTCODESIZE: 1, SSTORE: 2, CALL: 3, CALLCODE: 3, DELEGATECALL: 3, STATICCALL: 3},
 step: function(log, db) { this.rec(log); },
 fault: function(log, db) { this.rec(log); },
 rec: function(log) {
   var op = log.op.toString();
   var n = this.need.hasOwnProperty(op) ? this.need[op] : 0;
   if ((this.prev == "SLOAD" || this.prev == "EXTCODESIZE") && n < 1) n = 1;
   var len = log.stack.length();
   if (n > len) n = len;
   var st = [];
   for (var i = n - 1; i >= 0; i--) st.push(log.stack.peek(i).toString(16));
   this.out.push([log.getPC(), op, log.getDepth(), st]);
   this.prev = op;
 },
 result: function(ctx, db) {
   return {gasUsed: ctx.gasUsed, error: (ctx.error === undefined || ctx.error === null) ? null : String(ctx.error),
           output: ctx.output ? toHex(ctx.output) : "0x", steps: this.out};
 }}"""


def trace_call(anvil, tx, overrides=None):
    """같은 호출을 투영 추적기로 추적해 structLog 꼴 dict 로 돌려준다(analyze_trace·run_exec_synth 는 그대로).
    gas = gasUsed, failed = 추적기 error 가 있음, returnValue = output, structLogs = [{pc, op, depth, stack}] (stack 은 투영한 것만)."""
    opt = {"tracer": PROJ_TRACER}
    if overrides:
        opt["blockOverrides"] = overrides
    return proj_to_struct(C.rpc(anvil.url, "debug_traceCall", [tx, "latest", opt]))


def proj_to_struct(res):
    """PROJ_TRACER 결과 → structLog 꼴 dict. trace_call 과 그림자 대조(shadow_run, L1.5)가 같은 변환을 쓴다(VERIFY_B-2026-12-13-88 §4)."""
    logs = [{"pc": s[0], "op": s[1], "depth": s[2], "stack": ["0x" + x for x in s[3]]} for s in res["steps"]]
    return {"gas": res["gasUsed"], "failed": res["error"] is not None, "returnValue": res["output"], "structLogs": logs}


def trace_logs(anvil, tx, overrides=None):
    """같은 호출의 이벤트 목록 [(주소, topics, data)] — structLog 추적은 메모리를 끄므로 LOG data 를 못 본다.
    callTracer(withLog) 로 따로 받아 호출 트리 순서(앞순회)로 편다. 섭동 판정 전용."""
    opt = {"tracer": "callTracer", "tracerConfig": {"withLog": True}}
    if overrides:
        opt["blockOverrides"] = overrides
    root = C.rpc(anvil.url, "debug_traceCall", [tx, "latest", opt])
    out = []

    def walk(fr):
        logs = sorted(fr.get("logs") or [], key=lambda l: int(str(l.get("position", "0")), 0) if l.get("position") is not None else 0)
        calls = fr.get("calls") or []
        # position = 그 로그 앞에 있었던 하위 호출 수 — 하위 호출과 로그를 실행 순서로 끼워 넣는다
        li = 0
        for ci, c in enumerate(calls):
            while li < len(logs) and int(str(logs[li].get("position", "0")), 0) <= ci:
                l = logs[li]; out.append([l.get("address", "").lower(), l.get("topics") or [], l.get("data") or "0x"]); li += 1
            walk(c)
        for l in logs[li:]:
            out.append([l.get("address", "").lower(), l.get("topics") or [], l.get("data") or "0x"])
    walk(root)
    return out


def _word(x):
    return int(x, 16) if isinstance(x, str) else int(x)


def analyze_trace(tr, b, idx, cmap, anvil, target_addr, case_slots, target_fd, mock_addrs=(), create_inits=None):
    """structLog → 기록 dict. case_slots = 대상 주소의 케이스 칸 slot(int) 집합.
    mock_addrs = 하네스가 놓은 환경 코드(mock) 주소 — 그 주소로의 호출 반환값은 "환경이 정한 값" 이다.
    create_inits(B-2026-12-14-42) = 같은 호출의 CREATE·CREATE2 initcode 목록(callTracer 선행 순서). 주면 CREATE 프레임의 CALL 명령에도
    호출 자리(source map 범위)를 단다 — 문장 대응(방문·path_sig)은 예전처럼 하지 않는다. 결과의 `_calls` = CALL·CREATE 명령 목록
    (실행 순서: step·op·to·src(s, l, f) 또는 None) — case_v2 가 callTracer 와 짝지어 쓰고 기록 전에 뗀다."""
    inits = iter(create_inits) if create_inits is not None else None
    calls_rec = []
    pending_imap = None                          # 바로 앞 CREATE 명령의 initcode map — 다음 프레임에 단다
    mock_addrs = {a.lower() for a in mock_addrs}
    logs = tr.get("structLogs", [])
    code_cache = {}

    def code_of(addr):
        addr = addr.lower()
        if addr not in code_cache:
            code_cache[addr] = C.rpc(anvil.url, "eth_getCode", [addr, "latest"])
        return code_cache[addr]

    # 프레임: {code, storage, map, cur(현재 문장), istack(내부 호출 시 저장한 문장), pending_call}
    def new_frame(code_addr, storage_addr):
        return {"code": code_addr.lower(), "storage": storage_addr.lower(), "map": cmap.match(code_of(code_addr)),
                "cur": None, "istack": [], "last_call": None}

    frames = [new_frame(target_addr, target_addr)]
    visits, order = {}, []
    stmt_nodes = {}
    sloads, written, sstores = [], set(), []
    codeless_calls, reverts, env_calls = [], [], []
    pending_sload = pending_xcs = None
    # opcode 집계(B-2026-12-12-49, 사용자 결정 2026-12-12): 실행 중인 코드 주소로 나눈다 — target(대상 주소 코드),
    # mock(하네스가 놓은 mock), other(라이브러리·실제 코드가 있는 다른 주소·CREATE 중 코드). CALL·CALLCODE 는 value ≠ 0 을 따로 센다.
    tgt_l = target_addr.lower()
    opcount = {"target": {}, "mock": {}, "other": {}}
    # (B-2026-12-13-103) 대상 주소 코드에서 실행한 PUSH32 의 pc — immutable 자리(immutableReferences start − 1)를 읽었는지
    #   case_v2 가 판정한다. 다른 주소(라이브러리·mock·CREATE 중 코드)의 같은 pc 는 넣지 않는다.
    push32_tgt = set()
    for k, lg in enumerate(logs):
        depth = lg["depth"]
        # 깊이 변화: 호출 진입 / 복귀
        while depth < len(frames):
            frames.pop()
        if depth > len(frames):
            pc_prev = logs[k - 1]
            op_prev, st = pc_prev["op"], pc_prev.get("stack", [])
            if op_prev in CALL_OPS:
                to = "0x" + format(_word(st[-2]), "040x")
                storage = frames[-1]["storage"] if op_prev in ("DELEGATECALL", "CALLCODE") else to
                frames.append(new_frame(to, storage))
            else:   # CREATE — 코드 주소를 알 수 없다
                imap, pending_imap = (pending_imap if op_prev in CREATE_OPS else None), None
                frames.append({"code": None, "storage": None, "map": None, "cur": None, "istack": [], "last_call": None,
                               "imap": imap})
        fr = frames[-1]
        if pending_sload is not None and depth == pending_sload[0]:
            st = lg.get("stack", [])
            pending_sload[1]["value"] = _word(st[-1]) if st else None
            pending_sload = None
        if pending_xcs is not None and depth == pending_xcs[0]:
            st = lg.get("stack", [])
            if st and _word(st[-1]) == 0 and int(pending_xcs[1], 16) > 0x0a:   # extcodesize 검사로 본 코드 없는 주소
                codeless_calls.append({"to": pending_xcs[1], "stmt": pending_xcs[2], "via": "EXTCODESIZE", "step": k})
            pending_xcs = None
        op, pc = lg["op"], lg["pc"]
        if op == "PUSH32" and fr["code"] == tgt_l:
            push32_tgt.add(pc)
        grp = opcount["target" if fr["code"] == tgt_l else "mock" if fr["code"] in mock_addrs else "other"]
        grp[op] = grp.get(op, 0) + 1
        if op in ("CALL", "CALLCODE"):
            st0 = lg.get("stack", [])
            if len(st0) >= 3 and _word(st0[-3]) != 0:
                grp[op + "_value"] = grp.get(op + "_value", 0) + 1
        # 문장 대응
        node = None
        jtype = "-"
        isrc = None
        if op in CALL_OPS and fr.get("imap"):           # CREATE 프레임: 호출 자리만(B-2026-12-14-42)
            i = fr["imap"]["pc2i"].get(pc)
            if i is not None and i < len(fr["imap"]["sm"]) and fr["imap"]["sm"][i][2] >= 0:
                isrc = tuple(fr["imap"]["sm"][i][:3])
        if fr["map"]:
            i = fr["map"]["pc2i"].get(pc)
            if i is not None and i < len(fr["map"]["sm"]):
                s, l, f, jtype = fr["map"]["sm"][i]
                if f >= 0:
                    node = idx.stmt_at(s, l, f)
                    isrc = (s, l, f)
        if node is not None and (fr["cur"] is None or node["id"] != fr["cur"]["id"]):
            sid = idx.stmt_id(node)
            visits[sid] = visits.get(sid, 0) + 1
            if sid not in stmt_nodes:
                stmt_nodes[sid] = node
                order.append(sid)
            fr["cur"] = node
        if jtype == "i" and op == "JUMP":
            fr["istack"].append(fr["cur"])
        elif jtype == "o" and op == "JUMP" and fr["istack"]:
            fr["cur"] = fr["istack"].pop()       # 내부 호출 복귀: 호출한 문장으로 돌아가되 방문으로 세지 않는다
        st = lg.get("stack", [])
        if op == "SLOAD" and st:
            rec = {"address": fr["storage"], "slot": hex(_word(st[-1])),
                   "written_before": (fr["storage"], _word(st[-1])) in written,
                   "in_case": fr["storage"] == target_addr.lower() and _word(st[-1]) in case_slots,
                   "by_env_code": fr["code"] in mock_addrs,     # delegatecall 로 들어간 mock 코드가 읽은 것 — 칸 대조에서 뺀다
                   "stmt": idx.stmt_loc(fr["cur"]) if fr["cur"] else None, "_step": k}
            sloads.append(rec)
            pending_sload = (depth, rec)
        elif op == "SSTORE" and st:
            written.add((fr["storage"], _word(st[-1])))
            sstores.append((k, fr["storage"], _word(st[-1]), idx.stmt_id(fr["cur"]) if fr["cur"] else None,
                            _word(st[-2]) if len(st) >= 2 else None))
        elif op == "EXTCODESIZE" and st:
            pending_xcs = (depth, "0x" + format(_word(st[-1]), "040x"), idx.stmt_loc(fr["cur"]) if fr["cur"] else None)
        elif op in CALL_OPS and st:
            to = "0x" + format(_word(st[-2]), "040x")
            calls_rec.append({"step": k, "op": op, "to": to, "src": isrc})
            nxt = logs[k + 1] if k + 1 < len(logs) else None
            entered = nxt is not None and nxt["depth"] > depth
            here = idx.stmt_loc(fr["cur"]) if fr["cur"] else None
            if not entered and int(to, 16) > 0x0a and code_of(to) in ("0x", ""):
                codeless_calls.append({"to": to, "stmt": here, "via": op, "step": k})
            if to in mock_addrs:
                env_calls.append({"to": to, "op": op, "stmt": here, "step": k})
            fr["last_call"] = {"stmt": fr["cur"], "child_fail": None}
        elif op in CREATE_OPS:
            # callTracer 선행 순서와 짝짓도록 CREATE 도 _calls 에 둔다. initcode 는 명령마다 하나씩 소비한다(프레임이 안 열려도)
            ic = next(inits, None) if inits is not None else None
            pending_imap = cmap.match_creation(ic) if ic else None
            calls_rec.append({"step": k, "op": op, "to": None, "src": isrc})
        elif op in ("REVERT", "INVALID"):
            r = {"depth": depth, "stmt": fr["cur"], "frame_code": fr["code"], "step": k}
            lc = fr.get("last_call")
            # 버블링: 실패한 하위 호출과 같은 문장에서 revert 하면 기원은 하위 호출의 기원
            if lc and lc.get("child_fail") and lc["stmt"] is not None and fr["cur"] is not None                     and lc["stmt"]["id"] == fr["cur"]["id"]:
                r["origin"] = lc["child_fail"]["origin"]
            else:
                r["origin"] = r
            reverts.append(r)
            if len(frames) >= 2 and frames[-2].get("last_call"):
                frames[-2]["last_call"]["child_fail"] = r

    # 종료 양상
    failed = tr.get("failed", False)
    rv = (tr.get("returnValue") or "").lower().removeprefix("0x")
    rec = {"n_steps": len(logs), "opcodes": opcount, "_target_push32_pcs": sorted(push32_tgt)}
    if create_inits is not None:                 # 새 호출 자리 경로(case_v2 기준 실행)에서만 — 다른 호출자의 기록 꼴은 그대로
        rec["_calls"] = calls_rec
    if not failed:
        rec["exit"] = {"kind": "normal", "return_data": "0x" + rv}
    else:
        kind, code, msg = "revert", None, None
        if rv.startswith(PANIC_SEL):
            kind, code = "panic", hex(int(rv[8:72] or "0", 16))
        elif rv.startswith(ERROR_SEL) and len(rv) >= 136:
            n = int(rv[72:136], 16)
            msg = bytes.fromhex(rv[136:136 + 2 * n]).decode("utf-8", "replace")
        top = next((r for r in reversed(reverts) if r["depth"] == 1), reverts[-1] if reverts else None)
        origin = top["origin"] if top else None
        loc = idx.stmt_loc(origin["stmt"]) if origin and origin["stmt"] is not None else None
        top_id = idx.stmt_id(top["stmt"]) if top and top["stmt"] is not None else None
        # 기인 세 갈래 (REPLY_baseline_inputs_c0c2c3 §3-3, 2026-12-07 승인)
        #   environment          기원이 환경 코드(mock 주소, 또는 소스에 대응 안 되는 하위 프레임)이거나,
        #                        최상위 revert 문장에서 코드 없는 주소를 불렀다
        #   target_on_env_value  기원은 대상 코드지만 revert 전에 환경 코드 호출(반환값 = 환경이 정한 값)이 있었다 — 과대근사
        #   target               그 밖
        env = any(c["stmt"] and c["stmt"]["id"] == top_id for c in codeless_calls) or (
            origin is not None and origin["depth"] > 1 and (origin["frame_code"] in mock_addrs or origin["stmt"] is None))
        rstep = top["step"] if top else len(logs)
        env_before = [c for c in env_calls if c["step"] < rstep]
        cause = "environment" if env else ("target_on_env_value" if env_before else ("target" if loc else "unknown"))
        rec["exit"] = {"kind": kind, "panic_code": code, "error_string": msg, "return_data": "0x" + rv,
                       "revert_location": loc, "revert_at_top": idx.stmt_loc(top["stmt"]) if top and top["stmt"] else None,
                       "cause": cause,
                       "env_call_in_revert_stmt": any(c["stmt"] and loc and c["stmt"]["id"] == loc["id"] for c in env_before)}

    # 깊이
    tgt_c = None
    if target_fd is not None:
        tgt_c = target_fd.get("scope")
    cdef = idx.by_id.get(tgt_c) if tgt_c else None
    in_c = lambda n: cdef is not None and _src(n)[2] == _src(cdef)[2] and _src(cdef)[0] <= _src(n)[0] < _src(cdef)[0] + _src(cdef)[1]
    rec["depth"] = {
        "distinct": len(order), "visits": sum(visits.values()),
        "distinct_in_target_contract": sum(1 for s in order if in_c(stmt_nodes[s])),
        "distinct_outside": sum(1 for s in order if not in_c(stmt_nodes[s])),
        "modifier_distinct": sum(1 for s in order if _in_modifier(idx, stmt_nodes[s])),
    }
    rec["statements"] = [{**idx.stmt_loc(stmt_nodes[s]), "visits": visits[s]} for s in order]

    # E1 / E2
    if target_fd is None or not (target_fd.get("body") or {}).get("statements"):
        rec["E1"], rec["E2"], rec["guard_prefix_len"] = None, None, None
    else:
        # 본문 문장 중 바이트코드가 없는 것(`x;` 같은 식 문장)은 trace 에 나오지 않는다 — 그래서 "첫 문장 방문" 대신
        # "본문 범위 안의 문장을 하나라도 방문 또는 정상 종료" 로 본다 (2026-12-07, Comptroller.liquidateBorrowVerify).
        sts, kpre = idx.guard_prefix(target_fd)
        bs, bl, bf = _src(target_fd["body"])
        in_body = [_src(stmt_nodes[x]) for x in order]
        in_body = [(s0, l0) for (s0, l0, f0) in in_body if f0 == bf and bs <= s0 < bs + bl]
        normal = rec["exit"]["kind"] == "normal"
        rec["E1"] = normal or bool(in_body)
        if kpre == 0:
            rec["E2"] = rec["E1"]
        else:
            gs, gl, _ = _src(sts[kpre - 1])
            rec["E2"] = normal or any(s0 >= gs + gl for (s0, _) in in_body)
        rec["guard_prefix_len"] = kpre
        rec["guard_revert"] = (rec["exit"]["kind"] != "normal" and rec["E1"] and not rec["E2"])
    sig = json.dumps([rec["exit"]["kind"], sorted(order)])
    rec["path_sig"] = hashlib.sha1(sig.encode()).hexdigest()[:16]
    # 위치 기록(판정에는 쓰지 않는다): 이 SLOAD 뒤 같은 storage 의 첫 SSTORE 가 같은 slot·같은 문장인가.
    # 묶인 slot 의 read-modify-write 와 `x.f += v` 는 둘 다 이 꼴이라 이것만으로 "입력 아님" 을 말할 수 없다 —
    # 영향 여부는 case_v2 의 섭동 재실행이 정한다 (VERIFY_B-2026-12-11-09 §5).
    for s in sloads:
        stp = s.pop("_step")
        nxt = next(((ss, sl, sid) for (ss, a, sl, sid, _) in sstores if ss > stp and a == s["address"]), None)
        sid_here = s["stmt"]["id"] if s["stmt"] else None
        s["next_sstore"] = None if nxt is None else {
            "same_slot": hex(nxt[1]) == s["slot"], "same_stmt": nxt[2] is not None and nxt[2] == sid_here}
    rec["sloads"] = [{**s, "value": hex(s["value"]) if isinstance(s.get("value"), int) else None} for s in sloads]
    # 쓰기 순서열 (storage 주소, slot, 값) — 칸 밖 읽기 섭동 판정의 비교 대상 (VERIFY_B-2026-12-11-11 §3·§5)
    rec["sstore_seq"] = [[a, hex(sl), hex(v) if isinstance(v, int) else None] for (_, a, sl, _, v) in sstores]
    rec["sload_summary"] = {
        "n": len(sloads),
        "target_not_in_case_unwritten": sorted({s["slot"] for s in sloads if s["address"] == target_addr.lower()
                                                 and not s["in_case"] and not s["written_before"]
                                                 and not s["by_env_code"]}),
    }
    rec["codeless_calls"] = codeless_calls
    rec["env_calls"] = env_calls       # 환경이 정한 반환값을 받은 호출 (F-20 표시의 근거)
    return rec


def _in_modifier(idx, n):
    s, l, f = _src(n)
    return any(mf == f and ms <= s < ms + ml for (ms, ml, mf) in idx.modifiers)


def inject(anvil, writes):
    """storage 주입. writes = [(주소, slot int, 값 int, 이름)].
    같은 (주소, slot) 에 두 칸이 오면(C3 same_cell 등) 값이 같아야 한다 — 다르면 주입하지 않고 멈춘다(조용히 덮어쓰지 않음).
    반환: 같은 칸으로 합쳐진 기록 [{address, slot, names, value}]."""
    cells = {}
    for addr, slot, val, name in writes:
        key = (addr.lower(), int(slot))
        if key in cells and cells[key][0] != int(val):
            raise ValueError(f"same-cell conflict at {key[0]} slot {hex(key[1])}: "
                             f"{cells[key][1]}={cells[key][0]} vs {name}={val}")
        cells.setdefault(key, [int(val), []])[1].append(name)
    for (addr, slot), (val, _) in cells.items():
        C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(slot), C.u256_hex(val)])
    return [{"address": a, "slot": hex(s), "names": n, "value": v} for (a, s), (v, n) in cells.items() if len(n) > 1]
