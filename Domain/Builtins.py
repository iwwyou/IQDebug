"""(2026-12-17 사용자 승인, KNOWN_ISSUES I68) Solidity 0.8 의 내장 이름 — 반환(값) 타입과 효과를 한 곳에.

원문: docs.soliditylang.org/en/v0.8.39/ 의 cheatsheet 와 units-and-global-variables(0.8.0 – 0.8.39 에 있는 것의 합). 값은 모두 **그 타입의 모름**이고,
정확히 계산하는 것(addmod·mulmod·상수 keccak256·type(T).min/max·name)은 Evaluation 이 먼저 처리한다. 표에 없는 이름은 명시적 오류다(Evaluation) —
조용히 다른 값이 되지 않는다. 시험: temp/test_builtins.py 가 이 표의 모든 항목을 한 번씩 쓴다.

여기에 없는 것: require·assert·revert 는 문장(문법), abi.* 는 Evaluation._evaluate_abi_call, 배열의 length·push·pop 과 bytes 의 push·pop 은 저장소 연산,
seconds·ether 같은 단위는 리터럴이 풀린 뒤다.
"""
from __future__ import annotations

# 전역 값. block.difficulty 는 prevrandao 의 옛 이름(서로 다른 입력 칸이라 관계는 두지 않는다)
GLOBALS = {
    "block.basefee": "uint256", "block.blobbasefee": "uint256", "block.chainid": "uint256", "block.coinbase": "address", "block.difficulty": "uint256",
    "block.gaslimit": "uint256", "block.number": "uint256", "block.prevrandao": "uint256", "block.slotnum": "uint64", "block.timestamp": "uint256",
    "msg.sender": "address", "msg.value": "uint256", "msg.data": "bytes", "msg.sig": "bytes4",
    "tx.gasprice": "uint256", "tx.origin": "address",
}
# 함수. 값이 None 이면 돌려주는 것이 없다
FUNCTIONS = {
    "blockhash": "bytes32", "blobhash": "bytes32", "gasleft": "uint256", "keccak256": "bytes32", "sha256": "bytes32", "ripemd160": "bytes20",
    "ecrecover": "address", "addmod": "uint256", "mulmod": "uint256", "erc7201": "uint256", "selfdestruct": None,
}
# 실행을 끝내는 함수 — 뒤의 문장은 실행되지 않고 지금까지의 상태로 정상 종료한다
ENDS = frozenset({"selfdestruct"})
# 주소의 멤버 가운데 값인 것과, 호출인 것의 반환
ADDRESS_VALUES = {"balance": "uint256", "code": "bytes", "codehash": "bytes32"}
ADDRESS_CALLS = {"transfer": (), "send": ("bool",), "call": ("bool", "bytes"), "delegatecall": ("bool", "bytes"), "staticcall": ("bool", "bytes")}
# 값을 옮길 수 있는 주소의 호출(call 은 {value: …} 가 있을 때만)
SENDS = frozenset({"transfer", "send"})
# 타입 이름에 붙은 함수
TYPE_FUNCTIONS = {("bytes", "concat"): "bytes", ("string", "concat"): "string"}
OWN_BALANCE = "address(this).balance"      # 이 컨트랙트의 잔고 — 다른 전역 값처럼 모든 함수의 환경에 처음부터 있다(StaticCFGFactory)
