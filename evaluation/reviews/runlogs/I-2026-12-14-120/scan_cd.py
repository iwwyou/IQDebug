"""(LOG_impl I-120) d2-b.14 정적 꼴 수 — 엔진 없음, AST 걸음(ast_conds.Walk)만. 2,653 함수마다 calldata_read 빈칸 사유(27-62)가 생기는지 센다.
함께 적는 것: 대상 visibility, 같은 실행 맥락의 calldata 직접 읽기를 visibility 와 무관하게 센 수(any — 규칙이 빼는 external·public 포함, 기록용),
규칙이 넣지 않는 internal·private 대상의 calldatacopy·msg.data(other_read), AST 쪽 정적 Yul 미지원(yul_ast)·ETH 전송(value_transfers) — 이미 unsupported 일 근사. 실제 completeness 변화는 t1b·파일럿·tuning_v2 실생성으로 잰다.
사용: scan_cd.py <묶음 번호> <묶음 크기(타깃 수)> → parts/cd_<i>.json"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F

IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
files = list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]
rows = []
for r in files:
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    srcs = {rel: (root / rel).read_bytes() for rel in man["files"]}
    a = AC.Ast(u.out, srcs)
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    for f in r["functions"]:
        if not f["selected"]:
            continue
        did = f["definition_id"]
        try:
            w = AC.function_walk(a, did, rel_of)
        except Exception as e:                      # noqa: BLE001
            rows.append({"definition_id": did, "error": "%s: %s" % (type(e).__name__, str(e)[:200])})
            continue
        if w is None:
            rows.append({"definition_id": did, "no_walk": True})
            continue
        vis = w.fn.get("visibility")
        cd = sorted({e["text"] for e in w.env_reads if e["code"] == "calldata_read"})
        # visibility 와 무관한 같은 실행 맥락 읽기(기록용): 범위 판정을 잠시 참으로 두고 다시 걷는다
        anyr = []
        if not cd:
            orig = AC.Walk._calldata_scope
            AC.Walk._calldata_scope = lambda self: not self._this_ctx
            try:
                w2 = AC.function_walk(a, did, rel_of)
                anyr = sorted({e["text"] for e in w2.env_reads if e["code"] == "calldata_read"}) if w2 else []
            finally:
                AC.Walk._calldata_scope = orig
        # 규칙이 넣지 않는 읽기(기록용, internal·private 대상만): Yul calldatacopy(엔진 명시적 미지원)와 msg.data(dynamic_bytes 칸)
        other = []
        if vis in ("internal", "private"):
            orig_set, orig_walk = AC.CALLDATA_READ, AC.Walk._walk
            def _walk(self, n, *a, **k):
                if isinstance(n, dict) and n.get("nodeType") == "MemberAccess" and n.get("memberName") in ("data", "sig") \
                        and (n.get("expression") or {}).get("name") == "msg":
                    n = dict(n, memberName="sig" if n.get("memberName") == "data" else "sig_off")
                return orig_walk(self, n, *a, **k)
            AC.CALLDATA_READ, AC.Walk._walk = {"calldatacopy"}, _walk
            try:
                w3 = AC.function_walk(a, did, rel_of)
                other = sorted({e["text"].replace("msg.sig", "msg.data") for e in w3.env_reads if e["code"] == "calldata_read"}) if w3 else []
            finally:
                AC.CALLDATA_READ, AC.Walk._walk = orig_set, orig_walk
        row = {"definition_id": did, "vis": vis}
        if other:
            row["other_read"] = other
            row["yul_ast_o"] = sorted({y["kind"] for y in w.yul_ast})
        if cd:
            row["calldata_read"] = cd
        if anyr:
            row["any_read"] = anyr
        if cd or anyr:
            row["yul_ast"] = sorted({y["kind"] for y in w.yul_ast})
            row["eth"] = sorted({v["kind"] for v in w.value_transfers})
        rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("cd_%03d.json" % IDX)).write_text(json.dumps({"idx": IDX, "rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
