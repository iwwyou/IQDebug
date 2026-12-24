# -*- coding: utf-8 -*-
"""(2026-12-10) 키 식 바꿔 쓰기 — 지역변수 정의 따라가기·"먼저 쓰임" 판정 (evaluation/KEY_REWRITE_DESIGN.md §1).

진입 시점 이름으로 적을 수 없는 키(지역변수)를, 그 지역변수가 한 번만 정의되고 다시 쓰이지 않으면 초기화식으로 바꿔 쓴다(구문만).
  - 타깃 지역변수: 칸 `m[c]`(requiresIndex) 에 entryKey `m[count[to]]`
  - callee 지역변수: 예전엔 칸이 없었다(mapping 전체 칸) → 동등 라벨 칸 `list[to][count[to]]`
초기화식이 읽는 진입 이름이 접근 전에 쓰였을 수 있으면(같은 함수·호출 쪽) 바꾸지 않는다 — 그 칸을 채워도 실제 접근을 덮지 못한다.
루프 index(다시 쓰임)·storage 포인터는 대상이 아니다. 실행: 바꿔 쓴 칸의 값이 실제 접근에 쓰인다.
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_key_rewrite.py
"""
import contextlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import engine_api  # noqa: E402
import make_cases as MC  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library L {
    enum Mode {
        NONE,
        STABLE,
        VARIABLE
    }
    struct Params {
        address user;
        uint256 count;
        uint8 cat;
    }
    function readCat(mapping(uint8 => uint256) storage cats, Params memory params) internal view returns (uint256) {
        return cats[params.cat];
    }
    function sumFirst(mapping(uint256 => uint256) storage xs, uint256[3] memory ks) internal view returns (uint256) {
        return xs[ks[1]];
    }
}
library G {
    struct V {
        uint256 i;
        address cur;
        uint256 acc;
    }
    function sum(mapping(address => uint256) storage data, mapping(uint256 => address) storage list, uint256 n)
        internal view returns (uint256)
    {
        V memory vars;
        while (vars.i < n) {
            if (vars.i == 1) {
                ++vars.i;
                continue;
            }
            vars.cur = list[vars.i];
            if (vars.cur == address(0)) {
                ++vars.i;
                continue;
            }
            vars.acc += data[vars.cur];
            ++vars.i;
        }
        return vars.acc;
    }
    struct Cfg {
        uint256 data;
    }
    struct Res {
        Cfg cfg;
        uint256 rate;
    }
    function sumCfg(mapping(address => Res) storage rs, mapping(uint256 => address) storage list, uint256 n)
        internal view returns (uint256)
    {
        V memory vars;
        while (vars.i < n) {
            vars.cur = list[vars.i];
            Res storage c = rs[vars.cur];
            vars.acc += cfgData(c.cfg) + c.rate;
            ++vars.i;
        }
        return vars.acc;
    }
    function cfgData(Cfg memory self) internal pure returns (uint256) {
        return self.data;
    }
}
contract B {
    mapping(address => uint256) cnt;
    function bal(address o) public view virtual returns (uint256) {
        require(o != address(0));
        return cnt[o];
    }
}
contract X is B {
    mapping(address => uint256) count;
    mapping(address => mapping(uint256 => uint256)) list;
    mapping(uint256 => uint256) m;
    mapping(bytes32 => bytes32) admin;
    mapping(bytes32 => mapping(address => bool)) members;
    uint256 public z;
    function _bal(address o) internal view returns (uint256) {
        return count[o];
    }
    function _check(address to) internal view {
        uint256 c = _bal(to);
        require(list[to][c] == 0);
    }
    function calleeLocal(address to) public {
        _check(to);
        z = 1;
    }
    function _checkAfterWrite(address to) internal {
        count[to] += 1;
        uint256 c = count[to];
        require(list[to][c] == 0);
    }
    function calleeStale(address to) public {
        _checkAfterWrite(to);
        z = 1;
    }
    function callerStale(address to) public {
        count[to] = 5;
        _check(to);
        z = 1;
    }
    function targetLocal(address to) public {
        uint256 c = count[to];
        require(list[to][c] == 0);
        z = 1;
    }
    function targetStale(address to) public {
        count[to]++;
        uint256 c = count[to];
        require(list[to][c] == 0);
        z = 1;
    }
    function loopIdx(uint256 n) public {
        for (uint256 i = 0; i < n; i++) {
            z += m[i];
        }
    }
    struct Level {
        uint256 start;
        uint256 end;
    }
    mapping(uint256 => Level) levels;
    address[] pairs;
    mapping(address => uint256) feeds;
    function loopConst(uint256 ts) public {
        uint256 l = 0;
        for (uint256 i = 1; i <= 4; i++) {
            if (i == 4) {
                l = i;
                break;
            }
            if (ts >= levels[i].start && ts <= levels[i].end) {
                l = i;
                break;
            }
        }
        require(l == 3);
        z = l;
    }
    function loopLen() public {
        for (uint256 i = 0; i < pairs.length; i++) {
            z += feeds[pairs[i]];
        }
    }
    function loopGrow(address a) public {
        for (uint256 i = 0; i < pairs.length; i++) {
            z += feeds[pairs[i]];
            pairs.push(a);
        }
    }
    function _sumFeeds(address[] memory ps) internal view returns (uint256 t) {
        for (uint256 i = 0; i < ps.length; i++) {
            address p = ps[i];
            t += feeds[p];
        }
    }
    function loopCallee() public {
        address[] memory ps = pairs;
        z = _sumFeeds(ps);
    }
    mapping(address => uint256[]) ids;
    mapping(uint256 => uint256) amt;
    function _claimable(uint256 id) internal view returns (uint256) {
        return amt[id];
    }
    function loopArg(address r) public {
        uint256[] memory rs = ids[r];
        for (uint256 i; i < rs.length; i++) {
            if (_claimable(rs[i]) > 0) {
                z += 1;
            }
        }
    }
    struct Pay {
        uint256 start;
        uint256 stop;
    }
    mapping(uint256 => Pay) pays;
    function _claimPtr(uint256 id) internal view returns (uint256) {
        Pay storage p = pays[id];
        if (block.timestamp < p.start) {
            return 0;
        }
        return p.stop;
    }
    function loopPtr(address r) public {
        uint256[] memory rs = ids[r];
        for (uint256 i = 0; i < rs.length; i++) {
            z += _claimPtr(rs[i]);
        }
    }
    function baseName(address to) public {
        uint256 c = B.bal(to);
        require(list[to][c] == 0);
        z = 1;
    }
    mapping(address => uint256) bals;
    mapping(uint256 => address) owners;
    function ownerOf(uint256 t) public view returns (address) {
        address o = owners[t];
        require(o != address(0));
        return o;
    }
    function _burn(uint256 t) internal {
        address owner = ownerOf(t);
        uint256 zb = bals[address(0)];
        bals[owner] -= 1;
        z = zb;
    }
    function burn(uint256 t) public {
        _burn(t);
    }
    function _setOwnerBal(uint256 t) internal {
        address owner = ownerOf(t);
        bals[owner] = 0;
    }
    function writeOnly2(uint256 t) public {
        _setOwnerBal(t);
    }
    function writeOnly(uint256 t) public {
        z = bals[address(0)];
        _setOwnerBal(t);
    }
    mapping(address => mapping(address => bool)) ops;
    function paren(address o, address sp) public {
        bool ok = (ops[o])[sp];
        require(ok);
        z = 1;
    }
    struct Cp {
        uint32 fromBlock;
        uint96 votes;
    }
    mapping(address => address) dels;
    mapping(address => uint32) numCp;
    mapping(address => mapping(uint32 => Cp)) cps;
    function _writeCp(address d, uint32 n, uint96 nv) internal {
        if (n > 0 && cps[d][n - 1].fromBlock == uint32(block.number)) {
            cps[d][n - 1].votes = nv;
        } else {
            cps[d][n] = Cp(uint32(block.number), nv);
            numCp[d] = n + 1;
        }
    }
    function _move(address a, address b, uint96 q) internal {
        if (a != b && q > 0) {
            if (a != address(0)) {
                uint32 an = numCp[a];
                uint96 ao = an > 0 ? cps[a][an - 1].votes : 0;
                _writeCp(a, an, ao - q);
            }
            if (b != address(0)) {
                uint32 bn = numCp[b];
                uint96 bo = bn > 0 ? cps[b][bn - 1].votes : 0;
                _writeCp(b, bn, bo + q);
            }
        }
    }
    function moveVotes(address src, address dst, uint96 q) public {
        _move(dels[src], dels[dst], q);
    }
    enum St {
        OFF,
        ON
    }
    mapping(uint8 => uint256) cats;
    mapping(address => uint8) userCat;
    mapping(St => uint256) bySt;
    mapping(L.Mode => uint256) byMode;
    mapping(uint256 => uint256) xs;
    function structArg(address u) public {
        z = L.readCat(cats, L.Params(u, 3, userCat[u]));
    }
    function structNamed(address u) public {
        z = L.readCat(cats, L.Params({cat: userCat[u], user: u, count: 1}));
    }
    function _bySt(uint256 v) internal view returns (uint256) {
        uint256 w = v;
        return bySt[St(w)];
    }
    function enumCast(uint256 v) public {
        z = _bySt(v);
    }
    function _byMode(uint256 v) internal view returns (uint256) {
        uint256 w = v;
        return byMode[L.Mode(w)];
    }
    function enumQual(uint256 v) public {
        z = _byMode(v);
    }
    function arrLit(uint256 a, uint256 b) public {
        z = L.sumFirst(xs, [a, b, uint256(7)]);
    }
    mapping(address => uint256) data2;
    mapping(uint256 => address) list2;
    uint256 cnt2;
    function poolLike() public {
        z = G.sum(data2, list2, cnt2);
    }
    mapping(address => G.Res) res3;
    mapping(uint256 => address) list3;
    uint256 cnt3;
    function poolCfg() public {
        z = G.sumCfg(res3, list3, cnt3);
    }
    function twoLoops(uint256 n) public {
        for (uint256 i; i < n; i++) {
            z += xs[i];
        }
        for (uint256 i; i < 2; i++) {
            z += 1;
        }
    }
    function stepTwo(uint256 n) public {
        for (uint256 i = 0; i < n; i += 2) {
            z += xs[i];
        }
    }
    function getAdmin(bytes32 r) public view returns (bytes32) {
        return admin[r];
    }
    function grant(bytes32 r) public {
        require(members[getAdmin(r)][msg.sender]);
        z = 7;
    }
    function grantStale(bytes32 r, bytes32 x) public {
        admin[r] = x;
        require(members[getAdmin(r)][msg.sender]);
        z = 7;
    }
}
"""

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def run(func, ptypes, iq=None):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="X", func=func)
        s.set_target_param_types(ptypes)
        st = s.structure(contract="X", func=func)
        slots = {x.key: x for x in st.debug_slots}
        ex = errs = None
        if iq is not None:
            ev = s.evaluate(iq, contract="X", func=func)
            ex = MC._exit_kind(ev.cfg)
            errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    return slots, ex, errs


A = {"t": "address", "id": 0x10001}
iv = lambda a: {"t": "interval", "lo": str(a), "hi": str(a)}
REACH = ("normal_exit_reached", "normal_exit_may_reach")

if __name__ == "__main__":
    print("[callee 지역변수 → 동등 라벨 칸]")
    sl, _e, _r = run("calleeLocal", ["address"])
    check("칸 list[to][count[to]] 이 생긴다", "list[to][count[to]]" in sl, sorted(sl))
    check("mapping 전체 칸 list 는 없다", "list" not in sl, sorted(sl))
    for v, want in ((0, REACH), (9, ("normal_exit_unreachable",))):
        _s, ex, errs = run("calleeLocal", ["address"], {"to": A, "count[to]": iv(3), "list[to][count[to]]": iv(v)})
        check("실행: list[to][count[to]]=%d 이 callee 의 list[to][c] 접근에 쓰인다 → %s" % (v, ex), ex in want and not errs, (ex, errs))
    sl, _e, _r = run("calleeStale", ["address"])
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 22) entryKey·먼저 쓰임 판정 대신 칸 이름 자체가 시작 식(DECISIONS 55 1층·3층·옛 판 결과 안 씀)
    check("callee 안에서 먼저 쓰이면(count[to] += 1) 쓴 값을 따라 list[to][count[to] + 1], 전체 칸 list 없음",
          "list[to][count[to] + 1]" in sl and "list" not in sl, sorted(sl))
    sl, _e, _r = run("callerStale", ["address"])
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 22) entryKey·먼저 쓰임 판정 대신 칸 이름 자체가 시작 식(DECISIONS 55 1층·3층·옛 판 결과 안 씀)
    check("호출 쪽에서 먼저 쓰이면(count[to] = 5 뒤 호출) 쓴 값을 따라 list[to][5], 전체 칸 list 없음",
          "list[to][5]" in sl and "list" not in sl and "count[to]" not in sl, sorted(sl))

    print("[타깃 지역변수 → entryKey]")
    sl, _e, _r = run("targetLocal", ["address"])
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 22) entryKey·먼저 쓰임 판정 대신 칸 이름 자체가 시작 식(DECISIONS 55 1층·3층·옛 판 결과 안 씀)
    s = sl.get("list[to][count[to]]")
    check("타깃 지역 c = count[to] → 칸 list[to][count[to]](entryKey 없음)", s is not None and not s.entryKey and "list" not in sl,
          (s and s.entryKey, sorted(sl)))
    for v, want in ((0, REACH), (9, ("normal_exit_unreachable",))):
        _s, ex, errs = run("targetLocal", ["address"], {"to": A, "count[to]": iv(3), "list[to][count[to]]": iv(v)})
        check("실행: entryKey 로 넣은 값 %d 이 쓰인다 → %s" % (v, ex), ex in want and not errs, (ex, errs))
    sl, _e, _r = run("targetStale", ["address"])
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 22) entryKey·먼저 쓰임 판정 대신 칸 이름 자체가 시작 식(DECISIONS 55 1층·3층·옛 판 결과 안 씀)
    check("먼저 쓰이면(count[to]++) 쓴 값을 따라 list[to][count[to] + 1]", "list[to][count[to] + 1]" in sl and "list" not in sl, sorted(sl))

    print("[대상 아님]")
    sl, _e, _r = run("loopIdx", ["uint256"])
    s = sl.get("m[i]")
    check("루프 index(다시 쓰임) m[i] 는 entryKey 없음", s is not None and not s.entryKey, (s and s.entryKey, sorted(sl)))

    print("[반복 index — 머리를 구문으로 읽은 loopIndex (§2)]")
    sl, _e, _r = run("loopConst", ["uint256"])
    s = sl.get("levels[i].start")
    li = getattr(s, "loopIndex", None) if s else None
    check("levels[i].start: loopIndex = i 1..4(<=), step 1", li == [{"var": "i", "init": 1, "step": 1, "op": "<=", "bound": "4"}], li)
    lit = {"ts": iv(25)}
    for k, (a, b) in enumerate([(0, 9), (10, 19), (20, 29)], start=1):
        lit["levels[%d].start" % k], lit["levels[%d].end" % k] = iv(a), iv(b)
    _s, ex, errs = run("loopConst", ["uint256"], lit)
    check("실행: levels[1..3] 을 넣으면 ts=25 → 3 번에서 멈춰 require(l == 3) 통과 → %s" % ex, ex in REACH and not errs, (ex, errs))
    _s, ex, errs = run("loopConst", ["uint256"], {**lit, "ts": iv(5)})
    check("실행: ts=5 → 1 번 → require 실패 → %s" % ex, ex == "normal_exit_unreachable", (ex, errs))
    sl, _e, _r = run("loopLen", [])
    s = sl.get("feeds[pairs[i]]")
    li = getattr(s, "loopIndex", None) if s else None
    check("feeds[pairs[i]]: 끝 값 = pairs.length(진입 시점 식)", li and li[0]["bound"] == "pairs.length" and li[0]["op"] == "<", (li, sorted(sl)))
    sl, _e, _r = run("loopGrow", ["address"])
    # (v23 사본, 검증 승인 2026-12-23) 반복 안에서 끝 값(pairs.length)이 바뀌면 반복 변수 열쇠에 이름이 없다 → 전체 칸 feeds(55 1층 넓힘)
    check("반복 안에서 끝 값이 바뀌면(pairs.push) 전체 칸 feeds, 이름 칸·loopIndex 없음", "feeds" in sl and not any(k.startswith("feeds[") for k in sl),
          sorted(sl))
    sl, _e, _r = run("loopCallee", [])
    s = sl.get("feeds[pairs[i]]")
    li = getattr(s, "loopIndex", None) if s else None
    check("callee 반복 + 지역 memory 복사(ps = pairs, p = ps[i]) → 칸 feeds[pairs[i]], 끝 값 pairs.length",
          li and li[0]["bound"] == "pairs.length" and "feeds" not in sl, (li, sorted(sl)))

    sl, _e, _r = run("loopArg", ["address"])
    s = next((x for k, x in sl.items() if k.startswith("amt[")), None)
    li = getattr(s, "loopIndex", None) if s else None
    check("초기값 없는 반복 변수(uint i;) + callee 인자로 넘긴 반복 원소 → amt[…] 칸 loopIndex init 0, 끝 값 ids[r].length",
          li and li[0]["init"] == 0 and li[0]["bound"] == "ids[r].length" and (s.entryKey or s.key) == "amt[ids[r][i]]",
          (s and s.key, s and s.entryKey, li, sorted(sl)))
    sl, _e, _r = run("loopPtr", ["address"])
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 22) entryKey·먼저 쓰임 판정 대신 칸 이름 자체가 시작 식(DECISIONS 55 1층·3층·옛 판 결과 안 씀)
    s = sl.get("pays[ids[r][i]].start")
    li = getattr(s, "loopIndex", None) if s else None
    check("callee storage 포인터(Pay storage p = pays[id]) + 반복 인자 → pays[ids[r][i]].start, loopIndex",
          li and li[0]["bound"] == "ids[r].length" and not s.entryKey, (s and s.entryKey, li, sorted(sl)))
    sl, _e, _r = run("baseName", ["address"])
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 22) entryKey·먼저 쓰임 판정 대신 칸 이름 자체가 시작 식(DECISIONS 55 1층·3층·옛 판 결과 안 씀)
    s = sl.get("list[to][cnt[to]]")
    check("기반 이름 호출 B.bal(to)(require 가드 뒤 return) 도 펼친다 → 칸 list[to][cnt[to]]", s is not None and not s.entryKey and "list" not in sl,
          (s and s.entryKey, sorted(sl)))

    print("[I33 — 옮길 수 없는 접근이 남은 뿌리는 구체 키 칸이 있어도 전체 칸을 남긴다]")
    sl, _e, _r = run("burn", ["uint256"])
    # (v23 사본, 검증 승인 2026-12-23) owner = ownerOf(t) 를 따라 bals[owners[t]] 로 이름이 선다 — 전체 칸 bals 없음(55 1층)
    check("burn: bals[address(0)]·bals[owners[t]] 칸, 전체 칸 bals 없음",
          "bals[address(0)]" in sl and "bals[owners[t]]" in sl and "bals" not in sl, sorted(sl))
    sl, _e, _r = run("writeOnly", ["uint256"])
    check("writeOnly: 옮길 수 없는 접근이 순수 대입(bals[owner] = 0)뿐이면 전체 칸 bals 없음", "bals" not in sl
          and "bals[address(0)]" in sl, sorted(sl))
    sl, _e, _r = run("writeOnly2", ["uint256"])
    check("writeOnly2: callee 가 옮길 수 없는 키로 쓰기만 하면 bals 칸 자체가 없다", not any(k.startswith("bals") for k in sl) and "owners[t]" in sl, sorted(sl))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
    sl, _e, _r = run("calleeLocal", ["address"])
    check("calleeLocal: 모든 접근을 옮겼으면 전체 칸 list 없음(그대로)", "list" not in sl and any(k.startswith("list[to][") for k in sl), sorted(sl))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다

    print("[I35 — 괄호로 감싼 접근 (m[a])[b]]")
    sl, _e, _r = run("paren", ["address", "address"])
    check("칸 ops[o][sp] 가 있고 ops[o](값이 mapping) 칸은 없다", "ops[o][sp]" in sl and "ops[o]" not in sl, sorted(sl))
    B2 = {"t": "address", "id": 0x10002}
    for v, want in (("false", ("normal_exit_unreachable",)), ("true", REACH)):
        _s, ex, errs = run("paren", ["address", "address"], {"o": A, "sp": B2, "ops[o][sp]": {"t": "bool", "v": v}})
        check("실행: ops[o][sp]=%s 이 (ops[o])[sp] 읽기에 쓰인다 → %s" % (v, ex), ex in want and not errs, (ex, errs))

    print("[Tribe — 키 단위 먼저 쓰임: B 쪽 읽기는 앞에서 numCp[A] 를 썼어도 A ≠ B 면 진입 시점 키]")
    sl, _e, _r = run("moveVotes", ["address", "address", "uint96"])
    kb = "cps[dels[dst]][numCp[dels[dst]] - 1].votes"
    # (2026-12-23 사용자 확정, DECISIONS 60 — (나) 후보가 둘 이상이면 이름 없음) B 쪽 읽기는 겹칠 수 있는 열쇠(numCp[dels[src]] 를 쓴 뒤
    #   numCp[dels[dst]] 로 읽음, dels[src] = dels[dst] 일 수 있다)라 이름 후보가 둘 — 이름 없음(전체 칸 cps). 옛 기대: B 쪽 칸 kb 가 있고
    #   distinctFrom = [numCp[dels[dst]], numCp[dels[src]]], 전체 칸 cps 없음 — 옛 판(v22)은 distinctFrom 조건을 붙여 칸 하나를 받아들였다. distinctFrom 은 v23 에서 없다(설계 2 절 4). 버린 안 (가) = 후보마다 이름 있는 칸(cps[b][numCp[b] - 1]·cps[b][0]) — (가)면 cps 가 없고 옛 판이면 B 쪽 칸이 있어 이 기대가 둘을 가려낸다
    s = sl.get(kb)
    check("B 쪽 칸 %s 은 없다(겹칠 수 있는 열쇠 — 이름 없음, DECISIONS 60)" % kb, s is None, sorted(sl))
    s = sl.get("cps[dels[src]][numCp[dels[src]] - 1].votes")
    check("A 쪽 칸은 있다(앞에 쓰기 없음)", s is not None, sorted(sl))
    check("전체 칸 cps 가 있다(B 쪽 읽기는 이름이 없다)", "cps" in sl, sorted(sl))
    print("[일반 규칙 — (가) enum 형변환·(나) 구조체 생성·배열 리터럴 투영]")
    sl, _e, _r = run("structArg", ["address"])
    check("구조체 생성 인자 L.Params(u, 3, userCat[u]) 의 params.cat → 칸 cats[userCat[u]]", "cats[userCat[u]]" in sl and "cats" not in sl,
          sorted(sl))
    sl, _e, _r = run("structNamed", ["address"])
    check("이름 붙은 구조체 생성 L.Params({cat: userCat[u], …}) → 칸 cats[userCat[u]]", "cats[userCat[u]]" in sl and "cats" not in sl,
          sorted(sl))
    sl, _e, _r = run("enumCast", ["uint256"])
    check("enum 형변환 St(w)(w = v) → 칸 bySt[St(v)]", "bySt[St(v)]" in sl and "bySt" not in sl, sorted(sl))
    sl, _e, _r = run("enumQual", ["uint256"])
    check("한정 enum 형변환 L.Mode(w) → 칸 byMode[L.Mode(v)]", "byMode[L.Mode(v)]" in sl and "byMode" not in sl, sorted(sl))
    sl, _e, _r = run("arrLit", ["uint256", "uint256"])
    check("배열 리터럴 [a, b, 7] 의 ks[1] → 칸 xs[b]", "xs[b]" in sl and "xs" not in sl, sorted(sl))

    print("[while · 구조체 멤버 반복 변수(vars.i) · 반복 안 멤버 대입(vars.cur = list[vars.i]) — Pool 모양]")
    sl, _e, _r = run("poolLike", [])
    s1 = sl.get("list2[vars.i]")
    li1 = getattr(s1, "loopIndex", None) if s1 else None
    check("list2[vars.i]: loopIndex init 0 · step 1 · 끝 값 cnt2", li1 == [{"var": "vars.i", "init": 0, "step": 1, "op": "<", "bound": "cnt2"}],
          (li1, sorted(sl)))
    s2 = sl.get("data2[list2[vars.i]]")
    li2 = getattr(s2, "loopIndex", None) if s2 else None
    check("data2[vars.cur] → 칸 data2[list2[vars.i]] (반복 안 대입 따라가기), loopIndex", bool(li2), (li2, sorted(sl)))
    check("전체 칸 data2·list2 없음", "data2" not in sl and "list2" not in sl, sorted(sl))
    # (2026-12-12, LOG_impl I-35 — 검증 세션 의견 5) callee 지역 포인터(Res storage c = rs[vars.cur], G2)의 struct 멤버 통째(c.cfg)를
    #   memory 로 넘김 → struct 라벨 칸을 멤버 칸으로 펼칠 때 loopIndex 를 물려받는다(emit_path). 예전엔 멤버 칸에 loopIndex 가 없어
    #   생성기가 `vars.i` 키를 엔진에 넘겼다(Pool calculateUserAccountData 의 configuration.data, d2-a.14 첫 생성 engine_error).
    sl, _e, _r = run("poolCfg", [])
    sm = sl.get("res3[list3[vars.i]].cfg.data")
    sr = sl.get("res3[list3[vars.i]].rate")
    lim, lir = (getattr(x, "loopIndex", None) if x else None for x in (sm, sr))
    check("struct 멤버 통째 c.cfg → 멤버 칸 res3[list3[vars.i]].cfg.data 가 형제 칸(.rate)과 같은 loopIndex",
          bool(lim) and lim == lir and lim == [{"var": "vars.i", "init": 0, "step": 1, "op": "<", "bound": "cnt3"}], (lim, lir, sorted(sl)))
    check("vars.i 가 든 칸은 모두 loopIndex 가 있다(생성기가 자리표시자 키를 그대로 넘기지 않게)",
          all(getattr(x, "loopIndex", None) for k, x in sl.items() if "vars." in k), sorted(sl))
    sl, _e, _r = run("twoLoops", ["uint256"])
    s4 = sl.get("xs[i]")
    check("같은 이름 i 의 뒤 반복은 앞 반복 머리에 영향 없음 — xs[i] loopIndex 있음", bool(getattr(s4, "loopIndex", None)),
          (getattr(s4, "loopIndex", None), sorted(sl)))
    sl, _e, _r = run("stepTwo", ["uint256"])
    s3 = sl.get("xs[i]")
    li3 = getattr(s3, "loopIndex", None) if s3 else None
    check("for i += 2 도 받는다 — 키는 1 씩(step 1)", li3 and li3[0]["step"] == 1 and li3[0]["bound"] == "n", li3)

    print("[키 안 함수 호출 — 기존 entryKey 에 먼저 쓰임 판정]")
    sl, _e, _r = run("grant", ["bytes32"])
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 22) entryKey·먼저 쓰임 판정 대신 칸 이름 자체가 시작 식(DECISIONS 55 1층·3층·옛 판 결과 안 씀)
    check("grant: 칸 members[admin[r]][msg.sender]", "members[admin[r]][msg.sender]" in sl and "members" not in sl,
          sorted(sl))
    sl, _e, _r = run("grantStale", ["bytes32", "bytes32"])
    s = next((x for k, x in sl.items() if k.startswith("members[")), None)
    check("grantStale: admin[r] 를 먼저 쓰면 entryKey 없음", s is not None and not s.entryKey, (s and s.entryKey))
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")
