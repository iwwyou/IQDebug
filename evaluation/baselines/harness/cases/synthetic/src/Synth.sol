// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// 실행 기록 장치(exec_record.py) 검사용 합성 계약. S0 Vault 에 없는 경로를 하나씩 담는다
// (evaluation/reviews/REPLY_baseline_inputs_c0c2c3.md §3-8, 구현 세션 회신 2026-12-07).

interface IToken {
    function balanceOf(address who) external view returns (uint256);
    function pull(address from, uint256 amt) external returns (bool);
}

interface IVoid {
    function ping() external;
}

/// 손 mock: 반환값이 storage 에 고정된 환경 코드. 하네스가 mock 주소로 등록한다.
contract MockToken {
    uint256 public ret;      // slot 0 — 돌려줄 값 (환경이 정한 값)
    bool public fail;        // slot 1 — 참이면 mock 안에서 revert

    function balanceOf(address) external view returns (uint256) {
        require(!fail, "mock");
        return ret;
    }

    function pull(address, uint256) external returns (bool) {
        require(!fail, "mock");
        return ret != 0;
    }
}

/// delegatecall 대상. slot 0 이 Synth.x 와 겹친다.
contract Logic {
    uint256 public x;        // slot 0

    function bump() external {
        x += 1;
    }
}

contract Synth {
    uint256 public x;                         // slot 0
    address public owner;                     // slot 1
    IToken public token;                      // slot 2
    address public logic;                     // slot 3
    mapping(address => uint256) public m;     // slot 4
    uint256[] public arr;                     // slot 5

    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }

    function _checkPositive(uint256 a) internal pure {
        require(a > 0, "zero");
    }

    // 1. modifier: owner 가 아니면 본문 전에 revert (E1 거짓)
    function setX(uint256 v) external onlyOwner {
        x = v;
    }

    // 2. 검사 전용 내부 호출: 검사 구간 = 1
    function guarded(uint256 a) external returns (uint256) {
        _checkPositive(a);
        x = a;
        return a;
    }

    // 3. panic 0x11 (overflow)
    function inc(uint256 a) external pure returns (uint256) {
        return a + 1;
    }

    // 4. panic 0x12 (0 으로 나누기)
    function div(uint256 a) external pure returns (uint256) {
        return 10 / a;
    }

    // 5. panic 0x32 (배열 범위)
    function at(uint256 i) external view returns (uint256) {
        return arr[i];
    }

    // 6. 외부 호출이 mock 안에서 revert → 버블링, 기인 environment
    function bal() external view returns (uint256) {
        return token.balanceOf(msg.sender);
    }

    // 7. mock 반환값 때문에 대상 require 실패 → target_on_env_value
    function need(uint256 amt) external view returns (uint256) {
        uint256 b = token.balanceOf(msg.sender);
        require(b >= amt, "low");
        return b;
    }

    // 8. 같은 외부 호출, 그 전에 대상 require 실패 → target
    function needFirst(uint256 amt) external view returns (uint256) {
        require(amt < 100, "big");
        uint256 b = token.balanceOf(msg.sender);
        return b;
    }

    // 9. 상태 변경 외부 호출의 반환값(F-20)을 검사 → 반환값 0 이면 target_on_env_value
    function take(uint256 amt) external returns (bool ok) {
        ok = token.pull(msg.sender, amt);
        require(ok, "pull");
    }

    // 10. delegatecall: Logic 코드가 Synth storage(slot 0) 를 읽고 쓴다
    function del() external {
        (bool s, ) = logic.delegatecall(abi.encodeWithSignature("bump()"));
        require(s, "del");
    }

    // 11. C3 same_cell: owner == msg.sender 이면 m[owner] 와 m[msg.sender] 가 같은 칸
    function same() external view returns (uint256) {
        return m[owner] + m[msg.sender];
    }

    // 12. from = sender = origin 확인
    function who() external view returns (bool) {
        return tx.origin == msg.sender;
    }

    // 13. 반환값 없는 외부 호출 → solc 가 EXTCODESIZE 로 검사 (코드 없는 주소면 revert, 기인 environment)
    function poke() external {
        IVoid(address(token)).ping();
    }

    // 14. 블록 문맥 주입 확인
    function ctx() external view returns (uint256, uint256, uint256) {
        return (block.timestamp, block.number, block.chainid);
    }
}
