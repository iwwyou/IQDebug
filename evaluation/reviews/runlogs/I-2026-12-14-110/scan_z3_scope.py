"""(LOG_impl I-110 — I-106 판을 복사, 묶음 규칙만 d2-b.11 (나)에 맞춤) z3 단계의 정적 범위와 결정적 상한(rlimit·호출 수·메모리)에 닿는 함수 수 — 엔진 없음, 2,653 함수, 하위 프로세스 묶음.
칸 집합·선호값이 없으므로 근사한다: 진입 이름(render 가 되는 것) 전부를 변수로 보고, 종류는 AST 타입(정수 = 타입 범위, bool, 주소 = 유한 정의역),
선호값은 생성기 기본 규칙과 같은 꼴(정수 10·20·…, bool true, 주소는 칸마다 새 별칭)로 준다. 문맥 전역·msg.sender·this 는 고정.
그 위에서 z3_ast.solve 를 그대로 돌린다. 값이 실제로 바뀌는 칸·함수 수는 생성(파일럿 cases_b10)으로 잰다 — 이 집계는 상한 결정용 근사다.
미구현 internal 호출(env_reads unimplemented_call)이 있는 함수도 함께 센다(CToken 질문).
사용: scan_z3_scope.py <fwd|rev> <묶음 번호> <묶음 크기(타깃 수)> → parts/<order>_<i>.json (행 + 이 프로세스의 최대 메모리)."""
import ctypes, ctypes.wintypes, json, sys, pathlib
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F, z3_ast as ZA, make_cases as MC


class _PMC(ctypes.Structure):
    _fields_ = [("cb", ctypes.wintypes.DWORD), ("PageFaultCount", ctypes.wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


def mem():
    """이 프로세스의 (작업 집합, 최대 작업 집합) MB — K32GetProcessMemoryInfo(인자 타입을 정해야 64 비트 핸들이 맞다)."""
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
    f = k32.K32GetProcessMemoryInfo
    f.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(_PMC), ctypes.wintypes.DWORD]
    f.restype = ctypes.wintypes.BOOL
    m = _PMC(); m.cb = ctypes.sizeof(m)
    f(k32.GetCurrentProcess(), ctypes.byref(m), m.cb)
    return m.WorkingSetSize >> 20, m.PeakWorkingSetSize >> 20


ORDER, IDX, SIZE = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
FIX = {k: v for k, v in MC.CONTEXT.items() if isinstance(v, int)}
FIX.update({"msg.sender": MC.SENDER_ID, "tx.origin": MC.SENDER_ID, "this": MC.SELF_ID})
files = list(F.selected_files())
if ORDER == "rev":
    files = files[::-1]
part = files[IDX * SIZE:(IDX + 1) * SIZE]
rows, jumps = [], []
m0 = mem()
for r in part:
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    ast = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    for f in (r["functions"][::-1] if ORDER == "rev" else r["functions"]):
        if not f["selected"]:
            continue
        before = mem()[0]
        w = AC.function_walk(ast, f["definition_id"], rel_of)
        if w is None:
            rows.append({"definition_id": f["definition_id"], "status": "no_walk"})
            continue
        fx = dict(FIX) if w.fn.get("stateMutability") != "payable" else {k: v for k, v in FIX.items() if k != "msg.value"}
        tr0 = ZA.Tr(w, lambda k: True, set(fx))
        ZA.soft_list(w, tr0)
        vars_, ni, na = {}, 0, 0
        for k, ts in sorted(tr0.types.items()):
            if k in fx or k in ZA.CTX:
                continue
            b = AC._int_bits(ts.split(" ")[0])
            if b:
                ni += 1
                vars_[k] = {"kind": "int", "signed": b[0], "bits": b[1], "pref": min(10 * ni, (1 << (b[1] - (1 if b[0] else 0))) - 1)}
            elif ts == "bool":
                vars_[k] = {"kind": "bool", "pref": True}
            elif ts.startswith("address") or ts.startswith("contract "):
                na += 1
                vars_[k] = {"kind": "addr", "pref": MC.ALIAS_HEX_BASE + na}
        rec = {"untranslated": []}
        tr = ZA.Tr(w, lambda k: k in vars_, set(fx))
        zp, forms = ZA.build(w, tr, vars_, fx, sorted({0, MC.SELF_ID, MC.SENDER_ID} | {v["pref"] for v in vars_.values() if v["kind"] == "addr"}), rec)
        # (I-110 (나)) 생성기와 같게 — 정수 mapping 키로만 쓰이는 칸은 묶지 않는다
        pinned = {k for k, ks in w.fixed_keys.items() if set(ks if isinstance(ks, list) else [ks]) - {"mapping_key"}} \
            | set(w.array_index_keys) | set(w.array_index_direct) | set(w.enum_casts)
        out, info = ZA.solve(zp, forms, vars_, pinned)
        unimpl = sorted({x["text"] for x in w.env_reads if x["code"] == "unimplemented_call"})
        rows.append({"definition_id": f["definition_id"], "status": info["status"], "reason": info.get("unknown_reason"),
                     "calls": info["calls"], "soft_total": rec["soft_total"], "soft_sat": info["soft_sat"], "unsat": len(info["unsat"]),
                     "changed_approx": len(out), "out": {k: str(v) for k, v in sorted(out.items())},
                     "arith": rec["arith"], "soft_capped": rec.get("soft_capped"),
                     "untranslated_why": sorted(y.split(":")[0] for x in rec["untranslated"] for y in x["why"]),
                     "unimplemented_call": unimpl})
        jumps.append((mem()[0] - before, f["definition_id"]))
jumps.sort(key=lambda x: -x[0])
D = pathlib.Path(__file__).with_name("parts")
D.mkdir(exist_ok=True)
end = mem()
(D / ("%s_%02d.json" % (ORDER, IDX))).write_text(json.dumps({"order": ORDER, "idx": IDX, "size": SIZE, "targets": len(part),
    "mem_mb": {"start": m0[0], "end": end[0], "peak": end[1]}, "top_ws_jumps_mb": jumps[:3], "rows": rows},
    ensure_ascii=False), encoding="utf-8")
print(ORDER, IDX, len(part), len(rows), "peak %d MB" % end[1])
