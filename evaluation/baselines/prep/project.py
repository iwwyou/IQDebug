# -*- coding: utf-8 -*-
"""타깃 하나의 forge 프로젝트: 파일을 놓고, 컴파일하고, 시험을 돌리고, 기준 실행과 견준다. run.py 가 쓴다.
같은지 보는 법: 센 파일을 고치지 않고 상속한 계약(Check)이 test_debug() 를 부르고 종료·되돌림 데이터·저장 쓰기(값의 차례)를 낸다. 반환은 반환을 적는 문장(Prep.note)으로 바꾼 사본에서 본다.
빼 보기: 값마다 켜고 끄는 조건을 넣은 사본에서, 정한 차례로 하나씩 꺼 보고 끝의 결과가 처음과 같으면 끈 채로 다음을 본다(Drop)."""
import collections, hashlib, json, os, pathlib, re, shutil, subprocess, time
import gen as G
HERE = pathlib.Path(__file__).resolve().parent
B, E, V = G.B, G.E, G.V
FORGE = B / "forge" / "bin" / "forge.exe"
STD = {True: B / "playground/forge/lib/forge-std", False: B / "forge/forge-std-1.13.0/forge-std-1.13.0"}      # solc 0.8.13 이상인가
STMT = {"ExpressionStatement", "VariableDeclarationStatement", "Return", "EmitStatement", "RevertStatement", "IfStatement", "ForStatement", "WhileStatement", "DoWhileStatement", "TryStatement", "InlineAssembly"}
PREP = '''pragma solidity {solc};

interface PrepVm {{
    function load(address a, bytes32 s) external view returns (bytes32);
    function store(address a, bytes32 s, bytes32 v) external;
}}

// 확인용 사본이 쓰는 것(세는 파일에는 없음). 꺼진 것의 표지와 반환의 해시를 아무도 쓰지 않는 주소의 저장소에 둔다.
library Prep {{
    event PrepRet(bytes r);
    address internal constant D = address(uint160(0x5151515151));
    PrepVm internal constant VM = PrepVm(address(uint160(uint256(keccak256("hevm cheat code")))));

    function on(uint256 i) internal view returns (bool) {{
        return uint256(VM.load(D, bytes32(i))) == 0;
    }}

    function note(bytes memory b) internal {{
        emit PrepRet(b);
        VM.store(D, bytes32(uint256(1) << 200), keccak256(b));
    }}
}}
'''
CHECK = '''pragma solidity {solc};

import {{PrepTest}} from "./{f}";
import {{Vm}} from "forge-std/Vm.sol";

contract Check{n} is PrepTest {{
    event PrepWrite(address a, bytes32 s, bytes32 v);
    event PrepEnd(bool ok, bytes r);

    function test_check() public {{
        vm.startStateDiffRecording();
        (bool prepOk, bytes memory prepRet) = address(this).call(abi.encodeWithSignature("test_debug()"));
        Vm.AccountAccess[] memory prepAcc = vm.stopAndReturnStateDiff();
        emit PrepEnd(prepOk, prepRet);
        for (uint256 i = 0; i < prepAcc.length; i++) {{
            for (uint256 j = 0; j < prepAcc[i].storageAccesses.length; j++) {{
                Vm.StorageAccess memory q = prepAcc[i].storageAccesses[j];
                if (q.isWrite && !q.reverted) emit PrepWrite(q.account, q.slot, q.newValue);
            }}
        }}
    }}
}}
'''
DROP = '''pragma solidity {solc};

import {{PrepTest}} from "./{f}";
import {{Prep}} from "../src/prep/Prep.sol";
import {{Vm}} from "forge-std/Vm.sol";

contract Drop{n} is PrepTest {{
    event PrepDrop(uint256 i);
    event PrepBase(bool ok);

    function prepSlot(uint256 k) internal pure returns (uint256) {{
{slots}        return 0;
    }}

    function prepMask(uint256 i) internal pure returns (uint256, uint256) {{
{masks}        return (0, 0);
    }}

    function prepRun() external returns (bool ok, bytes32 h, uint256[] memory w) {{
        uint256 snap = vm.snapshotState();
        vm.clearMockedCalls();
        vm.startStateDiffRecording();
        bytes memory r;
        (ok, r) = address(this).call(abi.encodeWithSignature("test_debug()"));
        Vm.AccountAccess[] memory acc = vm.stopAndReturnStateDiff();
        h = keccak256(abi.encode(r, vm.load(Prep.D, bytes32(uint256(1) << 200))));
        w = new uint256[](2 * {nw});
        uint256 k = {nw};
        for (uint256 i = acc.length; i > 0 && k > 0; i--) {{
            for (uint256 j = acc[i - 1].storageAccesses.length; j > 0 && k > 0; j--) {{
                Vm.StorageAccess memory q = acc[i - 1].storageAccesses[j - 1];
                if (q.isWrite && !q.reverted) {{
                    w[--k] = uint256(q.newValue);
                    w[{nw} + k] = uint256(q.slot);
                }}
            }}
        }}
        if (k > 0) h = keccak256(abi.encode(h, k));
        vm.revertToState(snap);
    }}

    function test_drop() public {{
        (bool ok, bytes32 h, uint256[] memory w) = this.prepRun();
        emit PrepBase(ok);
        uint256[] memory off = new uint256[]({ns});
        for (uint256 i = 0; i < {n_items}; i++) {{
            vm.store(Prep.D, bytes32(i), bytes32(uint256(1)));
            (bool ok2, bytes32 h2, uint256[] memory w2) = this.prepRun();
            (uint256 s, uint256 m) = prepMask(i);
            bool same = ok == ok2 && h == h2;
            for (uint256 k = 0; same && k < w.length; k++) {{      // 뒤의 반은 자리: 자리도 같아야 한다
                uint256 x = k >= {nw} ? 0 : off[prepSlot(k)] | (prepSlot(k) == s ? m : 0);
                same = (w[k] | x) == (w2[k] | x);
            }}
            if (same) {{
                off[s] |= m;
                emit PrepDrop(i);
            }} else {{
                vm.store(Prep.D, bytes32(i), bytes32(0));
            }}
        }}
    }}
}}
'''
topic = lambda s: "0x" + G.SP.keccak256(s.encode()).hex()
T_W, T_E, T_R, T_D, T_B = (topic(x) for x in ("PrepWrite(address,bytes32,bytes32)", "PrepEnd(bool,bytes)", "PrepRet(bytes)", "PrepDrop(uint256)", "PrepBase(bool)"))
sha = lambda b: hashlib.sha256(b).hexdigest()[:16]
TESTER = "7fa9385be102ac3eac297483dd6233d62b3e1496"      # forge 의 시험 계약의 주소


# ── 세기 ──
def parse(solc, files):
    """쓴 파일 그대로의 AST(컴파일러의 글 읽기만). forge 의 결과에 든 AST 는 forge 가 시험 파일을 고쳐 쓴 뒤의 것이라 쓰지 않은 계약과 함수가 더 있다. import 하는 파일은 빈 글로 둔다."""
    src = dict(files)
    for p, t in files.items():
        for q in re.findall(r'import [^;]*?"([^"]+)";', t):
            src.setdefault(os.path.normpath(os.path.join(os.path.dirname(p), q)).replace(os.sep, "/") if q.startswith(".") else q, "")
    q = subprocess.run([str(V.C.solc_path(solc)), "--standard-json"], input=json.dumps({"language": "Solidity", "sources": {k: {"content": v} for k, v in src.items()}, "settings": {"stopAfter": "parsing", "outputSelection": {"*": {"": ["ast"]}}}}).encode(), capture_output=True)
    out = json.loads(q.stdout)
    bad = [e["formattedMessage"][:200] for e in out.get("errors", []) if e["severity"] == "error"]
    if bad:
        raise SystemExit("쓴 파일을 읽지 못함: " + bad[0])
    return {p: out["sources"][p]["ast"] for p in files}


def count(solc, files):
    """새로 쓴 파일들 → (셈, 문장마다의 글의 해시). 상태변수를 선언하며 값을 넣는 것도 문장 하나이다."""
    n, st = collections.Counter({"계약": 0, "함수": 0, "생성자": 0, "문장": 0, "import·using": 0}), []
    for p, a in parse(solc, files).items() if files else ():
        b = files[p].encode()
        for x in G.walk(a):
            t = x["nodeType"]
            n["계약"] += t == "ContractDefinition"
            n["import·using"] += t in ("ImportDirective", "UsingForDirective")
            if t in STMT or t == "VariableDeclaration" and x.get("stateVariable") and x.get("value"):
                n["문장"] += 1
                s, l, _ = map(int, x["src"].split(":"))
                st.append(sha(" ".join(b[s:s + l].decode().split()).encode()))
            if t == "FunctionDefinition":
                n["생성자" if x["kind"] == "constructor" else "함수"] += 1
    return dict(n), st


def quick(*texts):
    """실행하기 전에 글에서 센 문장의 수(생성기는 문장마다 한 줄, 여덟 칸 들여쓰기로 쓴다). 한 줄짜리 `if (…) 문장;` 은 AST 에서 if 와 안의 문장 둘이라
    둘로 센다(가짜 계약의 인자 갈래·fallback 의 갈래, B-2026-12-15-307)."""
    return sum(len(re.findall(r"^        \S", t or "", re.M)) + len(re.findall(r"^        if \(.*;[ \t]*$", t or "", re.M)) for t in texts)


# ── 견주기 ──
def res_text(h):
    b = bytes.fromhex(h[2:])
    return b[68:68 + int.from_bytes(b[36:68], "big")].decode("utf-8", "replace")[:80] if b[:4].hex() == "08c379a0" else h[:74]


def bits(r):
    """값 하나가 놓이는 비트."""
    st = r["st"] or {}
    return ((1 << 8 * int(st.get("bytes") or 32)) - 1) << 8 * int(st.get("offset") or 0)


def masks(fn, dropped):
    """뺀 값이 놓이는 비트 {slot: mask}. 쓰기를 견줄 때 가린다. 한 slot 을 나눠 쓰는 이웃만이다: 기준 실행의 쓰기에서 그 비트가 처음 값 그대로일 때만 가리고, 함수가 바꾼 값이면 가리지 않는다."""
    out, keep = collections.defaultdict(int), fn.drop
    still = lambda s, m: all((v ^ fn.ref["pre"].get(s, 0)) & m == 0 for t, v in fn.ref["writes"] if t == s)
    fn.drop = set()
    try:
        for r in ([] if fn.lib else fn.rows()):
            if ("v", r["path"]) in dropped and r["st"] and still(int(r["st"]["slot"], 16), bits(r)):
                out[int(r["st"]["slot"], 16)] |= bits(r)
    finally:
        fn.drop = keep
    return out


def expected(ref, r):
    """기준 실행에서 대상이 쓴 [(slot, 값)]."""
    return [(int(s, 16), int(v, 16)) for a, s, v in r["sstore_seq"] if v is not None and a not in ref["mocks"]]


def judge(res, ref, r, way, mask, note=False):
    """실행 결과 하나 → (None(같음) 또는 다른 까닭, 본 것)."""
    if res is None:
        return "실행 결과가 없음", {}
    ev = [x for x in res["logs"] if x["topics"] and x["topics"][0] in (T_W, T_E)]
    end = next((x["data"][2:] for x in ev if x["topics"][0] == T_E), None)
    if end is None:
        return "확인하는 함수가 끝나지 않음: " + str(res.get("reason"))[:120], {}
    ok, n = int(end[:64], 16) == 1, int(end[128:192], 16)
    ret, want = "0x" + end[192:192 + 2 * n], r["exit"]
    if ok != (want["kind"] == "normal"):
        return f"종료가 다름: 여기 {'정상' if ok else '되돌림'}, 기준 {want['kind']} ({res_text(ret)})", {}
    me, old = None, ref["target"][2:]
    if way[1] != "1" and res.get("traces"):             # 배포한 대상의 주소(시험 계약 자신의 배포는 이 기록에 없다)
        arena = next(a["arena"] for k, a in res["traces"] if k == "Execution")
        made = [int(x["trace"]["address"], 16) for x in arena if x["trace"]["kind"] in ("CREATE", "CREATE2")]
        me = made[0] if made else None
    same = lambda a, b: a == b or me is not None and a.replace(format(me, "040x"), old) == b or a.replace(TESTER, old) == b
    if not ok:
        return (None if same(ret[2:].lower(), want["return_data"][2:].lower()) else "되돌림 데이터가 다름: " + res_text(ret)), {"되돌림을 봄": 1}
    info = {}
    if note:
        rets = [x["data"][2:] for x in res["logs"] if x["topics"] and x["topics"][0] == T_R]
        if not rets:
            return "반환을 적은 기록이 없음", {}
        got = rets[-1][128:128 + 2 * int(rets[-1][64:128], 16)]
        if not same(got.lower(), want["return_data"][2:].lower()):
            return "반환 데이터가 다름", {}
        info["반환을 봄"] = 1
    got, exp = [int(x["data"][2:][128:192], 16) for x in ev if x["topics"][0] == T_W], expected(ref, r)
    eq = lambda g, s, v: same("%064x" % g, "%064x" % v) or (g | mask.get(s, 0)) == (v | mask.get(s, 0))
    if exp and (len(got) < len(exp) or not all(eq(g, s, v) for g, (s, v) in zip(got[-len(exp):], exp))):
        return "저장 쓰기의 값이 다름", {}
    if exp:
        info["쓰기를 봄"] = len(exp)
        if way[1] != "1":                               # 시험 계약이 상속하면 자리가 밀려 견줄 수 없다
            info["쓰기의 자리까지 같음"] = [int(x["data"][2:][64:128], 16) for x in ev if x["topics"][0] == T_W][-len(exp):] == [s for s, _ in exp]
    return None, info


def tag_of(key):
    """열쇠 → 파일 이름의 앞. 함수의 번호, (함수, 차례), (함수, 차례, 판)."""
    return f"F{key}" if isinstance(key, int) else f"F{key[0]}" + (f"m{key[2]}" if len(key) > 2 else "")


def make(fn, way, solc, f):
    x = fn.build(way, solc, f'import "../src/{fn.rel}";\n', f"../src/prep/{f}.sol")
    if x["host"]:
        x["host"] = x["host"].replace("@SRC@", f'import "../{fn.rel}";\n')
    return x


# ── 프로젝트 ──
class Proj:
    def __init__(self, tid, T, work):
        self.tid, self.T, self.solc = tid, T, V.manifest()[tid]["solc"]
        self.new = tuple(map(int, re.findall(r"\d+", self.solc)[:3])) >= (0, 8, 13)
        self.d = d = work / tid
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(E / "Dataset/norm_sources" / tid, d / "src")
        shutil.copytree(STD[self.new] / "src", d / "lib/forge-std/src")
        (d / "test").mkdir()
        (d / "src/prep").mkdir()
        rp = d / "src/remappings.txt"
        rm = [l.strip() for l in rp.read_text(encoding="utf-8").splitlines() if l.strip()] if rp.exists() else []
        self.maps = [x.split("=", 1)[0] + "=src/" + x.split("=", 1)[1] for x in rm]
        (d / "foundry.toml").write_text(f'[profile.default]\nsrc = "src"\ntest = "test"\nlibs = ["lib"]\nsolc = "{V.C.solc_path(self.solc)}"\noptimizer = false\nbytecode_hash = "none"\nauto_detect_remappings = false\nremappings = {json.dumps(["forge-std/=lib/forge-std/src/"] + self.maps)}\n'
                                        'gas_limit = 9223372036854775807\nmemory_limit = 2147483648\ncode_size_limit = 1000000\n\n[lint]\nlint_on_build = false\n', encoding="utf-8")
        self.put("src/prep/Prep.sol", PREP.format(solc=self.solc))
        self.live, self.n, self.sec = {}, 0, collections.Counter()      # live = 지금 놓인 파일 {묶음: [경로]}

    def put(self, p, t):
        (self.d / p).write_text(t, encoding="utf-8", newline="\n")

    def open_private(self, fds):
        """private 함수 열기: 같은 길이의 치환이라 위치가 바뀌지 않는다."""
        for fd in {f["id"]: f for f in fds}.values():
            s, l, fi = map(int, fd["src"].split(":"))
            p = self.d / "src" / next(k for k, v in self.T.u.out["sources"].items() if v["id"] == fi)
            b = p.read_bytes()
            m = re.search(rb"\sprivate\b", b[s:s + l])
            p.write_bytes(b[:s + m.start()] + b"internal" + b[s + m.end():])

    def forge(self, *a):
        t = time.perf_counter()
        q = subprocess.run([str(FORGE), *a], cwd=self.d, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        self.sec["forge " + a[0]] += time.perf_counter() - t
        return q

    def place(self, tag, files):
        for p, t in files.items():
            self.put(p, t)
        self.live[tag] = list(files)

    def clear(self, tag=None):
        for t in [tag] if tag else list(self.live):
            for p in self.live.pop(t, []):
                (self.d / p).unlink(missing_ok=True)

    def build(self):
        """컴파일되지 않는 묶음을 하나씩 뺀다 → {묶음: 까닭}."""
        out = {}
        while self.live:
            q = self.forge("build", "--offline")
            if q.returncode == 0:
                break
            log, bad = q.stdout + q.stderr, {}
            for blk in re.split(r"\n(?=Error)", log):
                m = re.search(r"(?:test|src/prep)/(F\d\w*)\.", blk)
                tag = m and next((t for t, ps in self.live.items() if any(p.rsplit("/", 1)[1].split(".")[0] == m[1] for p in ps)), None)
                if blk.lstrip().startswith("Error") and tag:
                    bad.setdefault(tag, "컴파일: " + " ".join(blk.split("\n")[0].split())[:160] + " | " + " ".join((re.search(r"\n *\d+ *\|(.*)", blk) or ["", ""])[1].split())[:160])
            if not bad:
                bad = {t: "프로젝트가 컴파일되지 않음: " + " ".join(log[-300:].split()) for t in self.live}
            for t in bad:
                self.clear(t)
            out.update(bad)
        return out

    def test(self, contract, fn, trace=True):
        """→ {파일의 이름(확장자 없이): 결과}."""
        q = self.forge("test", "--offline", "--match-contract", f"^{contract}$", "--match-test", rf"^{fn}\(", "-vvvv" if trace else "-vv", "--json")
        try:
            return {k.split(":")[0].rsplit("/", 1)[1].split(".")[0]: next(iter(v["test_results"].values()), None) for k, v in json.loads(q.stdout[q.stdout.index("{"):]).items()}
        except ValueError:
            raise SystemExit(f"{self.tid}: forge test 의 결과를 읽지 못함(길의 잘못이 아님): " + (q.stdout + q.stderr)[-600:])

    def try_many(self, todo):
        """todo = {열쇠: (fn, ref, r, 길, 가릴 비트)} 을 한꺼번에 컴파일하고 실행 → {열쇠: (까닭|None, 본 것, 글)}."""
        self.clear()
        self.n += 1
        out, xs = {}, {}
        for key, (fn, ref, r, way, mask) in todo.items():
            f = f"{tag_of(key)}_{way}"
            x = xs[key] = make(fn, way, self.solc, f)
            fs = {f"test/{f}.t.sol": x["test"], f"test/{f}_c.t.sol": CHECK.format(solc=self.solc, f=f"{f}.t.sol", n=self.n)}
            if x["host"]:
                fs[f"src/prep/{f}.sol"] = x["host"]
            fn.note = True
            y = make(fn, way, self.solc, f + "n")
            fn.note = False
            if r["exit"]["kind"] == "normal" and "Prep.note" in y["test"] + (y["host"] or ""):      # 반환이 있으면 사본에서 반환을 본다
                fs.update({f"test/{f}n.t.sol": y["test"], f"test/{f}n_c.t.sol": CHECK.format(solc=self.solc, f=f"{f}n.t.sol", n=self.n)})
                if y["host"]:
                    fs[f"src/prep/{f}n.sol"] = y["host"]
            self.place(f, fs)
        bad = self.build()
        res = self.test(f"Check{self.n}", "test_check") if self.live else {}
        for key, (fn, ref, r, way, mask) in todo.items():
            f = f"{tag_of(key)}_{way}"
            if f in bad:
                out[key] = (bad[f], {}, xs[key])
                continue
            why, seen = judge(res.get(f + "_c"), ref, r, way, mask)
            if not why and f"test/{f}n.t.sol" in self.live[f]:
                why, seen = judge(res.get(f + "n_c"), ref, r, way, mask, note=True)
            out[key] = ("실행: " + why if why else None, seen, xs[key])
        return out

    def drop_many(self, todo):
        """todo = {열쇠: (fn, ref, r, 길)} → {열쇠: 뺄 수 있는 것의 모음 또는 해 보지 못한 까닭의 글}."""
        self.clear()
        self.n += 1
        items, out = {}, {}
        for key, (fn, ref, r, way) in todo.items():
            make(fn, way, self.solc, "x")
            it = items[key] = list(dict.fromkeys(fn.items))
            if not it:
                out[key] = set()
                continue
            fn.note, fn.guard = True, {x: i for i, x in enumerate(it)}
            f = f"{tag_of(key)}_{way}d"
            y = make(fn, way, self.solc, f)
            fn.note, fn.guard = False, {}
            exp, sl = expected(ref, r), {}
            for s, _ in exp:
                sl.setdefault(s, len(sl) + 1)
            ms = [(i, m) for i, x in enumerate(it) if x[0] == "v" for m in [masks(fn, {x})]]
            drop = DROP.format(solc=self.solc, f=f"{f}.t.sol", n=self.n, nw=len(exp), ns=len(sl) + 1, n_items=len(it),
                               slots="".join(f"        if (k == {k}) return {sl[s]};\n" for k, (s, _) in enumerate(exp)),
                               masks="".join(f"        if (i == {i}) return ({sl[s]}, 0x{v:064x});\n" for i, m in ms for s, v in m.items() if s in sl))
            fs = {f"test/{f}.t.sol": y["test"], f"test/{f}_c.t.sol": drop}
            if y["host"]:
                fs[f"src/prep/{f}.sol"] = y["host"]
            self.place(f, fs)
        bad = self.build()
        res = self.test(f"Drop{self.n}", "test_drop", trace=False) if self.live else {}
        for key, (fn, ref, r, way) in todo.items():
            if key in out:
                continue
            f = f"{tag_of(key)}_{way}d"
            q = res.get(f + "_c")
            if f in bad or q is None or q.get("status") != "Success":
                out[key] = "빼 보지 못함: " + (bad.get(f) or str((q or {}).get("reason") or "결과가 없음")[:160])
                continue
            out[key] = {items[key][int(x["data"], 16)] for x in q["logs"] if x["topics"] and x["topics"][0] == T_D}
            base = next(x for x in q["logs"] if x["topics"] and x["topics"][0] == T_B)
            if (int(base["data"], 16) == 1) != (r["exit"]["kind"] == "normal"):
                out[key] = "빼 보지 못함: 확인용 사본의 종료가 다름"
        return out
