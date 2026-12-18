# -*- coding: utf-8 -*-
"""범위 실험의 실제 실행 (설계 baselines/RANGE_EXPERIMENT_HARNESS.md, B-2026-12-15-178·179). 엔진은 쓰지 않는다.

  range_exec.py targets                         대상 849 함수의 목록을 봉인 폴더에 만든다(저장된 기록만 읽는다)
  range_exec.py run --out DIR [--only 파일] [--state override|set]   조합을 모두 실행한다. 같은 명령으로 이어 한다
  range_exec.py selftest                        anvil 없이 도는 시험(손으로 만든 추적)
멈추기: DIR/STOP 파일을 만든다. 끝난 함수의 파일은 남고 하던 함수만 다음에 처음부터 한다.

기존 하네스(case_v2 · exec_record)는 고치지 않는다. case_v2.run_function 이 빌드·배포까지 하고 run_case 를 부르는 자리에 이 파일의
function() 을 끼운다. 함수마다: 기준점(기존 run_case) → full_v1 의 행과 대조 → 조합마다 빠른 길 → 기준점을 빠른 길로 한 번 더 →
느린 길(값만 바꾼 케이스를 기존 run_case 에)로 다시 할 조합과 대조할 조합.
빠른 길 = 바뀐 저장 word·코드·호출 데이터만 실은 추적 한 번. 기준점에서 놓은 대역 계약을 그대로 쓰므로, 그것이 맞지 않을 수 있는 조합은
needs_slow() 가 느린 길로 보낸다. 끝낸 파일에는 실패한 조합도 한 줄씩 있고 줄 수 = 조합 수다.
결과와 목록에는 엔진이 성공한 함수가 드러난다 — sealed/ 아래에만 쓰고 화면에는 수만 낸다. 화면의 시간은 어림용이며 시간 실험의 값이 아니다."""
import argparse, collections, copy, ctypes, glob, gzip, hashlib, http.client, itertools, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import case_v2 as V         # noqa: E402
import exec_record as X     # noqa: E402

SEALED = os.path.join(C.BASE, "sealed", "records", "range_exec")
TARGETS = os.path.join(SEALED, "targets.json")
EXEC = os.path.join(C.RESULTS, "exec")
M256 = (1 << 256) - 1
MIN_FREE = 2 << 30
EVERY = 20                      # 조합 몇 개마다 멈춤 파일과 빈 메모리를 보나
CHECK_MAX = 5                   # 함수마다 느린 길과 대조하는 조합의 수
CHECK_SAMPLE = 150              # 대역·immutable·나눠 쓰는 word 가 없는 함수 가운데 대조할 함수의 수
OK_END = {"STOP", "RETURN", "SELFDESTRUCT"}


class Halt(BaseException):
    """전체를 멈춘다. Exception 이 아니라 case_v2 의 실패 기록에 잡히지 않는다(anvil 은 with 가 닫는다)."""


class Bad(Exception):
    """이 함수만 실패로 남기고 다음으로 간다."""


def sha(b):
    return hashlib.sha256(b).hexdigest()[:12]


def version():
    return {n: sha(open(os.path.join(HERE, n), "rb").read()) for n in ("range_exec.py", "case_v2.py", "exec_record.py", "common.py")}


def free_memory():
    class S(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in "abcdefg"]
    s = S(n=ctypes.sizeof(S))
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
        raise Halt("빈 메모리를 읽지 못함")
    return s.b


def guard(out):
    if os.path.exists(os.path.join(out, "STOP")):
        raise Halt("STOP 파일")
    if free_memory() < MIN_FREE:
        raise Halt("빈 메모리 2 GB 미만")


def keccak(data):
    """case_v2.X_keccak 과 같은 글을 cast 를 띄우지 않고 낸다. 대역 계약마다 selector 수만큼 불려 기존 방식 한 번의 시간 대부분이 여기에 든다."""
    return "0x" + V.SP.keccak256(data).hex()


# ── RPC 끼우기 ───────────────────────────────────────────────
_rpc, _trace_call = C.rpc, X.trace_call
NOW = {"over": None, "codes": None, "last": None, "conn": None}     # 상태 덮어쓰기, 코드 캐시(상태가 안 바뀌는 동안만), 마지막 추적, 이어 쓰는 연결


KEPT = {"debug_traceCall", "anvil_setStorageAt", "anvil_setCode", "eth_getCode"}


def rpc(url, method, params):
    """C.rpc 와 같되 (1) 추적에 상태 덮어쓰기를 싣고 (2) 빠른 길 동안 같은 주소의 코드를 다시 읽지 않고 (3) 두 번 불러도 같은 것(KEPT)은 연결을 이어 쓴다.
    C.rpc 는 부를 때마다 연결을 새로 열어 하나에 12 ms 가 든다 — 대역 계약을 놓는 저장 칸 쓰기가 함수 하나에 천 번을 넘는다(B-2026-12-15-182)."""
    if method == "eth_getCode" and NOW["codes"] is not None:
        a = params[0].lower()
        if a not in NOW["codes"]:
            NOW["codes"][a] = kept(url, method, params)
        return NOW["codes"][a]
    if method not in KEPT:
        return _rpc(url, method, params)
    if NOW["over"] and method == "debug_traceCall":
        params = [params[0], params[1], {**params[2], "stateOverrides": NOW["over"]}]
    return kept(url, method, params)


def kept(url, method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    host = url.split("//")[1]
    for again in (False, True):                         # 두 번 불러도 같으므로 끊긴 연결은 한 번 다시 연다
        if NOW["conn"] is None or NOW["conn"][0] != host:
            NOW["conn"] = (host, http.client.HTTPConnection(host, timeout=60))
        try:
            NOW["conn"][1].request("POST", "/", body, {"Content-Type": "application/json"})
            d = json.loads(NOW["conn"][1].getresponse().read())
            break
        except (http.client.HTTPException, ConnectionError):
            NOW["conn"][1].close()
            NOW["conn"] = None
            if again:
                raise
        except OSError:                                 # 시간 넘김: 다시 부르지 않는다
            NOW["conn"] = None
            raise
    if "error" in d:
        raise RuntimeError(f"{method}: {d['error']}")
    return d["result"]


def trace_call(anvil, tx, overrides=None):
    NOW["last"] = None
    NOW["last"] = _trace_call(anvil, tx, overrides)
    return NOW["last"]


# ── 추적에서 더 뽑는 것 ──────────────────────────────────────
def low160(x):
    return "0x%040x" % (int(x, 16) & ((1 << 160) - 1))


def walk(logs, failed, target, map_of):
    """투영 추적 → (조건 점프 {(코드 주소, pc): [안 뛴 횟수, 뛴 횟수]}, 끝났을 때의 쓰기 {(주소, slot): 값}).
    프레임 규칙은 exec_record.analyze_trace 와 같다. 되돌려진 프레임의 쓰기는 버린다. CREATE 안의 코드는 보지 않는다."""
    fr, jumps = [[target, target, {}, None]], collections.defaultdict(lambda: [0, 0])     # [코드, storage, 쓰기, 마지막 명령]

    def close():
        f = fr.pop()
        if f[3] in OK_END and fr:
            fr[-1][2].update(f[2])
    for k, lg in enumerate(logs):
        d, op, st = lg["depth"], lg["op"], lg["stack"]
        while d < len(fr):
            close()
        if d > len(fr):
            p = logs[k - 1]
            if p["op"] in X.CALL_OPS:
                to = low160(p["stack"][-2])
                fr.append([to, fr[-1][1] if p["op"] in ("DELEGATECALL", "CALLCODE") else to, {}, None])
            else:
                fr.append([None, None, {}, None])
        f = fr[-1]
        f[3] = op
        if op == "SSTORE" and len(st) >= 2 and f[1]:
            f[2][f[1], int(st[-1], 16)] = int(st[-2], 16)
        elif op == "JUMPI" and f[0] and k + 1 < len(logs) and map_of(f[0]):
            nx = logs[k + 1]
            if nx["depth"] == d and nx["pc"] != lg["pc"]:
                jumps[f[0], lg["pc"]][0 if nx["pc"] == lg["pc"] + 1 else 1] += 1
    while len(fr) > 1:
        close()
    return dict(jumps), {} if failed or fr[0][3] not in OK_END else fr[0][2]


def prestate(r, target, words):
    """실행이 건드린 대상 slot 의 시작 값 {slot: 값}. 값은 넣은 word(없으면 0)이고, 실행이 처음 읽은 값이 그것과 다르면 넣은 값이 들어가지 않은 것이라 멈춘다."""
    out = {}
    for s in r["sloads"]:
        if s["address"] == target:
            k = int(s["slot"], 16)
            out[k] = words.get(k, 0)
            if not s["written_before"] and s["value"] is not None and int(s["value"], 16) != out[k]:
                raise Bad("넣은 저장 값과 실행이 읽은 값이 다름")
    for a, s, _ in r["sstore_seq"]:
        if a == target:
            out[int(s, 16)] = words.get(int(s, 16), 0)
    return {hex(k): hex(v) for k, v in sorted(out.items())}


def digest(tr, r, idx, cmap, code_of, target, mocks, words):
    """추적과 하네스의 분석 → (조합의 한 줄에 들 것, 길). 길 = 문장·횟수와 점프·횟수와 명령 수(값은 없다)."""
    target, cache = target.lower(), {}

    def map_of(a):
        if a not in cache:
            cache[a] = None if a in mocks else cmap.match(code_of(a))
        return cache[a]
    jumps, post = walk(tr["structLogs"], tr["failed"], target, map_of)
    js = []
    for (a, pc), n in sorted(jumps.items()):
        m = map_of(a)
        i = m["pc2i"].get(pc)
        s, l, f = m["sm"][i][:3] if i is not None and i < len(m["sm"]) else (0, 0, -1)
        js.append(["T" if a == target else a, pc, idx.b["id2path"].get(f) if f >= 0 else None, s, l, *n])
    row = {"exit": r["exit"], "sstore_seq": r["sstore_seq"], "post": [[a, hex(s), hex(v)] for (a, s), v in sorted(post.items())], "gas": tr["gas"], "n_steps": r["n_steps"],
           "pre": prestate(r, target, words)}
    if tr["gas"] >= 30_000_000 * 63 // 64:
        row["gas_cap"] = True
    return row, {"path_sig": r["path_sig"], "statements": r["statements"], "jumps": js, "opcodes": r["opcodes"], "E1": r.get("E1"), "E2": r.get("E2")}


def differs(a, pa, b, pb, jumps=True):
    """두 실행(줄, 길)이 다른 항목들. 저장된 full_v1 의 행에는 점프와 post 가 없다(jumps=False)."""
    ex = lambda r: {k: r["exit"].get(k) for k in ("kind", "panic_code", "error_string", "return_data", "revert_location", "cause")}
    st = lambda p: [(s["id"], s["visits"]) for s in p["statements"]]
    out = ["exit." + k for k, v in ex(a).items() if v != ex(b)[k]] + [k for k in ("sstore_seq",) if a[k] != b[k]]
    out += [k for k, x, y in (("statements", st(pa), st(pb)), ("path_sig", pa["path_sig"], pb["path_sig"])) if x != y]
    return out + ([k for k, x, y in (("post", a["post"], b["post"]), ("pre", a["pre"], b["pre"]), ("jumps", pa["jumps"], pb["jumps"])) if x != y] if jumps else [])


# ── 조합의 값 ────────────────────────────────────────────────
def cells_of(case):
    """범위 칸마다 (값이 든 행, immutable·저장 칸·인자, 값 목록, bounds "1" 안인 자리, 기준점의 자리). 값이 케이스의 값과 이어지지 않으면 멈춘다."""
    out = []
    for v in case["range"]["vars"]:
        s = v["slot"]
        rows = [(r, "imm" if "immutable" in r else "state") for r in case["state"] if r.get("slot") == s]
        rows += [(x, "param") for p in case["params"] for x in [p] + list(p.get("fields") or []) if s in (x.get("slot"), x.get("name"))]
        if len(rows) != 1 or rows[0][0].get("value") != v["center"] or type(rows[0][0]["value"]) is not int:
            raise Bad("범위 칸의 행이 하나가 아니거나 값이 기준점과 다름")
        (lo, hi), (l1, h1) = v["bounds"]["2"], v["bounds"]["1"]
        vals = list(range(lo, hi + 1))
        out.append({"slot": s, "row": rows[0][0], "kind": rows[0][1], "values": vals, "in1": [l1 <= x <= h1 for x in vals], "base": vals.index(v["center"])})
    return out


def set_values(cells, combo):
    for c, i in zip(cells, combo):
        c["row"]["value"] = c["values"][i]


def arg_words(cells, make):
    """인자 칸마다 호출 데이터에서 값이 놓이는 글자 자리. 칸의 가장 작은 값과 가장 큰 값으로 만들어 딱 한 word 만, 그 값으로 달라야 한다. 아니면 None
    (그 함수는 조합마다 cast 로 만든다). make() = 지금 행의 값으로 만든 호출 데이터."""
    out, base = {}, [c["base"] for c in cells]
    for k, c in enumerate(cells):
        if c["kind"] != "param":
            continue
        ds = []
        for i in (0, len(c["values"]) - 1):
            set_values(cells, base[:k] + [i] + base[k + 1:])
            ds.append(make())
        set_values(cells, base)
        a, b = ds
        at = [p for p in range(10, len(a), 64) if a[p:p + 64] != b[p:p + 64]] if len(a) == len(b) and a[:10] == b[:10] else []
        if len(at) != 1 or [int(x[at[0]:at[0] + 64], 16) for x in ds] != [c["values"][0] & M256, c["values"][-1] & M256] or at[0] in out.values():
            return None
        out[k] = at[0]
    return out


def needs_slow(r, execs, ref, rows, mocks, steps):
    """빠른 길의 결과를 쓸 수 없는 까닭(없으면 None). r = analyze_trace 의 결과, execs = [(자리, 받는 주소, selector)] 순서대로, ref = 기준점의 execs.
    rows = 외부 반환 행 [{sites, sels, bound, source}], mocks = 놓여 있는 대역 주소."""
    if r["codeless_calls"]:
        return "코드 없는 주소를 부름"
    if rows and execs != ref:
        if any(q["source"] != "case" for q in rows):
            return "외부 호출이 기준점과 다름(실행 중에 찾은 수신자가 있음)"
        for q in rows:
            to = {t for s, t, sel in execs if s in q["sites"] and sel in q["sels"]}
            if to and q["bound"] not in to:
                return "외부 반환 행이 묶인 주소를 부르지 않음"
    if mocks:
        called = {low160(g["stack"][-2]) for g in steps if g["op"] in X.CALL_OPS and len(g["stack"]) >= 2}
        for g in steps:
            if g["op"] in ("EXTCODEHASH", "EXTCODECOPY"):             # 추적이 이 둘의 주소를 싣지 않아 넓게 잡는다
                return g["op"] + " 를 씀"
            if g["op"] == "EXTCODESIZE" and g["stack"]:
                a = low160(g["stack"][-1])
                if a in mocks and a not in called:
                    return "부르지 않은 대역 주소의 코드 크기를 읽음"
    return None


# ── 함수 하나 ────────────────────────────────────────────────
def function(job, anvil, b, idx, cmap, case0, addr, fd, sig, fabi, imm, imm_rows, srefs, layout, real):
    t0 = time.perf_counter()
    T = {"build": t0 - job["t0"]}
    case = copy.deepcopy(case0)
    cells, tgt = cells_of(case), addr.lower()
    base = tuple(c["base"] for c in cells)
    combos = list(itertools.product(*(range(len(c["values"])) for c in cells)))
    if len(combos) != job["n"]:
        raise Bad("조합 수가 목록과 다름")
    snap = [C.rpc(anvil.url, "evm_snapshot", [])]
    code_of = lambda a: C.rpc(anvil.url, "eth_getCode", [a, "latest"])
    paths, index = [], {}

    def path_id(p):
        k = json.dumps(p, sort_keys=True, ensure_ascii=False)
        if k not in index:
            index[k] = len(paths)
            paths.append(p)
        return index[k]

    def words():
        more = V.sref_rows(case, srefs, layout)[0] if srefs else []
        return {s: w for s, w, _ in V.storage_words(case, addr, idx, more)[0]}

    def old_way(combo):
        """기존 run_case 로 한 번 → (줄, 길, 하네스의 기록). 실패면 길이 None 이고 줄에 na 가 있다."""
        set_values(cells, combo)
        try:
            put = words()
            r = real(anvil, b, idx, cmap, case, addr, fd, sig, fabi, imm, imm_rows, srefs, layout)
        except V.Stage as s:
            return {"na": f"{s.stage}:{s.reason}"}, None, None
        finally:
            set_values(cells, base)
        bad = [f"{k}:{v['reason']}" for k, v in r["H"].items() if not v["ok"] and k != "H4_observe"]
        m = r["materialize"]
        row, p = digest(NOW["last"], r, idx, cmap, code_of, addr, {a.lower() for a in list(m["cg2_mocks"]) + m["env_mocks_default"]}, put)
        if bad:
            row["na"] = ",".join(bad)
        return row, p, r

    # 1. 기준점: 기존 방식 → 저장된 기준 실행과 대조
    b_row, b_path, r0 = old_way(base)
    if "na" in b_row:
        raise Bad("기준점 실패 " + b_row["na"])
    if d := differs(b_row, b_path, job["stored"], job["stored"], jumps=False):
        raise Bad("기준점이 full_v1 과 다름: " + ",".join(d))
    t1 = time.perf_counter()
    T["base"] = t1 - t0
    plan, m = r0["_inject_plan"], r0["materialize"]
    tx, ov = plan["tx"], plan["block"]
    env = list(m["cg2_mocks"]) + m["env_mocks_default"]
    mocks = {a.lower() for a in env}
    found = collections.defaultdict(list)
    for q in m["cg2_runtime_resolved"]:
        found[q["slot"]].append(q["receiver"])
    rows = []
    for e in case.get("externals") or []:
        call = e.get("call") or {}
        text, member = V.cg2_sites(b, idx, call)
        ra = call.get("receiver_address")
        rows.append({"sites": text or member, "sels": {s.lower() for _, s in call.get("selectors", [])}, "source": "case" if ra else "runtime",
                     "bound": "0x%040x" % V._addr_int(ra, case, addr) if ra else found[e.get("slot")].pop(0) if found[e.get("slot")] else None})

    make = lambda: V.calldata(sig, V.param_args(case, fabi["inputs"], addr, idx, srefs)[0])
    w0, code0 = words(), code_of(addr).lower()
    case_slots = set(w0)
    at = arg_words(cells, make)
    has_imm, codes = any(c["kind"] == "imm" for c in cells), {}

    def patched():
        """immutable 범위 칸의 지금 값을 박은 코드(case_v2.patch_immutables 와 같은 자리 고르기)."""
        k = tuple(c["row"]["value"] for c in cells if c["kind"] == "imm")
        if k not in codes:
            x = bytearray.fromhex(code0[2:])
            for c in cells:
                if c["kind"] == "imm":
                    q = c["row"]["immutable"]
                    got = [y for y in imm.get(q.get("name") or c["row"]["path"], []) if not q.get("declared_in") or y["declared_in"] == q["declared_in"]]
                    if not got:
                        raise Bad("immutable 의 자리를 못 찾음")
                    w = (V.encode_value(c["row"]["value"], c["row"].get("type", ""), 32, case, addr, idx) & M256).to_bytes(32, "big")
                    for y in got[0]["refs"]:
                        x[y["start"]:y["start"] + 32] = w
            codes[k] = "0x" + x.hex()
        return codes[k]
    if has_imm and patched() != code0:
        raise Bad("기준점의 immutable 코드를 다시 만들지 못함")
    ref = [None]

    def fast(combo):
        """→ (줄, 길, 느린 길로 보낼 까닭)."""
        set_values(cells, combo)
        try:
            w = words()
            if set(w) != case_slots:
                raise Bad("조합에 따라 쓰는 word 가 다름")
            diff = {s: v for s, v in w.items() if v != w0[s]}
            code = patched() if has_imm else code0
            if at is None:
                data = make()
            else:
                data = tx["data"]
                for k, p in at.items():
                    data = data[:p] + "%064x" % (cells[k]["values"][combo[k]] & M256) + data[p + 64:]
        finally:
            set_values(cells, base)
        t = dict(tx, data=data)
        if job["state"] == "override":
            o = {}
            if diff:
                o["stateDiff"] = {C.u256_hex(s): C.u256_hex(v) for s, v in diff.items()}
            if code != code0:
                o["code"] = code
            NOW["over"] = {addr: o} if o else None
        else:
            for s, v in diff.items():
                C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(s), C.u256_hex(v)])
            if code != code0:
                C.rpc(anvil.url, "anvil_setCode", [addr, code])
        try:
            frames = V.call_frames(anvil, t, ov) if rows else None
            tr = X.trace_call(anvil, t, ov)
        finally:
            NOW["over"] = None
            if job["state"] != "override":              # 되돌리기가 실패하면 예외가 그대로 올라가 이 함수를 버린다
                for s in diff:
                    C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(s), C.u256_hex(w0[s])])
                if code != code0:
                    C.rpc(anvil.url, "anvil_setCode", [addr, code0])
        r = X.analyze_trace(tr, b, idx, cmap, anvil, addr, case_slots, fd, mock_addrs=env,
                            create_inits=[f["input"] for f in frames if f["type"] in ("CREATE", "CREATE2")] if frames is not None else None)
        calls = r.pop("_calls", None)
        execs = [x[1:] for x in V.cg2_execs(calls, frames, idx)] if frames is not None else []
        if ref[0] is None:
            ref[0] = execs                              # 첫 부름은 기준점이다
        why = needs_slow(r, execs, ref[0], rows, mocks, tr["structLogs"])
        row, p = digest(tr, r, idx, cmap, code_of, addr, mocks, w)
        read = [u["name"] for u in V.unprovided_immutables(imm, m["immutables"], r.pop("_target_push32_pcs", [])) if u["read"]]
        if not r["n_steps"]:
            row["na"] = "H3_execute:no_steps"
        elif read:
            row["na"] = "H3_execute:immutable_unprovided_read"
        elif V.unimplemented_reached(b, r["statements"]):
            row["na"] = "H3_execute:unimplemented_reached"
        return row, p, why

    # 2. 빠른 길
    NOW["codes"] = {}
    try:
        f_row, f_path, why = fast(base)
        if why or "na" in f_row:
            raise Bad("기준점을 빠른 길로 못 함: " + (why or f_row["na"]))
        if d := differs(b_row, b_path, f_row, f_path):
            raise Bad("기준점의 빠른 길이 기존 방식과 다름: " + ",".join(d))
        done, slow, first = {}, {}, {}
        t2 = time.perf_counter()
        T["prep"] = t2 - t1
        for i, combo in enumerate(combos):
            if i % EVERY == 0:
                guard(job["out"])
            try:
                row, p, why = fast(combo)
            except V.Stage as s:
                why = f"{s.stage}:{s.reason}"
            if why:
                slow[combo] = why
                continue
            row["path"] = path_id(p)
            first.setdefault(row["path"], combo)
            done[combo] = row
        row, p, _ = fast(base)
        if d := differs(f_row, f_path, row, p):
            raise Bad("마지막에 다시 한 기준점이 처음과 다름: " + ",".join(d))
        T["fast"] = time.perf_counter() - t2
    finally:
        NOW["codes"] = None

    # 3. 느린 길: 다시 할 조합, 그리고 대조할 조합
    def old_fresh(combo):
        guard(job["out"])
        C.rpc(anvil.url, "evm_revert", [snap[0]])
        snap[0] = C.rpc(anvil.url, "evm_snapshot", [])
        return old_way(combo)
    t3 = time.perf_counter()
    for combo, why in slow.items():
        row, p, _ = old_fresh(combo)
        row["slow"] = why
        if p is not None:
            row["path"] = path_id(p)
        done[combo] = row
    t4 = time.perf_counter()
    T["slow"] = t4 - t3
    check = []
    if job["check"]:
        for combo in [combos[0], combos[-1], *first.values()]:
            if combo not in check and combo not in slow and combo != base and len(check) < CHECK_MAX:
                check.append(combo)
    for combo in check:
        row, p, _ = old_fresh(combo)
        mine = done[combo]
        d = ["na"] if row.get("na") != mine.get("na") else [] if p is None else differs(mine, paths[mine["path"]], row, p)
        if d:
            with open(os.path.join(job["out"], "MISMATCH_" + job["name"] + ".json"), "w", encoding="utf-8") as z:
                json.dump({"case_id": case["case_id"], "combo": combo, "differs": d, "fast": mine, "fast_path": paths[mine["path"]], "slow": row, "slow_path": p}, z, ensure_ascii=False, indent=1)
            raise Halt("빠른 길과 느린 길이 다름: " + ",".join(d))
    T["check"] = time.perf_counter() - t4
    if len(done) != len(combos):
        raise Bad("조합 수와 줄 수가 다름")
    job["result"] = {
        "head": {"case_id": case["case_id"], "case_sha": job["case_sha"], "version": job["version"], "anvil": job["anvil"], "state": job["state"], "target": tgt, "base": list(base),
                 "cells": [{"slot": c["slot"], "kind": c["kind"], "values": c["values"], "in1": c["in1"]} for c in cells], "n": len(combos), "n_slow": len(slow),
                 "n_check": len(check), "cast_calldata": at is None, "n_external_rows": len(rows), "seconds": {k: round(v, 4) for k, v in T.items()}},
        "paths": paths, "rows": [{"i": list(k), "in1": all(c["in1"][i] for c, i in zip(cells, k)), **done[k]} for k in combos]}
    return r0


# ── 전체 ─────────────────────────────────────────────────────
def make_targets():
    """대상과 대조할 함수를 정한다. 조건: full · 범위 칸 있음 · 첫 실험에서 견줄 수 있었음 · 입력이 같음 · 값 5 개짜리 조합 1,000 안."""
    same = {}
    for l in open(os.path.join(C.BASE, "sealed", "records", "post_full", "values_copy", "rows.jsonl"), encoding="utf-8"):
        r = json.loads(l)
        same[r["case_id"]] = not r["skip"] and not r["input_diff"]
    out = []
    for f in sorted(glob.glob(os.path.join(C.BASE, "full", "cases", "c*", "*", "*__B0.json"))):
        body = open(f, "rb").read()
        c = json.loads(body)
        vs, n = c["range"]["vars"], 1
        for v in vs:
            n *= v["bounds"]["2"][1] - v["bounds"]["2"][0] + 1
        if not vs or n > 1000 or c["completeness"] != "full" or not same.get(c["case_id"]):
            continue
        rs = {v["slot"] for v in vs}
        hard = bool(c["externals"]) or any(s.get("slot") in rs and ("immutable" in s or (s.get("storage") or {}).get("bytes", 32) < 32) for s in c["state"])
        rel = os.path.relpath(f, C.BASE).replace(os.sep, "/")
        out.append({"case_id": c["case_id"], "file": rel, "chunk": rel.split("/")[2], "case_sha": sha(body), "n": n, "k": len(vs), "check": hard, "hard": hard})
    easy = [t for t in out if not t["hard"]]
    for i in range(CHECK_SAMPLE):
        easy[i * len(easy) // CHECK_SAMPLE]["check"] = True
    os.makedirs(SEALED, exist_ok=True)
    with open(TARGETS, "w", encoding="utf-8") as z:
        json.dump(out, z, ensure_ascii=False, indent=0)
    print("함수", len(out), "조합", sum(t["n"] for t in out), "| 늘 대조", sum(t["hard"] for t in out), "뽑아 대조", sum(t["check"] and not t["hard"] for t in out))


def head_of(fp):
    with gzip.open(fp, "rt", encoding="utf-8") as z:
        return json.loads(z.readline())


def run(a):
    out = os.path.abspath(a.out)
    if os.path.commonpath([out, SEALED]) != SEALED:
        sys.exit("결과에는 성공한 함수의 목록이 든다 — sealed/records/range_exec/ 아래에만 쓴다")
    os.makedirs(out, exist_ok=True)
    ts = json.load(open(TARGETS, encoding="utf-8"))
    if a.only:
        only = {l.strip() for l in open(a.only, encoding="utf-8") if l.strip()}
        ts = [t for t in ts if t["case_id"] in only]
        if len(ts) != len(only):
            sys.exit("--only 에 대상이 아닌 함수가 있다")
    ver, anvil = version(), C.run([C.ANVIL, "--version"])[1].strip().splitlines()[0]
    stored, want = {}, {t["case_id"] for t in ts}
    for ch in sorted({t["chunk"] for t in ts}):
        for l in open(os.path.join(EXEC, f"full_v1_{ch}.jsonl"), encoding="utf-8"):
            r = json.loads(l)
            if r["case_id"] in want:
                stored[r["case_id"]] = {k: r[k] for k in ("exit", "sstore_seq", "statements", "path_sig")}
    V.PERTURB_ENABLED = False
    C.WORK = os.path.join(C.WORK, "_r")                 # full_v1 의 빌드 폴더를 건드리지 않는다
    real = V.run_case
    C.rpc, X.trace_call, V.X_keccak, slow_keccak = rpc, trace_call, keccak, V.X_keccak
    n, t_all = collections.Counter(), time.perf_counter()
    try:
        for i, t in enumerate(ts):
            name = hashlib.sha1(t["case_id"].encode()).hexdigest()[:16]
            fp = os.path.join(out, name + ".jsonl.gz")
            with open(os.path.join(C.BASE, t["file"]), "rb") as z:
                body = z.read()
            if sha(body) != t["case_sha"]:
                raise Halt("케이스 파일이 목록의 것이 아님")
            if os.path.exists(fp):
                h = head_of(fp)
                if (h["version"], h["case_sha"], h["anvil"], h["state"]) != (ver, t["case_sha"], anvil, a.state):
                    raise Halt("있는 결과의 판이 지금 것이 아님 — 새 폴더를 쓴다")
                n["있음"] += 1
                continue
            guard(out)
            job = {"t0": time.perf_counter(), "stored": stored[t["case_id"]], "n": t["n"], "check": t["check"], "case_sha": t["case_sha"], "version": ver, "anvil": anvil,
                   "state": a.state, "out": out, "name": name, "result": None}
            V.run_case = lambda *x, job=job: function(job, *x, real)
            rec = V.run_function(os.path.basename(os.path.dirname(t["file"])), [json.loads(body)], "k")[0]
            NOW.update(over=None, codes=None, last=None, conn=None)
            if job["result"] is None:
                why = [f"{k}:{v['reason']} {v.get('detail') or ''}" for k, v in rec["H"].items() if not v["ok"]]
                with open(os.path.join(out, "failures.jsonl"), "a", encoding="utf-8") as z:
                    z.write(json.dumps({"case_id": t["case_id"], "why": why}, ensure_ascii=False) + "\n")
                n["실패"] += 1
                print(f"[{i + 1}/{len(ts)}] 실패", flush=True)
                continue
            q = job["result"]
            with gzip.open(fp + ".tmp", "wt", encoding="utf-8", compresslevel=6) as z:
                for x in (q["head"], q["paths"], *q["rows"]):
                    z.write(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n")
            os.replace(fp + ".tmp", fp)
            h = q["head"]
            n.update({"함수": 1, "조합": h["n"], "느린 길": h["n_slow"], "대조": h["n_check"], "na": sum("na" in r for r in q["rows"])})
            print(f"[{i + 1}/{len(ts)}] 칸 {len(h['cells'])} 조합 {h['n']} 느린 길 {h['n_slow']} 대조 {h['n_check']} 길 {len(q['paths'])} 초 {h['seconds']}", flush=True)
    except Halt as e:
        print("멈춤:", e, dict(n), flush=True)
        sys.exit(3 if "다름" in str(e) else 2)
    finally:
        V.run_case, C.rpc, X.trace_call, V.X_keccak = real, _rpc, _trace_call, slow_keccak
    print("끝", dict(n), f"{time.perf_counter() - t_all:.0f} s", flush=True)


# ── 시험 ─────────────────────────────────────────────────────
def selftest():
    ok = []
    check = lambda name, x: (ok.append(bool(x)), print("ok  " if x else "FAIL", name))
    s = lambda d, op, pc=0, *st: {"depth": d, "op": op, "pc": pc, "stack": [hex(x) for x in st]}
    T, A, L = "0x" + "11" * 20, "0x" + "22" * 20, "0x" + "33" * 20
    ia, il = int(A, 16), int(L, 16)
    yes = lambda a: a != A
    call = lambda op, to, d=1: s(d, op, 9, 0, to, 0)
    j, p = walk([s(1, "JUMPI", 5), s(1, "PUSH1", 6), s(1, "JUMPI", 5), s(1, "JUMPDEST", 40), s(1, "SSTORE", 41, 7, 1), s(1, "SSTORE", 42, 8, 1), s(1, "STOP", 43)], False, T, yes)
    check("점프: 안 뜀 1, 뜀 1", j == {(T, 5): [1, 1]})
    check("쓰기: 마지막 값", p == {(T, 1): 8})
    j, p = walk([call("CALL", ia), s(2, "SSTORE", 0, 5, 1), s(2, "JUMPI", 1), s(2, "REVERT", 2), s(1, "SSTORE", 10, 6, 2), s(1, "RETURN", 11)], False, T, yes)
    check("되돌려진 안쪽 호출의 쓰기는 버림, 대역 코드의 점프는 안 셈", p == {(T, 2): 6} and not j)
    p = walk([call("CALL", ia), s(2, "SSTORE", 0, 5, 1), s(2, "STOP", 2), s(1, "STOP", 11)], False, T, yes)[1]
    check("성공한 안쪽 호출의 쓰기는 그 주소에", p == {(A, 1): 5})
    j, p = walk([call("DELEGATECALL", il), s(2, "SSTORE", 0, 5, 1), s(2, "JUMPI", 3), s(2, "POP", 4), s(2, "RETURN", 5), s(1, "STOP", 11)], False, T, yes)
    check("DELEGATECALL 의 쓰기는 부른 쪽에, 점프는 라이브러리 코드에", p == {(T, 1): 5} and j == {(L, 3): [1, 0]})
    check("맨 위가 되돌리면 쓰기 없음", walk([s(1, "SSTORE", 1, 5, 1), s(1, "REVERT", 2)], True, T, yes)[1] == {})
    check("가스가 떨어진 안쪽 호출", walk([call("CALL", ia), s(2, "SSTORE", 0, 5, 1), s(2, "ADD", 2), s(1, "STOP", 11)], False, T, yes)[1] == {})
    p = walk([call("CALL", ia), call("DELEGATECALL", il, 2), s(3, "SSTORE", 0, 5, 1), s(3, "STOP", 1), s(2, "INVALID", 3), s(1, "STOP", 4)], False, T, yes)[1]
    check("안쪽의 안쪽은 성공했으나 안쪽이 되돌림", p == {})
    z = {"sloads": [{"address": T, "slot": "0x1", "value": "0x5", "written_before": False}, {"address": T, "slot": "0x2", "value": "0x9", "written_before": True}], "sstore_seq": [[T, "0x2", "0x9"], [A, "0x3", "0x1"]]}
    check("시작 값: 읽거나 쓴 slot", prestate(z, T, {1: 5, 2: 4, 7: 7}) == {"0x1": "0x5", "0x2": "0x4"})
    try:
        prestate(z, T, {1: 6})
        check("들어가지 않은 저장 값은 거부", False)
    except Bad:
        check("들어가지 않은 저장 값은 거부", True)
    case = {"range": {"vars": [{"slot": "a", "center": -1, "bounds": {"1": [-2, 0], "2": [-3, 1]}}, {"slot": "b", "center": 1, "bounds": {"1": [0, 2], "2": [0, 4]}}]},
            "state": [{"slot": "b", "path": "b", "value": 1}], "params": [{"name": "a", "value": -1}]}
    cs = cells_of(case)
    check("칸: 종류·기준점·안쪽", [(c["kind"], c["base"], c["in1"]) for c in cs] == [("param", 2, [False, True, True, True, False]), ("state", 1, [True, True, True, False, False])])
    set_values(cs, (0, 4))
    check("값 바꾸기", case["params"][0]["value"] == -3 and case["state"][0]["value"] == 4)
    set_values(cs, (2, 1))
    enc = lambda f: lambda: "0x12345678" + "".join("%064x" % (x & M256) for x in f())
    check("인자 자리", arg_words(cs, enc(lambda: [9, case["params"][0]["value"]])) == {0: 10 + 64} and case["params"][0]["value"] == -1)
    check("인자가 두 자리에 놓이면 못 씀", arg_words(cs, enc(lambda: [case["params"][0]["value"]] * 2)) is None)
    check("인자가 다른 값으로 놓이면 못 씀", arg_words(cs, enc(lambda: [case["params"][0]["value"] * 2])) is None)
    case["params"][0]["value"] = 7
    try:
        cells_of(case)
        check("기준점과 다른 케이스 값은 거부", False)
    except Bad:
        check("기준점과 다른 케이스 값은 거부", True)
    R = {"codeless_calls": []}
    q = [{"sites": {1}, "sels": {"0xaa"}, "bound": A, "source": "case"}]
    z = [{**q[0], "source": "runtime"}]
    e0, xs = [(1, A, "0xaa")], s(1, "EXTCODESIZE", 1, ia)
    check("그대로면 빠른 길", needs_slow(R, e0, e0, q, {A}, [call("CALL", ia)]) is None)
    check("코드 없는 주소", needs_slow({"codeless_calls": [1]}, [], [], [], set(), []))
    check("묶인 주소를 안 부름", needs_slow(R, [(1, L, "0xaa")], e0, q, {A}, []))
    check("행이 안 불린 것은 빠른 길", needs_slow(R, [], e0, q, {A}, []) is None)
    check("실행 중에 찾은 수신자는 달라지면 느린 길", needs_slow(R, [], e0, z, {A}, []))
    check("부르지 않은 대역의 코드 크기", needs_slow(R, e0, e0, q, {A}, [xs]))
    check("부른 대역의 코드 크기는 빠른 길", needs_slow(R, e0, e0, q, {A}, [xs, call("CALL", ia)]) is None)
    check("대역이 아닌 주소의 코드 크기는 빠른 길", needs_slow(R, e0, e0, q, {L}, [xs]) is None)
    check("EXTCODEHASH 는 대역이 있을 때만", needs_slow(R, e0, e0, q, {A}, [s(1, "EXTCODEHASH", 1)]) and needs_slow(R, [], [], [], set(), [s(1, "EXTCODEHASH", 1)]) is None)
    check("keccak 이 cast 와 같음", all(keccak(x) == V.X_keccak(x) for x in (b"", bytes(32), bytes.fromhex("35ea6a75").ljust(32, b"\0"), bytes(range(200)))))
    check("빈 메모리를 읽음", free_memory() > 1 << 28)
    print(sum(ok), "/", len(ok))
    return all(ok)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("targets", "run", "selftest"))
    ap.add_argument("--out", default=os.path.join(SEALED, "full"))
    ap.add_argument("--only")
    ap.add_argument("--state", choices=("override", "set"), default="override")
    a = ap.parse_args()
    if a.mode == "selftest":
        sys.exit(not selftest())
    make_targets() if a.mode == "targets" else run(a)
