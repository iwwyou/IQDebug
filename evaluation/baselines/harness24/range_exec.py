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
SEALED0 = SEALED                # (B-537) 기본값 — --sealed 를 주지 않으면 이것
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


def cd_layout(xrows, case, addr, idx, mode):
    """(B-2026-12-15-331, B-308 4 (3)(5)) 인자까지 정한 외부 반환 행(calldata 꼴, 값 있음, 기준점에서 수신자가 묶인 것)의 지금 칸 값으로 만든
    열쇠 → (L {(수신자, calldata): [word | None]}, keyed {호출 자리: {calldata}}, norow {호출 자리: {selector}}).
    run_case 의 _put 과 같은 규칙: 같은 열쇠의 같은 word 에 다른 값이면 cg2_value_conflict. 인자 식이 되돌리면(NoRow) 그 행은 놓지 않고 norow 에 둔다.
    range 모드에서 expr null 인자가 있으면 V.ArgObserve 가 그대로 올라간다(그 조합은 느린 길)."""
    L, keyed, norow = {}, collections.defaultdict(set), collections.defaultdict(set)
    for q in xrows:
        if q["bound"] is None:
            continue
        try:
            d = V.ext_calldata(q["x"], case, addr, idx, mode)
        except V.NoRow:
            for s in q["sites"]:
                norow[s] |= q["sels"]
            continue
        ws = L.setdefault((q["bound"], d), [])
        ws.extend([None] * (q["pos"] + 1 - len(ws)))
        if ws[q["pos"]] is not None and ws[q["pos"]] != q["v"]:
            raise V.Stage("H2_materialize", "cg2_value_conflict", {"slot": q["x"]["slot"], "receiver": q["bound"], "selector": d[:10],
                                                                   "key": "cd:" + d, "word": q["pos"]})
        ws[q["pos"]] = q["v"]
        for s in q["sites"]:
            keyed[s].add(d)
    return L, keyed, norow


def mock_writes(base_L, L, dyn):
    """(B-308 4 (3)) 기준점의 열쇠 모음 base_L 에서 이 조합의 L 로 바꾸는 대역 storage 쓰기 {(주소, slot): 값}. EnvMock 의 자리와 같다:
    keccak(calldata) 에 word 수, 그 뒤에 word. 이 조합에 없는 기준점 열쇠는 word 수 0 — EnvMock 이 selector 기본 응답으로 넘어간다."""
    out = {}
    for (a, d) in base_L:
        if (a, d) not in L:
            out[a, int(keccak(bytes.fromhex(d[2:])), 16)] = 0
    for (a, d), ws in L.items():
        if base_L.get((a, d)) == ws:
            continue
        words = V.merge_mock_words(dyn, {("cd", d): ws})[("cd", d)]
        k = int(keccak(bytes.fromhex(d[2:])), 16)
        out[a, k] = len(words)
        for i, w in enumerate(words):
            out[a, (k + 1 + i) & M256] = V.MOCK_DEFAULT_WORD if w is None else w
    return out


def bad_args(ex5, keyed, norow):
    """(B-308 4 (4)) 인자까지 정한 행이 있는 자리에서 그 selector 로 나간 호출의 calldata 가 이 조합의 열쇠 어느 것과도 다르거나,
    인자 식이 되돌리는 행의 자리에서 호출이 나갔으면 그 호출들(run_case 의 cg2_args_mismatch 와 같은 판정). ex5 = [(자리, to, selector, data)]."""
    return [x for x in ex5 if (x[0] in keyed and x[2] in {d[:10] for d in keyed[x[0]]} and x[3] not in keyed[x[0]])
            or (x[0] in norow and x[2] in norow[x[0]] and x[3] not in keyed.get(x[0], ()))]


def answer_kinds(ex5, mocks, L, selkeys, blank_sites):
    """(B-308 4 (8)) 대역이 무엇으로 답했나 — run_case 의 cg2_answers 와 같은 나눔: calldata 열쇠·selector 열쇠·이름 없는 지점의 기본 응답·기본 응답.
    (B-2026-12-15-365) 이름 없는 지점이 대역 밖으로 간 호출도 V.unmocked_kind 로 센다(주소 0·프리컴파일·실제 코드)."""
    out = collections.Counter()
    for site, to, sel, data in ex5:
        if to not in mocks:
            if site in blank_sites:              # (B-2026-12-15-365) run_case 와 같은 셈 — 이름 없는 지점이 대역 밖으로 간 호출
                out[V.unmocked_kind(to)] += 1
            continue
        out["calldata" if (to, data) in L else "selector" if sel in selkeys.get(to, ()) else "unnamed_default" if site in blank_sites else "default"] += 1
    return dict(out)


def needs_slow(r, ex5, site_calls, keys, mocks, steps):
    """빠른 길의 결과를 쓸 수 없는 까닭(없으면 None). r = analyze_trace 의 결과, ex5 = [(자리, 받는 주소, selector, calldata)] 순서대로.
    (v24) site_calls = interface 조회 자리 → 호출들, keys = 기준점에서 run_case 가 놓은 (주소, calldata) 열쇠 — 자리 호출이 그 열쇠 밖이면
    이 조합에서 새 열쇠가 필요하므로 느린 길(run_case 라운드)이다. mocks = 놓여 있는 대역 주소."""
    if r["codeless_calls"]:
        return "코드 없는 주소를 부름"
    for site, to, sel, data in ex5:
        if site in site_calls and (to, data) not in keys:
            return "자리 호출의 (주소, calldata)가 기준점 열쇠 밖"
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
        """기존 run_case 로 한 번 → (줄, 길, 하네스의 기록). 실패면 길이 None 이고 줄에 na 가 있다.
        (B-331) 기준점은 인자를 fixed 모드(expr 계산 = value 인지 견줌), 다른 조합은 range 모드(expr 로 계산, null 이면 관찰)로 만든다."""
        set_values(cells, combo)
        V.EXT_ARG_MODE = "fixed" if combo == base else "range"
        try:
            put = words()
            r = real(anvil, b, idx, cmap, case, addr, fd, sig, fabi, imm, imm_rows, srefs, layout)
        except V.Stage as s:
            return {"na": f"{s.stage}:{s.reason}"}, None, None
        finally:
            set_values(cells, base)
            V.EXT_ARG_MODE = "fixed"
        bad = [f"{k}:{v['reason']}" for k, v in r["H"].items() if not v["ok"] and k != "H4_observe"]
        m = r["materialize"]
        row, p = digest(NOW["last"], r, idx, cmap, code_of, addr, {a.lower() for a in list(m["cg2_mocks"]) + m["env_mocks_default"]}, put)
        if bad:
            row["na"] = ",".join(bad)
        if "cg2_answers" in m:
            row["cg2_answers"] = m["cg2_answers"]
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
    # (v24) interface 조회 호출과 자리 — run_case 와 같은 함수(case_v2.cg2_calls). 기준점의 열쇠는 run_case 가 놓은 그대로다.
    calls, site_calls, blank = V.cg2_calls(case, b, idx, addr)
    keys = {(a.lower(), t[3:]) for a, ts in m["cg2_mocks"].items() for t in ts if t.startswith("cd:")}
    blank_sites = {s for q in blank for s in q["sites"]}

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
        """→ (줄, 길, 느린 길로 보낼 까닭). 하네스 단계의 명시 실패는 기존 방식과 같은 줄({"na": 단계:까닭})과 길 None 이다."""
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
        mw = {}                                         # (v24) 빠른 길은 기준점의 대역 열쇠를 그대로 쓴다
        t = dict(tx, data=data)
        saved = {}
        if job["state"] == "override":
            o = {}
            if diff:
                o["stateDiff"] = {C.u256_hex(s): C.u256_hex(v) for s, v in diff.items()}
            if code != code0:
                o["code"] = code
            over = {addr: o} if o else {}
            for (a, k), v in mw.items():
                over.setdefault(a, {}).setdefault("stateDiff", {})[C.u256_hex(k)] = C.u256_hex(v)
            NOW["over"] = over or None
        else:
            for (a, k) in mw:                           # 대역 storage 는 쓰기 전 값을 읽어 두었다가 되돌린다
                saved[a, k] = C.rpc(anvil.url, "eth_getStorageAt", [a, C.u256_hex(k), "latest"])
            for (a, k), v in mw.items():
                C.rpc(anvil.url, "anvil_setStorageAt", [a, C.u256_hex(k), C.u256_hex(v)])
            for s, v in diff.items():
                C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(s), C.u256_hex(v)])
            if code != code0:
                C.rpc(anvil.url, "anvil_setCode", [addr, code])
        try:
            frames = V.call_frames(anvil, t, ov) if calls or blank else None
            tr = X.trace_call(anvil, t, ov)
        finally:
            NOW["over"] = None
            if job["state"] != "override":              # 되돌리기가 실패하면 예외가 그대로 올라가 이 함수를 버린다
                for s in diff:
                    C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(s), C.u256_hex(w0[s])])
                if code != code0:
                    C.rpc(anvil.url, "anvil_setCode", [addr, code0])
                for (a, k), v in saved.items():
                    C.rpc(anvil.url, "anvil_setStorageAt", [a, C.u256_hex(k), v if len(v) == 66 else C.u256_hex(int(v, 16))])
        r = X.analyze_trace(tr, b, idx, cmap, anvil, addr, case_slots, fd, mock_addrs=env,
                            create_inits=[f["input"] for f in frames if f["type"] in ("CREATE", "CREATE2")] if frames is not None else None)
        calls = r.pop("_calls", None)
        ex5 = [x[1:] for x in V.cg2_execs(calls, frames, idx, data=True)] if frames is not None else []
        execs = [x[:3] for x in ex5]                    # (B-308 4 (4)) 기준점과의 비교는 (자리, 받는 주소, selector) 셋으로
        if ref[0] is None:
            ref[0] = execs                              # 첫 부름은 기준점이다
        why = needs_slow(r, ex5, site_calls, keys, mocks, tr["structLogs"])
        row, p = digest(tr, r, idx, cmap, code_of, addr, mocks, w)
        if calls or blank:
            row["cg2_answers"] = V.answer_counts(ex5, site_calls, keys, mocks, blank_sites)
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
            if p is not None:                           # (B-331) 하네스 단계의 명시 실패 줄은 길이 없다(기존 방식과 같음)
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
        if mine.get("cg2_answers") != row.get("cg2_answers"):     # (B-331, B-308 4 (8)) 대역의 응답 나눔도 같아야 한다
            d.append("cg2_answers")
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
                 "n_check": len(check), "cast_calldata": at is None, "n_external_rows": len(calls), "n_calldata_rows": sum(1 for c in calls.values() if c["data"]), "seconds": {k: round(v, 4) for k, v in T.items()}},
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


def exec_files(a, ch):
    """(B-537) 묶음 ch 의 기준 실행 파일 목록. 기본값이면 예전과 같은 하나(EXEC/full_v1_<ch>.jsonl)."""
    out = [os.path.join(EXEC, f"{a.exec_prefix}{ch}.jsonl")]
    if a.one_prefix and os.path.exists(os.path.join(EXEC, f"{a.one_prefix}{ch}.jsonl")):
        out.append(os.path.join(EXEC, f"{a.one_prefix}{ch}.jsonl"))
    return out


def set_paths(a):
    """(baseline B-2026-12-15-537, 검증 회신 21:58) --sealed 로 대상·결과 폴더를 바꾼다. 기본값이면 예전 상수 그대로(앞 판 재현 불변).
    --out 기본은 <SEALED>/full. 대상 고르기(targets)는 v22 경로(full/cases·post_full)를 읽으므로 기본 SEALED 에서만 — v25 는 make_targets25.py."""
    global SEALED, TARGETS
    SEALED = os.path.abspath(a.sealed)
    TARGETS = os.path.join(SEALED, "targets.json")
    if a.out is None:
        a.out = os.path.join(SEALED, "full")
    if a.mode == "targets" and SEALED != os.path.abspath(SEALED0):
        sys.exit("targets 는 기본 SEALED 에서만 — v25 대상은 runlogs/B-2026-12-15-536/make_targets25.py")
    return a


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
        # (baseline B-2026-12-15-537) 기준 실행 저장값의 이름 = --exec-prefix(기본 full_v1_) + 묶음 · --one-prefix 가 있으면 따로 만든 함수의 실행도
        #   (v25: full_v25_ · full_v25_one_ — 묶음 실행의 no_case 행은 case_id 가 없어 want 에 걸리지 않는다)
        for fp in exec_files(a, ch):
            for l in open(fp, encoding="utf-8"):
                r = json.loads(l)
                if r["case_id"] in want:
                    if r["case_id"] in stored:                  # -O 로 빠지지 않게 raise
                        sys.exit("같은 케이스의 기준 실행이 두 파일에 있다")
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
def selftest_expr(check):
    """(B-2026-12-15-331, B-308 4 (9)) 인자 식 계산기·calldata 열쇠·관찰·응답 나눔. anvil 없이(인코딩만 cast abi-encode)."""
    T = "0x" + "11" * 20
    case = {"addresses": {"a1": {"hex": "0x" + "00" * 19 + "a1", "id": 0xa1}, "self": {"hex": "deployed", "id": 1}},
            "state": [{"slot": "s", "value": 5, "storage": {"type": "uint8"}}, {"slot": "neg", "value": -128, "storage": {"type": "int8"}},
                      {"slot": "own", "value": "a1", "storage": {"type": "address"}}, {"slot": "tok", "value": "a1", "storage": {"type": "contract IERC20"}},
                      {"slot": "h", "value": "0x11223344" + "00" * 28, "storage": {"type": "bytes32"}}, {"path": "arr", "length": 3},
                      {"slot": "dup", "value": 1, "storage": {"type": "uint256"}}],
            "params": [{"name": "x", "type": "uint256", "value": 7}, {"name": "dup", "type": "uint256", "value": 2},
                       {"name": "p", "type": "struct P", "fields": [{"path": "p.a", "slot": "p.a", "value": 3}]}],
            "externals": [{"slot": "o.f()", "value": 9, "call": {}}], "context": {"block.timestamp": 100, "msg.sender": "a1"}}
    S = lambda k: {"slot": k}
    K = lambda v, t: {"const": str(v), "type": t}
    O = lambda op, l, r, t, u=False: {"op": op, "l": l, "r": r, "type": t, "unchecked": u}
    U = lambda op, a, t, u=False: {"un": op, "arg": a, "type": t, "unchecked": u}
    CA = lambda t, a, **k: {"cast": t, "arg": a, **k}
    ev = lambda n: V.expr_eval(n, case, T, None)[0]

    def raises(n, kind, reason=None):
        try:
            ev(n)
        except V.NoRow:
            return kind == "norow"
        except V.Stage as e:
            return kind == "stage" and (reason is None or e.reason == reason)
        return False
    check("expr: 파라미터·전역·주소 별칭·외부 반환·struct 필드·길이",
          [ev(S("x")), ev(S("block.timestamp")), ev(S("msg.sender")), ev(S("own")), ev(S("tok")), ev(S("o.f()")), ev(S("p.a")), ev({"len": "arr"})]
          == [7, 100, 0xa1, 0xa1, 0xa1, 9, 3, 3])
    check("expr: 같은 글의 칸이 둘(파라미터가 상태변수를 가림) = cg2_expr_slot_unknown", raises(S("dup"), "stage", "cg2_expr_slot_unknown"))
    check("expr: 없는 칸 = cg2_expr_slot_unknown", raises(S("nope"), "stage", "cg2_expr_slot_unknown"))
    check("expr: checked + 넘침 = 행 안 놓음, unchecked 는 감김", raises(O("+", S("s"), K(251, "uint8"), "uint8"), "norow")
          and ev(O("+", S("s"), K(251, "uint8"), "uint8", True)) == 0 and ev(O("+", S("s"), K(250, "uint8"), "uint8")) == 255)
    check("expr: 0 - 1 (uint256, checked) = 행 안 놓음", raises(O("-", K(0, "uint256"), K(1, "uint256"), "uint256"), "norow"))
    check("expr: 나눗셈은 0 쪽으로, % 는 피제수의 부호",
          [ev(O("/", K(-7, "int256"), K(2, "int256"), "int256")), ev(O("%", K(-7, "int256"), K(2, "int256"), "int256")),
           ev(O("%", K(7, "int256"), K(-2, "int256"), "int256"))] == [-3, -1, 1])
    check("expr: 0 으로 나누기는 unchecked 여도 행 안 놓음", raises(O("/", S("x"), K(0, "uint256"), "uint256", True), "norow")
          and raises(O("%", S("x"), K(0, "uint256"), "uint256"), "norow"))
    check("expr: int8.min / -1 은 checked 면 행 안 놓음, unchecked 면 -128", raises(O("/", S("neg"), K(-1, "int8"), "int8"), "norow")
          and ev(O("/", S("neg"), K(-1, "int8"), "int8", True)) == -128)
    check("expr: ** 넘침 검사(2**8 uint8), 2**7 = 128, unchecked 2**8 = 0, (-2)**7 int8 = -128",
          raises(O("**", K(2, "uint8"), K(8, "uint8"), "uint8"), "norow") and ev(O("**", K(2, "uint8"), K(7, "uint8"), "uint8")) == 128
          and ev(O("**", K(2, "uint8"), K(8, "uint8"), "uint8", True)) == 0 and ev(O("**", K(-2, "int8"), K(7, "uint8"), "int8")) == -128)
    check("expr: checked 단항 - 는 부호 있는 최솟값에서 행 안 놓음, 부호 없는 타입은 꼴 오류",
          raises(U("-", S("neg"), "int8"), "norow") and ev(U("-", K(5, "int8"), "int8")) == -5 and raises(U("-", S("x"), "uint256"), "stage", "cg2_expr_format"))
    check("expr: ~ 와 ! ", [ev(U("~", K(5, "uint8"), "uint8")), ev(U("~", K(0, "int8"), "int8")), ev(U("!", K("false", "bool"), "bool"))] == [250, -1, 1])
    check("expr: 시프트는 넘침 검사 없음, 비트 수 이상이면 0, 부호 있는 >> 는 부호 채움",
          [ev(O("<<", K(1, "uint8"), K(8, "uint256"), "uint8")), ev(O("<<", K(3, "uint8"), K(7, "uint256"), "uint8")),
           ev(O(">>", K(-8, "int8"), K(1, "uint256"), "int8")), ev(O(">>", K(-1, "int8"), K(300, "uint256"), "int8")),
           ev(O(">>", K(5, "uint8"), K(300, "uint256"), "uint8")), ev(O("<<", K(-1, "int8"), K(7, "uint256"), "int8"))] == [0, 128, -4, -1, 0, -128])
    check("expr: & | ^ (int8 는 2 의 보수)", [ev(O("&", K(-1, "int8"), K(0x0f, "int8"), "int8")), ev(O("|", K(1, "uint8"), K(2, "uint8"), "uint8")),
                                          ev(O("^", K(3, "uint8"), K(1, "uint8"), "uint8"))] == [15, 3, 2])
    div0 = O("/", S("x"), K(0, "uint256"), "uint256")
    check("expr: && · || 는 단락(오른쪽이 되돌려도 왼쪽으로 정해지면 놓음)",
          ev(O("&&", K("false", "bool"), O("==", div0, K(1, "uint256"), "bool"), "bool")) == 0
          and ev(O("||", O("<", S("x"), K(9, "uint256"), "bool"), O("==", div0, K(1, "uint256"), "bool"), "bool")) == 1
          and raises(O("&&", K("true", "bool"), O("==", div0, K(1, "uint256"), "bool"), "bool"), "norow"))
    check("expr: cond 는 고른 쪽만 계산", ev({"cond": O(">", S("x"), K(1, "uint256"), "bool"), "then": S("x"), "else": div0}) == 7)
    check("expr: 형변환은 자르거나 부호를 바꾼다(되돌리지 않음)",
          [ev(CA("uint8", K(300, "uint256"))), ev(CA("int8", K(200, "uint8"))), ev(CA("uint256", K(-1, "int8"))), ev(CA("address", K(0xa1, "uint160")))]
          == [44, -56, (1 << 256) - 1, 0xa1])
    check("expr: bytes32 → bytes4 는 앞을 남기고, bytes4 → bytes32 는 오른쪽을 0 으로",
          ev(CA("bytes4", S("h"))) == 0x11223344 and ev(CA("bytes32", K("0x11223344", "bytes4"))) == 0x11223344 << 224)
    check("expr: 타입 모르는 칸의 bytesN 형변환 = 꼴 오류(조용히 짐작하지 않음)", raises(CA("bytes4", S("o.f()")), "stage", "cg2_expr_format"))
    check("expr: address 는 uint160·bytes20 과만 — uint256 에서는 꼴 오류", raises(CA("address", K(5, "uint256")), "stage", "cg2_expr_format"))
    check("expr: 정수 → enum 은 범위 밖이면 행 안 놓음", raises(CA("uint8", K(3, "uint8"), enum_size=3), "norow")
          and ev(CA("uint8", K(2, "uint8"), enum_size=3)) == 2)
    check("expr: 타입에 맞지 않는 상수·모르는 타입 = 꼴 오류", raises(K(256, "uint8"), "stage", "cg2_expr_format") and raises(K(1, "fixed128x18"), "stage", "cg2_expr_format"))

    # ext_calldata: fixed 는 계산 = value 를 견주고 value 를 놓고, range 는 계산 값을 놓는다
    sel = "0xaabbccdd"
    xp1 = O("+", S("x"), K(1, "uint256"), "uint256")
    row = lambda args: {"slot": "o.g(x+1)", "selectors": [("g(uint256)", sel)], "args": args}
    enc = lambda *ws: sel + "".join("%064x" % (w & M256) for w in ws)
    check("calldata: fixed — expr 계산(8) = value(8) 이면 value 로", V.ext_calldata(row([{"type": "uint256", "value": 8, "expr": xp1}]), case, T, None, "fixed") == enc(8))
    try:
        V.ext_calldata(row([{"type": "uint256", "value": 9, "expr": xp1}]), case, T, None, "fixed")
        check("calldata: fixed — expr ≠ value 는 cg2_expr_value_mismatch", False)
    except V.Stage as e:
        check("calldata: fixed — expr ≠ value 는 cg2_expr_value_mismatch", e.reason == "cg2_expr_value_mismatch")
    case["params"][0]["value"] = 10
    check("calldata: range — 지금 칸 값(x=10)으로 계산한 11", V.ext_calldata(row([{"type": "uint256", "value": 8, "expr": xp1}]), case, T, None, "range") == enc(11))
    case["params"][0]["value"] = 7
    try:
        V.ext_calldata(row([{"type": "uint256", "value": 8, "expr": None}]), case, T, None, "range")
        check("calldata: range — expr null 은 관찰", False)
    except V.ArgObserve:
        check("calldata: range — expr null 은 관찰", True)
    check("calldata: fixed — expr null 은 value", V.ext_calldata(row([{"type": "uint256", "value": 8, "expr": None}]), case, T, None, "fixed") == enc(8))
    ovf = O("-", K(0, "uint256"), S("x"), "uint256")
    try:
        V.ext_calldata(row([{"type": "uint256", "value": 1, "expr": ovf}]), case, T, None, "range")
        check("calldata: range — 넘치는 인자 식은 NoRow", False)
    except V.NoRow:
        check("calldata: range — 넘치는 인자 식은 NoRow", True)
    try:
        V.ext_calldata(row([{"type": "uint256", "value": 1, "expr": ovf}]), case, T, None, "fixed")
        check("calldata: fixed — 기준점에서 식이 되돌리면 cg2_expr_value_mismatch", False)
    except V.Stage as e:
        check("calldata: fixed — 기준점에서 식이 되돌리면 cg2_expr_value_mismatch", e.reason == "cg2_expr_value_mismatch")
    ra = {"slot": "o.h(own)", "selectors": [("h(address)", "0x11112222")], "args": [{"type": "address", "value": "a1", "expr": S("own")}]}
    check("calldata: 주소 인자 — 별칭 value 와 칸 계산이 같음", V.ext_calldata(ra, case, T, None, "fixed") == "0x11112222" + "%064x" % 0xa1)

    # cd_layout·mock_writes·bad_args: 두 키가 한 조합에서 같은 calldata (값 같음·다름), 열쇠 바꾸기, 인자 맞추기
    A = "0x" + "22" * 20
    xr = lambda slot, e, v, sites={1}: {"x": {"slot": slot, "selectors": [("g(uint256)", sel)], "args": [{"type": "uint256", "value": 0, "expr": e}]},
                                       "bound": A, "sites": set(sites), "sels": {sel}, "pos": 0, "v": v}
    xr_a, xr_b = xr("o.g(x+1)", xp1, 5), xr("o.g(8)", K(8, "uint256"), 5)
    L1, keyed1, norow1 = cd_layout([xr_a, xr_b], case, T, None, "range")
    check("(5) 두 키가 같은 calldata·같은 값이면 열쇠 하나", L1 == {(A, enc(8)): [5]} and keyed1 == {1: {enc(8)}} and not norow1)
    try:
        cd_layout([xr_a, xr("o.g(8)", K(8, "uint256"), 6)], case, T, None, "range")
        check("(5) 같은 calldata 에 다른 값이면 cg2_value_conflict", False)
    except V.Stage as e:
        check("(5) 같은 calldata 에 다른 값이면 cg2_value_conflict", e.reason == "cg2_value_conflict")
    case["params"][0]["value"] = 9
    L2 = cd_layout([xr_a], case, T, None, "range")[0]
    case["params"][0]["value"] = 7
    k8, k10 = int(keccak(bytes.fromhex(enc(8)[2:])), 16), int(keccak(bytes.fromhex(enc(10)[2:])), 16)
    dyn = {sel: [None, 7]}
    check("(3) 조합의 열쇠로 바꿈: 기준점 열쇠는 word 수 0, 새 열쇠에 기본 응답을 바탕으로 한 word",
          L2 == {(A, enc(10)): [5]} and mock_writes(L1, L2, dyn) == {(A, k8): 0, (A, k10): 2, (A, k10 + 1): 5, (A, k10 + 2): 7})
    check("(3) 열쇠가 같으면 쓰지 않음", mock_writes(L1, L1, dyn) == {})
    _, _, norow3 = cd_layout([xr("o.g(0-x)", ovf, 5, {2})], case, T, None, "range")
    check("(4) 이 조합의 열쇠와 다른 calldata 로 나간 호출은 cg2_args_mismatch, 같으면 아님",
          bad_args([(1, A, sel, enc(9))], keyed1, {}) and not bad_args([(1, A, sel, enc(8))], keyed1, {}) and not bad_args([(3, A, sel, enc(9))], keyed1, {}))
    check("(1)(4) 인자 식이 되돌리는 행의 자리에서 호출이 나가면 cg2_args_mismatch", norow3 == {2: {sel}} and bad_args([(2, A, sel, enc(1))], {}, norow3))
    try:
        cd_layout([xr("o.g(?)", None, 5)], case, T, None, "range")
        check("(6) 빠른 길: expr null 인자는 관찰(느린 길로)", False)
    except V.ArgObserve:
        check("(6) 빠른 길: expr null 인자는 관찰(느린 길로)", True)

    # observe_pick: 관찰 성공·한 자리에 관찰할 행 둘(모호)·calldata 가 둘(모호)·다른 행의 열쇠를 빼고 고름
    ob = {"slot": "o.k(h(x))", "sites": {1}, "sels": {sel}, "bound": A, "observe": True, "data": None}
    ex = lambda *ds: [(i, 1, A, sel, d) for i, d in enumerate(ds)]
    check("(6) 관찰: 그 자리·selector·수신자의 calldata 하나", V.observe_pick(ob, [ob], ex(enc(4))) == enc(4) and V.observe_pick(ob, [ob], []) is None)
    for name, rows_, ex_ in (("다른 이름의 관찰할 행이 같은 자리", [ob, {**ob, "slot": "o.k(y)"}], ex(enc(4))), ("calldata 가 둘", [ob], ex(enc(4), enc(5)))):
        try:
            V.observe_pick(ob, rows_, ex_)
            check("(6) 모호: " + name, False)
        except V.Stage as e:
            check("(6) 모호: " + name, e.reason == "cg2_observe_ambiguous")
    check("(6) 다른 행이 열쇠로 가진 calldata 는 빼고 고름", V.observe_pick(ob, [ob, {**ob, "slot": "o.k(8)", "observe": False, "data": enc(8)}], ex(enc(8), enc(4))) == enc(4))
    check("(8) 응답 나눔: calldata·selector·이름 없는 지점·기본",
          answer_kinds([(1, A, sel, enc(8)), (1, A, sel, enc(9)), (2, A, "0x01020304", "0x01020304"), (3, A, "0x05060708", "0x05060708"), (4, T, sel, enc(8))],
                       {A}, L1, {A: {sel}}, {3}) == {"calldata": 1, "selector": 1, "default": 1, "unnamed_default": 1}
          and answer_kinds([(1, A, "0x01020304", "0x01020304")], {A}, {}, {A: {"0x01020304"}}, set()) == {"selector": 1})
    Z, P1 = "0x" + "00" * 20, "0x" + "00" * 19 + "01"
    check("(8) 이름 없는 지점이 대역 밖으로 간 호출: 주소 0·프리컴파일·실제 코드로 셈, 이름 없는 지점이 아니면 세지 않음(B-365)",
          answer_kinds([(3, Z, sel, enc(1)), (3, P1, sel, enc(1)), (3, T, sel, enc(1)), (3, T, sel, enc(2)), (4, Z, sel, enc(1)), (3, A, sel, enc(1))],
                       {A}, {}, {}, {3}) == {"unnamed_unmocked_zero": 1, "unnamed_unmocked_precompile": 1, "unnamed_unmocked_code": 2, "unnamed_default": 1})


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
    sc, d0 = {1: ["c"]}, "0xaa000001"
    K = {(A, d0)}
    e0, xs = [(1, A, "0xaa", d0)], s(1, "EXTCODESIZE", 1, ia)
    check("그대로면 빠른 길", needs_slow(R, e0, sc, K, {A}, [call("CALL", ia)]) is None)
    check("코드 없는 주소", needs_slow({"codeless_calls": [1]}, [], {}, set(), set(), []))
    check("(v24) 자리 호출의 주소가 열쇠 밖이면 느린 길", needs_slow(R, [(1, L, "0xaa", d0)], sc, K, {A, L}, [call("CALL", il)]))
    check("(v24) 자리 호출의 calldata 가 열쇠 밖이면 느린 길", needs_slow(R, [(1, A, "0xaa", "0xaa000002")], sc, K, {A}, [call("CALL", ia)]))
    check("(v24) 자리가 아닌 호출은 열쇠를 보지 않음", needs_slow(R, [(2, A, "0xbb", "0xbb")], sc, K, {A}, [call("CALL", ia)]) is None)
    check("자리 호출이 안 불린 것은 빠른 길", needs_slow(R, [], sc, K, {A}, []) is None)
    check("부르지 않은 대역의 코드 크기", needs_slow(R, e0, sc, K, {A}, [xs]))
    check("부른 대역의 코드 크기는 빠른 길", needs_slow(R, e0, sc, K, {A}, [xs, call("CALL", ia)]) is None)
    check("대역이 아닌 주소의 코드 크기는 빠른 길", needs_slow(R, e0, sc, K, {L}, [xs]) is None)
    check("EXTCODEHASH 는 대역이 있을 때만", needs_slow(R, e0, sc, K, {A}, [s(1, "EXTCODEHASH", 1)]) and needs_slow(R, [], {}, set(), set(), [s(1, "EXTCODEHASH", 1)]) is None)
    Z, P1 = "0x" + "00" * 20, "0x" + "00" * 19 + "01"
    check("(v24) 응답 나눔: 자리 값·그중 주소 0·비운 행의 자리·기본·대역 밖",
          V.answer_counts([(1, A, "0xaa", d0), (1, Z, "0xaa", d0), (3, A, "0xcc", "0xcc"), (2, A, "0xbb", "0xbb"), (2, P1, "0xbb", "0xbb"), (2, T, "0xbb", "0xbb")],
                          {1: ["c"]}, {(A, d0), (Z, d0)}, {A, Z}, {3})
          == {"site_value": 2, "site_zero_address": 1, "blank_default": 1, "default": 1, "unmocked_precompile": 1, "unmocked_code": 1})
    selftest_expr(check)
    check("keccak 이 cast 와 같음", all(keccak(x) == V.X_keccak(x) for x in (b"", bytes(32), bytes.fromhex("35ea6a75").ljust(32, b"\0"), bytes(range(200)))))
    check("빈 메모리를 읽음", free_memory() > 1 << 28)
    print(sum(ok), "/", len(ok))
    return all(ok)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("targets", "run", "selftest"))
    ap.add_argument("--out", default=None, help="기본 <SEALED>/full")
    ap.add_argument("--only")
    ap.add_argument("--state", choices=("override", "set"), default="override")
    # (baseline B-2026-12-15-537) v25 는 --sealed <sealed/records/range_exec25> --exec-prefix full_v25_ --one-prefix full_v25_one_ — 기본값은 예전 그대로
    ap.add_argument("--sealed", default=SEALED, help="대상(targets.json)·결과 폴더. 기본 sealed/records/range_exec")
    ap.add_argument("--exec-prefix", default="full_v1_", help="기준 실행 저장값 이름 앞(harness/results/exec/<앞><묶음>.jsonl). 기본 full_v1_")
    ap.add_argument("--one-prefix", default=None, help="따로 만든 함수의 기준 실행 이름 앞(있으면 함께 읽음). 기본 없음")
    a = set_paths(ap.parse_args())
    if a.mode == "selftest":
        sys.exit(not selftest())
    make_targets() if a.mode == "targets" else run(a)
