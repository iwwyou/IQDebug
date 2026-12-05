// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract RefSem {
    struct R {
        uint256 oi;
        uint256 ci;
    }
    uint256 public total;
    uint256 public total2;

    // 1. 참조를 복사해 둔 뒤 원래 변수를 루프에서 다시 묶는다 — saved 는 rs[0] 에 남아야 한다
    function savedRebind(R[] memory rs) public {
        R memory saved = rs[1];
        for (uint256 i = 0; i < 2; ++i) {
            R memory r = rs[i];
            if (i == 0) {
                saved = r;
            }
        }
        total = saved.oi;
    }

    // 2. 같은 함수가 두 번 돌려준 참조 — a, b 는 다른 원소
    function bind(R[] memory rs, uint256 i) internal pure returns (R memory) {
        R memory r = rs[i];
        return r;
    }

    function twoCalls(R[] memory rs) public {
        R memory a = bind(rs, 0);
        R memory b = bind(rs, 1);
        b.oi = 7;
        total = a.oi;
        total2 = b.oi;
    }

    // 3. 루프 뒤 r 은 rs[1](마지막) — 분석기는 rs[0..1] 중 하나로 안다 → 쓰기는 weak 여야 한다
    function weakWrite(R[] memory rs) public {
        R memory r = rs[0];
        for (uint256 i = 0; i < 2; ++i) {
            r = rs[i];
        }
        r.oi = 7;
        total = rs[0].oi;
        total2 = rs[1].oi;
    }

    // 4. 대조군 — 서로 다른 원소의 별칭
    function plainAlias(R[] memory rs) public {
        R memory a = rs[0];
        R memory b = rs[1];
        b.oi = 7;
        total = a.oi;
        total2 = rs[1].oi;
    }

    // 5. 루프에서 복사해 둔 참조를 통해 쓰기 — 원래 원소가 바뀐다
    function writeThroughSaved(R[] memory rs) public {
        R memory saved = rs[1];
        for (uint256 i = 0; i < 2; ++i) {
            R memory r = rs[i];
            if (i == 0) {
                saved = r;
            }
        }
        saved.oi = 99;
        total = rs[0].oi;
        total2 = rs[1].oi;
    }

    // 6. 인덱스 변수가 묶은 뒤 바뀐다 — r 은 묶을 때의 원소에 남는다
    function indexChanges(R[] memory rs) public {
        uint256 k = 0;
        R memory r = rs[k];
        k = 1;
        r.oi = 5;
        total = rs[0].oi;
        total2 = rs[1].oi;
    }
}
