"""(LOG_impl I-143) Citrus TimeLock.release 꼴 국소 재현 — `Locked storage loc = lockedAccount.locked[i];` (포인터를 포인터 접근에 묶음, 반복 index)
케이스의 배열 원소 칸(lock[msg.sender].locked[0..]) 값을 실행이 loc.time·loc.lockedAt 으로 읽는지 본다.
block.timestamp 50 이면 require 가 반드시 실패(정상 끝 도달 불가), 200 이면 통과(도달 가능)여야 원소 값을 읽은 것이다.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe repro_citrus.py"""
import contextlib, io, os, sys
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "evaluation", "Dataset"))
import engine_api
import make_cases as MC
from Dependencies.main import slice_solidity

SRC = """interface BEP {
    function transfer(address to, uint tokens) external returns (bool);
}
contract TimeLock {
    struct LockedAccounts {
        address account;
        uint amount;
        uint time;
        Locked[] locked;
    }
    struct Locked {
        uint time;
        uint amount;
        uint lockedAt;
    }
    mapping(address => LockedAccounts) lock;
    function release() public returns (bool) {
        LockedAccounts storage lockedAccount = lock[msg.sender];
        for(uint i = 0; i < lockedAccount.locked.length; i++) {
            Locked storage loc = lockedAccount.locked[i];
            require(block.timestamp >= (loc.time + loc.lockedAt), "TimeLock: Release time not reached");
            uint amount = loc.amount;
            BEP(address(this)).transfer(msg.sender, amount);
            loc.amount = 0;
            loc.time = 0;
            loc.lockedAt = 0;
        }
        return true;
    }
}"""


def iv(v):
    return {"t": "interval", "lo": str(v), "hi": str(v)}


with contextlib.redirect_stdout(io.StringIO()):
    s0 = engine_api.EngineSession()
    s0.analyze_source(SRC); st = s0.structure(contract="TimeLock", func="release")
    audit = s0.slot_audit()
print("slots:", [(d.kind, d.key, d.valueKind, getattr(d, "arrayElements", None)) for d in st.debug_slots])
print("dropped:", [a.get("text") for a in audit if a.get("kind") == "dropped_storage_ref"])

REQ = [i for i, l in enumerate(SRC.splitlines(), 1) if "require(block.timestamp" in l][0]
base = {"msg.sender": {"t": "address", "id": 7},
        "lock[msg.sender].locked[0].time": iv(100), "lock[msg.sender].locked[0].amount": iv(5),
        "lock[msg.sender].locked[0].lockedAt": iv(0)}
for ts in (50, 200):
    vals = dict(base)
    vals["block.timestamp"] = iv(ts)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze_source(SRC); s.structure(contract="TimeLock", func="release")
        try:
            ev = s.evaluate(vals, contract="TimeLock", func="release")
        except Exception as e:  # noqa: BLE001
            ev = None; err = e
    if ev is None:
        print("ts", ts, "evaluate error:", type(err).__name__, str(err)[:300]); continue
    errs = [str(d.message)[:200] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    print("ts", ts, "exit:", MC._exit_kind(ev.cfg), "| errors:", errs, "| termination:", (ev.termination or {}).get("mode"))
    for n in ev.cfg.nodes:
        if n.src_line == REQ and n.state:
            print("   require node may_fail", n.may_fail, {k: v for k, v in n.state.items() if "locked" in k or k in ("loc", "i")})
