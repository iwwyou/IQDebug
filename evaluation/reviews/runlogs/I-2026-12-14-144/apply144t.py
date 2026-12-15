import sys
sys.path.insert(0, r"C:/Users/isjeon/AppData/Local/Temp/claude/s/148714511552/scratchpad")
from ed104a_lib import edit
p = "temp/test_slot_audit.py"
o_doc = """  G3 Yul `.slot` 유래 포인터 = covered_by_runtime_unsupported, 일부 묶음만 옮긴 포인터도 기록, callee 안 getter 사각 고정
\"\"\""""
n_doc = """  G3 Yul `.slot` 유래 포인터 = covered_by_runtime_unsupported, 일부 묶음만 옮긴 포인터도 기록, callee 안 getter 사각 고정
- (2026-12-15, LOG_impl I-144) 포인터를 포인터(의 접근)에 묶는 꼴(I39) = 묶음을 전이적으로 옮김: 깊이 0·callee 모두 칸,
  옮길 수 없는 키면 뿌리 전체 칸(G2), 서로 닿는 순환은 예전처럼 버려짐(감사가 잡음)
\"\"\""""
o_src = """    function _cg() internal view returns (uint256) {
        return this.total();
    }
}
\"\"\""""
n_src = """    function _cg() internal view returns (uint256) {
        return this.total();
    }
    struct R {
        bool v;
        uint256 w;
    }
    struct P {
        uint256 id;
        mapping(uint256 => R) rs;
    }
    mapping(uint256 => P) pm;
    function gv(uint256 pid, uint256 u) external view returns (bool) {
        P storage p = pm[pid];
        R storage r = p.rs[u];
        return r.v;
    }
    function gvc(uint256 pid, uint256 u) external view returns (bool) {
        return _gv(pid, u);
    }
    function _gv(uint256 pid, uint256 u) internal view returns (bool) {
        P storage p = pm[pid];
        R storage r = p.rs[u];
        return r.v;
    }
    function gu(uint256 pid) external view returns (bool) {
        return _gu(pid);
    }
    function _gu(uint256 pid) internal view returns (bool) {
        uint256 c = pid;
        c += 1;
        P storage p = pm[pid];
        R storage r = p.rs[c];
        return r.v;
    }
    function cy(uint256 k) external view returns (uint256) {
        return _cy(k);
    }
    function _cy(uint256 k) internal view returns (uint256) {
        Q storage p = qm[k];
        Q storage r = p;
        p = r;
        return r.b;
    }
}
\"\"\""""
o_chk = """    print("[아직 버려지는 자리 — 감사가 잡는다]")
    a, sl = audit("alias", ["uint256"])
    d = dropped(a)
    check("alias (callee 안 r = p, p = qm[k] — 포인터를 포인터로 묶음): dropped_storage_ref 로 잡힌다, 칸 qm[k].b 없음(미해결 갈래)",
          any(r["kind"] == "dropped_storage_ref" and (r["detail"] or {}).get("name") == "r" for r in d) and "qm[k].b" not in sl, (a, sl))"""
n_chk = """    print("[포인터를 포인터로 묶음 — I39 해결, LOG_impl I-144]")
    # 2026-12-15 까지는 미해결 갈래로 dropped_storage_ref·칸 qm[k].b 없음을 기대했다. I-143 재현(Governor receipt) 뒤 묶음을 전이적으로 옮긴다.
    a, sl = audit("alias", ["uint256"])
    check("alias (callee 안 r = p, p = qm[k]): 버려짐 없음, 칸 qm[k].b",
          not dropped(a) and "qm[k].b" in sl, (a, sl))
    a, sl = audit("gv", ["uint256", "uint256"])
    check("gv (깊이 0, p = pm[pid]; r = p.rs[u] — Governor receipt 꼴): 버려짐 없음, 칸 pm[pid].rs[u].v",
          not dropped(a) and "pm[pid].rs[u].v" in sl, (a, sl))
    a, sl = audit("gvc", ["uint256", "uint256"])
    check("gvc (callee 깊이 1, 같은 꼴): 버려짐 없음, 칸 pm[pid].rs[u].v",
          not dropped(a) and "pm[pid].rs[u].v" in sl, (a, sl))
    a, sl = audit("gu", ["uint256"])
    check("gu (callee 안 r = p.rs[c], c 옮길 수 없음): 버려짐 없음, 뿌리 전체 칸 pm(G2, whole 기록), 원소 칸 없음",
          not dropped(a) and any(r["kind"] == "whole" for r in a) and "pm" in sl
          and not any(k.startswith("pm[") for k in sl), (a, sl))
    print("[아직 버려지는 자리 — 감사가 잡는다]")
    a, sl = audit("cy", ["uint256"])
    d = dropped(a)
    check("cy (callee 안 r = p; p = r — 서로 닿는 순환): r 은 예전처럼 dropped_storage_ref 로 잡힌다",
          any(r["kind"] == "dropped_storage_ref" and (r["detail"] or {}).get("name") == "r" for r in d), (a, sl))"""
edit(p, [(o_doc, n_doc), (o_src, n_src), (o_chk, n_chk)])
print("ok")
