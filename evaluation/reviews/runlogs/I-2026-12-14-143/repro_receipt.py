"""(LOG_impl I-143) (가) Governor receipt 꼴 국소 재현 — 지역 storage 포인터를 다른 지역 포인터의 접근에 묶는 꼴
`Proposal storage proposal = proposals[pid]; Receipt storage receipt = proposal.receipts[voter];` 이 깊이 0(대상)과 깊이 1(callee)에서
(1) 슬롯 도출에 칸을 만드는가 (2) slot_audit 이 dropped 로 세는가 (3) 칸 없이 evaluate 하면 receipt.hasVoted 를 무엇으로 읽는가(0 인지 ⊤ 인지)를 본다.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe repro_receipt.py"""
import contextlib, io, json, os, sys
sys.path.insert(0, os.getcwd())
import engine_api
from Dependencies.main import slice_solidity

SRC = """contract G {
    struct Receipt {
        bool hasVoted;
        bool support;
        uint96 votes;
    }
    struct Proposal {
        uint256 id;
        uint256 forVotes;
        mapping(address => Receipt) receipts;
    }
    mapping(uint256 => Proposal) public proposals;
    uint256 public seen;
    function _cast(address voter, uint256 pid) internal {
        Proposal storage proposal = proposals[pid];
        Receipt storage receipt = proposal.receipts[voter];
        require(receipt.hasVoted == false, "voted");
        proposal.forVotes = proposal.forVotes + 1;
        receipt.hasVoted = true;
    }
    function direct(address voter, uint256 pid) public {
        Proposal storage proposal = proposals[pid];
        Receipt storage receipt = proposal.receipts[voter];
        require(receipt.hasVoted == false, "voted");
        proposal.forVotes = proposal.forVotes + 1;
        receipt.hasVoted = true;
    }
    function viaCall(address voter, uint256 pid) public {
        _cast(voter, pid);
        seen = 1;
    }
    function flat(address voter, uint256 pid) public {
        Receipt storage receipt = proposals[pid].receipts[voter];
        require(receipt.hasVoted == false, "voted");
        receipt.hasVoted = true;
    }
}"""


def line_of(marker, nth=0):
    hits = [i for i, l in enumerate(SRC.splitlines(), 1) if marker in l]
    return hits[nth]


for fn in ("direct", "viaCall", "flat"):
    print("==", fn)
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze(slice_solidity(SRC), contract="G", func=fn)
        slots = [(d.kind, d.key, d.valueKind) for d in st.debug_slots]
        audit = s.slot_audit()
    print("  slots:", slots)
    print("  audit kinds:", sorted({a.get("kind") for a in audit}), "| dropped:",
          [a.get("text") for a in audit if a.get("kind") == "dropped_storage_ref"])
    vals = {}
    for d in st.debug_slots:
        if d.valueKind == "interval":
            vals[d.key] = {"t": "interval", "lo": "1", "hi": "1"}
        elif d.valueKind == "address":
            vals[d.key] = {"t": "address", "id": 7}
        elif d.valueKind == "bool":
            vals[d.key] = {"t": "bool", "v": "true"}   # flat 만: hasVoted = true 면 require 가 반드시 실패
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            ev = s.evaluate(vals, contract="G", func=fn)
        except Exception as e:  # noqa: BLE001
            print("  evaluate error:", type(e).__name__, str(e)[:200]); continue
    ln = line_of('require(receipt.hasVoted == false', 0 if fn == "viaCall" else (1 if fn == "direct" else 2))
    print("  termination:", (ev.termination or {}).get("mode"))
    nodes = [n for n in ev.cfg.nodes if n.src_line == ln]
    for n in nodes:
        st_ = n.state or {}
        print("  require node line", ln, "may_fail", n.may_fail, {k: v for k, v in st_.items() if "receipt" in k or "hasVoted" in k})
    for key, cg in (ev.callees or {}).items():
        for n in cg.nodes:
            if n.src_line == line_of('require(receipt.hasVoted == false', 0):
                print("  callee", key[:60], "may_fail", n.may_fail, {k: v for k, v in (n.state or {}).items() if "receipt" in k or "hasVoted" in k})
