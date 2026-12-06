"""(2026-12-02, P1-4) 케이스 storage 경로 → 실제 slot 회귀 — evaluation/Dataset/storage_paths.py.

keccak256 표준 벡터, `cast index`(Foundry, baseline 이 쓰는 도구 — 있으면)와 mapping slot 대조, 값 타입 압축·struct 멤버·정적/동적 배열·
중첩 mapping·bytes32 키, 못 푸는 경우(배포 주소 키·동적 string 키·없는 멤버).
실행: PYTHONIOENCODING=utf-8 .venv\\Scripts\\python.exe temp\\test_storage_paths.py
"""
import sys, pathlib, subprocess
R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / "evaluation" / "Dataset"))
import storage_paths as SP

FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -- {info}"))
    if not cond:
        FAILS.append(name)


check("keccak256('')", SP.keccak256(b"").hex() == "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
_cast = R / "evaluation" / "baselines" / "forge" / "bin" / "cast.exe"
if _cast.exists():
    # 136 바이트 경계 앞뒤(패딩이 같은 블록·새 블록) — cast keccak 과 대조
    for n in (3, 135, 136, 137, 300):
        msg = ("a" * n)
        ref = subprocess.run([str(_cast), "keccak", msg], capture_output=True, text=True).stdout.strip().splitlines()[-1]
        check("keccak256 vs cast (len %d)" % n, "0x" + SP.keccak256(msg.encode()).hex() == ref.lower(), (SP.keccak256(msg.encode()).hex(), ref))

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract L {
    struct S { uint128 a; uint128 b; address who; uint256[] list; }
    uint8 small;
    address owner;
    mapping(address => uint256) bal;
    mapping(uint256 => mapping(address => S)) nest;
    uint256[3] fixedArr;
    uint64[] packed;
    S cfg;
    mapping(bytes32 => uint256) roles;
    mapping(string => uint256) named;
}"""
solc = SP.SOLC_DIR / "solc-0.8.38.exe"
L, err = SP.compile_layout({"L.sol": SRC}, solc, "L", "L.sol")
check("compile layout", L is not None, err)
A = {"sender": {"hex": "0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266", "id": 101}, "self": {"hex": "deployed", "id": 1},
     "a1": {"hex": "0x%040x" % 0x10001, "id": 0x10001}}


def slot_of(name):
    return next(int(e["slot"]) for e in L["storage"] if e["label"] == name)


r = SP.resolve(L, "small", A)
check("value type slot/offset", r["slot"] == "0x%064x" % 0 and r["offset"] == 0 and r["bytes"] == 1, r)
r = SP.resolve(L, "owner", A)
check("packed address after uint8", r["slot"] == "0x%064x" % 0 and r["offset"] == 1, r)
k = SP.keccak256(SP._u256(0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266) + SP._u256(slot_of("bal")))
r = SP.resolve(L, "bal[sender]", A)
check("mapping address key", r["slot"] == "0x" + k.hex(), r)
# cast 와 대조 (baseline 도구 — 있으면)
cast = R / "evaluation" / "baselines" / "forge" / "bin" / "cast.exe"
if cast.exists():
    out = subprocess.run([str(cast), "index", "address", "0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266", str(slot_of("bal"))],
                         capture_output=True, text=True).stdout.strip().splitlines()[-1]
    check("matches cast index (address key)", int(out, 16) == int(r["slot"], 16), (out, r["slot"]))
    out = subprocess.run([str(cast), "index", "bytes32", "0x" + "11".ljust(64, "0"), str(slot_of("roles"))],
                         capture_output=True, text=True).stdout.strip().splitlines()[-1]
    r = SP.resolve(L, "roles[0x11]", A)
    check("matches cast index (bytes32 key, right-padded)", int(out, 16) == int(r["slot"], 16), (out, r["slot"]))
r = SP.resolve(L, "nest[7][a1].b", A)
inner = int.from_bytes(SP.keccak256(SP._u256(7) + SP._u256(slot_of("nest"))), "big")
outer = int.from_bytes(SP.keccak256(SP._u256(0x10001) + SP._u256(inner)), "big")
check("nested mapping + struct member offset", r["slot"] == "0x%064x" % outer and r["offset"] == 16, r)
r = SP.resolve(L, "nest[7][a1].list[2]", A)
lst = outer + 2
check("dynamic array inside struct in mapping", r["slot"] == "0x%064x" % (int.from_bytes(SP.keccak256(SP._u256(lst)), "big") + 2), r)
r = SP.resolve(L, "fixedArr[2]", A)
check("static array element", r["slot"] == "0x%064x" % (slot_of("fixedArr") + 2), r)
r = SP.resolve(L, "packed[5]", A)
base = int.from_bytes(SP.keccak256(SP._u256(slot_of("packed"))), "big")
check("packed dynamic array (uint64, 4 per slot)", r["slot"] == "0x%064x" % (base + 1) and r["offset"] == 8, r)
r = SP.resolve(L, "packed", A)
check("dynamic array itself = length slot", r["slot"] == "0x%064x" % slot_of("packed"), r)
r = SP.resolve(L, "cfg.who", A)
check("struct member", r["slot"] == "0x%064x" % (slot_of("cfg") + 1) and r["offset"] == 0, r)
for p, why in [("bal[self]", "배포 주소"), ("named[abc]", "동적"), ("cfg.nope", "멤버"), ("ghost", "layout")]:
    try:
        SP.resolve(L, p, A)
        check("unresolved " + p, False, "resolved")
    except SP.Unresolved as e:
        check("unresolved " + p, why in str(e), str(e))

# (2026-12-03) immutable 의 배포 코드 위치 · 외부 함수 selector(baseline mock 용)
SRC2 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IOracle {
    function price() external view returns (uint256);
    function price(address a) external view returns (uint256);
}
contract Base {
    address public immutable owner;
    constructor(address o) { owner = o; }
}
contract K is Base {
    uint256 public immutable cap;
    IOracle oracle;
    constructor(uint256 c) Base(msg.sender) { cap = c; }
    function f() external view returns (uint256) { return oracle.price() + cap + uint160(owner); }
}"""
U = SP.compile_unit({"K.sol": SRC2}, solc, "K.sol")
check("compile unit", U.err is None, U.err)
im = U.immutables("K")
check("immutable code refs (own + inherited)", set(im) == {"owner", "cap"} and all(r and r[0]["length"] == 32 for r in im.values()), im)
sels = dict(U.selectors("price"))
ref = subprocess.run([str(_cast), "sig", "price()"], capture_output=True, text=True).stdout.strip().splitlines()[-1] if _cast.exists() else None
check("selectors of all overloads", set(sels) == {"price()", "price(address)"} and (ref is None or sels["price()"] == ref), (sels, ref))

# (2026-12-05, d1-c.7) 배포 코드에 위치가 없는 immutable — 추상 컨트랙트 / 그 immutable 을 읽는 external 함수가 없는 컨트랙트.
# 예전엔 "layout 에 없다" 로 줄이 baseline 준비에서 빠졌다(OZ EIP712·Seaport ConsiderationInternal 등 80 줄). 이제 AST 로 immutable 판정.
SRC3 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
abstract contract E {
    bytes32 private immutable _H;
    constructor(string memory n) { _H = keccak256(bytes(n)); }
    function _sep() internal view returns (bytes32) { return _H; }
}
contract I is E {
    uint256 internal immutable _C;
    constructor() E("x") { _C = block.chainid; }
    function _g() internal view returns (uint256) { return _C + uint256(_sep()); }
}"""
U3 = SP.compile_unit({"E.sol": SRC3}, solc, "E.sol")
check("compile unit (no-ref immutables)", U3.err is None, U3.err)
check("abstract / internal-only: no code refs", U3.immutables("E") == {} and U3.immutables("I") == {}, (U3.immutables("E"), U3.immutables("I")))
check("immutable decls by AST (own + inherited)", U3.immutable_decls("I") == {"_C": "I", "_H": "E"} and U3.immutable_decls("E") == {"_H": "E"},
      (U3.immutable_decls("I"), U3.immutable_decls("E")))
_c3 = {"target": None, "contract": "I", "state": [{"path": "_H", "value": 5}, {"path": "_C", "value": 1}], "params": [], "externals": []}
_orig_unit = SP.unit_of
SP.unit_of = lambda _t: U3
try:
    _s3 = SP.annotate_case(_c3)
finally:
    SP.unit_of = _orig_unit
check("annotate: no-ref immutable → code_refs null + declared_in, not unresolved",
      not _s3["unresolved"] and _s3["immutable_harness"] == 2
      and all(x["immutable"]["code_refs"] is None and x["immutable"]["code_refs_missing"] for x in _c3["state"])
      and _c3["state"][0]["immutable"]["declared_in"] == "E", (_s3, _c3["state"]))

# (2026-12-05, d1-c.7) reinstantiate 줄의 배열 index 위치 정보 — slot = base + index·slots_per_element + rest_slot_delta
_arr = []
r = SP.resolve(L, "nest[7][a1].list[2]", A, _arr)
check("array_index: dynamic array under mapping",
      len(_arr) == 1 and _arr[0]["dynamic"] and _arr[0]["index_pos"] == 2 and _arr[0]["index"] == 2
      and int(_arr[0]["base_slot"], 16) + 2 * _arr[0]["slots_per_element"] + _arr[0]["rest_slot_delta"] == int(r["slot"], 16), (_arr, r))
_arr = []
r = SP.resolve(L, "packed[5]", A, _arr)
check("array_index: packed elements (uint64, 4 per slot)",
      _arr[0]["elements_per_slot"] == 4 and int(_arr[0]["base_slot"], 16) + 5 // 4 == int(r["slot"], 16) and r["offset"] == (5 % 4) * 8, (_arr, r))
_arr = []
r = SP.resolve(L, "fixedArr[2]", A, _arr)
check("array_index: static array base = own slot", not _arr[0]["dynamic"] and int(_arr[0]["base_slot"], 16) == slot_of("fixedArr"), _arr)
_arr = []
SP.resolve(L, "nest[7][a1].b", A, _arr)
check("array_index: none for mapping-only path", _arr == [], _arr)

print(f"\n{len(FAILS)} failed" + (": " + ", ".join(FAILS) if FAILS else ""))
sys.exit(1 if FAILS else 0)
