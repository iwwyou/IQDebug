// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
// (2026-12-25, LOG_impl I-2026-12-24-218 이어서 150, 검증 VERIFY_I §108 3) 가리는 선언의 초기화식이 읽는 이름 = 바깥 이름(Solidity 0.5+ 범위: 선언 문장이 끝난 뒤부터 보인다).
// temp/test_shadow_init.py 의 대상. 함수마다 가리는 선언의 꼴 하나.
contract SH {
    enum St {
        A,
        B,
        C
    }
    struct P {
        uint256 n;
    }
    uint256 tot;
    St st;
    uint256 a;
    uint256 b;
    uint256 public calls;
    uint256 base;
    P sp;

    // 1) 값 타입 — 상태변수를 가림
    function vTot() public view returns (uint256 r) {
        uint256 tot = tot + 1;
        r = tot;
    }
    // 2) enum — 상태변수를 가림
    function vEnum() public view returns (St r) {
        St st = st;
        r = st;
    }
    // 3) 튜플 선언 — 두 상태변수를 가리고 맞바꿈
    function vTuple() public view returns (uint256 r, uint256 q) {
        (uint256 a, uint256 b) = (b, a);
        r = a;
        q = b;
    }
    // 4) storage 참조 — 같은 이름의 상태변수에 묶음
    function vStorage() public view returns (uint256 r) {
        P storage sp = sp;
        r = sp.n;
    }
    // 5) memory — 같은 이름의 상태변수를 복사
    function vMem() public view returns (uint256 r) {
        P memory sp = sp;
        r = sp.n;
    }
    // 6) 파라미터를 안쪽 블록에서 가림(VestingVault.addGrantAndDelegate 꼴)
    function vParam(address d, address w) public pure returns (address r) {
        r = d;
        if (w != address(0)) {
            address d = d == address(0) ? w : d;
            r = d;
        }
    }
    // 7) for 의 초기화 선언
    function vFor() public view returns (uint256 s) {
        for (uint256 tot = tot; s < 1; s++) {
            s += tot;
        }
    }
    // 8) 반복문 본문 안의 선언 — 바퀴마다 바깥 이름을 읽는다
    function vLoop() public view returns (uint256 s) {
        for (uint256 i = 0; i < 2; i++) {
            uint256 tot = tot + i;
            s += tot;
        }
    }
    // 9) 바깥 지역변수를 안쪽 블록에서 가림
    function vLocal(uint256 x) public pure returns (uint256 r) {
        uint256 y = x + 1;
        r = y;
        if (x > 0) {
            uint256 y = y * 2;
            r = y;
        }
    }
    // 10) (조건 ①) 가리는 선언의 초기화식 안에 상태를 바꾸는 호출 — 정확히 한 번
    function inc() internal returns (uint256) {
        calls += 1;
        return calls;
    }
    function vCall() public returns (uint256 r) {
        uint256 base = base + inc();
        r = base;
    }
    // 11) (조건 ①) 튜플 선언의 오른쪽에 상태를 바꾸는 호출 — 정확히 한 번, 바깥 a·b 를 읽음
    function vTupleCall() public returns (uint256 r, uint256 q) {
        (uint256 a, uint256 b) = (b + inc(), a);
        r = a;
        q = b;
    }
    // 12) (조건 ②) callee 안의 memory struct 튜플 가림 — 숨은 임시가 callee 화면에 보이지 않아야
    function _tm() internal view returns (uint256) {
        (P memory sp, uint256 b) = (sp, a);
        return sp.n + b;
    }
    function vTupleMem() public view returns (uint256 r) {
        r = _tm();
    }
}
