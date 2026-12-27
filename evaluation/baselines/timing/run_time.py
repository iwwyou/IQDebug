"""첫 관찰 시간 — 바퀴·순서·이어 돌리기. 설계: ../TIMING_HARNESS_DESIGN.md.
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/timing/run_time.py run --out DIR --points FILE --runs RUN[,RUN..] [--ids FILE] [--laps 3] [--keep-logs]
                                              [--until HH:MM] [--probe CASE_ID] [--stop-after-lap N]
                    … run_time.py prepare (run 과 같은 --points --runs --ids) | simtest | summary --out DIR
- 한 줄 = (바퀴, 함수, 도구). 끝날 때마다 DIR/rows.jsonl 에 바로 쓴다(값을 합치거나 버리지 않는다). 다시 부르면 없는 줄부터 잇고, 실패한 줄도 다시 재지 않는다.
- 줄마다 재기 직전(재는 구간 밖)의 기계 상태를 적는다: busy = 우리가 쉬는 0.2 초 동안 다른 프로세스가 쓴 CPU 의 비율, saver = 화면 보호기가 켜져 있는가. 읽기만 하고 기다리거나 다시 재지 않는다.
- 바퀴마다 함수 순서를 다르게 섞는다(시드 = 이름 + 바퀴). 한 함수의 다섯(W1·W2·W3b·IQ·IQ2)은 이어서 재고 도구 순서는 함수마다 하나씩 돌린다.
- 지점이 없는 함수는 시간 없이 status=no_point 와 reason 을 적는다. 케이스가 unsupported 인 함수는 status=case_unsupported(시간 비교에서 빼고 성공률 분모에는 남긴다).
- 한 함수의 네 도구가 끝나면 읽은 값을 견주어 checks.jsonl 에 적는다(재는 시간에 들어가지 않는다).
- --until: 부른 뒤 처음 오는 그 시각이 지나면 함수 사이에서 멈춘다(종료 코드 5). 다음 밤에 같은 명령으로 잇는다. 이 값은 이어 돌리기 조건에 들지 않는다.
- --probe: 기계 상태를 보는 기준 함수. 부를 때마다 맨 먼저, 그리고 100 함수마다 네 도구로 재서 probes.jsonl 에 적는다(본 자료와 섞지 않는다).
- --stop-after-lap N: N 바퀴를 끝내면 멈춘다(종료 코드 6). 바퀴의 수(--laps)는 처음에 정한 그대로 두고 나중에 같은 명령으로 잇는다.
- 부를 때마다 machine.jsonl 에 한 줄(실행 묶음의 번호와 시각, 기계·전원·백신·도구 판·엔진 지문)을 적고, 모든 줄에 그 번호(batch)를 단다: 어느 밤에 잰 것인지.
- (B-2026-12-15-540, DECISIONS C-47 (바)) machine.jsonl 에 켠 상태도 적는다: boot(LastBootUpTime)·uptime_h(부를 때 켠 지 걸린 시간)·hiberboot(빠른 시작 HiberbootEnabled)·
  커널 pool(paged·nonpaged, MB)·빈 물리·빈 commit(MB). 밤마다 다른 값이라 이어 돌리기 조건(meta.json)이 아니라 부를 때마다 쓰는 machine.jsonl 에 둔다. 읽지 못하면 멈춘다.
- DIR/STOP 이 있거나 여유 메모리가 2 GB 아래면 함수 사이에서 멈춘다. 지점 파일·하네스 해시가 처음과 다르면 잇지 않는다.
"""
import argparse, collections, ctypes, datetime, hashlib, json, os, pathlib, random, re, shutil, subprocess, sys, tempfile, time
HERE = pathlib.Path(__file__).resolve().parent
EVAL = HERE.parents[1]
TOOLS = ("W1", "W2", "W3b", "IQ", "IQ2")      # IQ2 = 제안 디버거를 값 5 개짜리 범위(폭 2)로. 도구의 비교에는 폭 0(IQ)만 쓴다
os.environ["IQDEBUG_SOLC_DIR"] = str(EVAL / "solc")      # 엔진 실행기는 다른 폴더에서 돌므로 상대 경로면 컴파일 확인이 실패한다
SEED = "IQDebug first_observation_time_v1"
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def free_gb():
    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("tp", "ap", "tf", "af", "tv", "av", "ae")]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return round(m.ap / 2 ** 30, 2)


def machine_state():
    """(다른 프로세스가 쓴 CPU 의 비율 0–1, 화면 보호기가 켜져 있는가). 0.2 초 쉬며 잰다."""
    def times():
        a = [ctypes.c_ulonglong() for _ in range(3)]; ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, a)); return [x.value for x in a]      # 노는 시간, 커널(노는 시간 포함), 사용자
    i0, k0, u0 = times(); time.sleep(0.2); i1, k1, u1 = times(); on = ctypes.c_int(0); ctypes.windll.user32.SystemParametersInfoW(0x0072, 0, ctypes.byref(on), 0)
    return {"busy": round(1 - (i1 - i0) / max(1, (k1 - k0) + (u1 - u0)), 3), "saver": bool(on.value)}


def order(ids, lap):
    ids = sorted(ids); random.Random(int(hashlib.sha256(f"{SEED}|{lap}".encode()).hexdigest(), 16)).shuffle(ids)
    return [(i, [TOOLS[(k + lap + j) % len(TOOLS)] for j in range(len(TOOLS))]) for k, i in enumerate(ids)]


def deadline(hhmm, now=None):
    """now 뒤에 처음 오는 hh:mm."""
    now = now or datetime.datetime.now(); h, m = map(int, hhmm.split(":"))
    d = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return d if d > now else d + datetime.timedelta(days=1)


def to_int(s):
    s = str(s).strip().split(" ")[0]
    if s in ("true", "false"): return int(s == "true")
    try: return int(s, 0)
    except ValueError: return None


def cross_check(rows, pt=None):
    """직전과 직후마다: 구체값 도구끼리 같은지, 우리 도구의 값(정수 구간·주소 집합) 안에 드는지(B-2026-12-15-284 보완).
    pt(지점 한 줄)의 reads·after_reads 에 cell.placed_by_plan = false 인 식은 둘 다 unread_cell 로 따로 센다(실제 실행에 값이 놓이지 않은 칸)."""
    out = {}
    for ph, key in (("before", "reads"), ("after", "after_reads")):
        unread = {r["expr"] for r in (pt or {}).get(key) or [] if (r.get("cell") or {}).get("placed_by_plan") is False}
        conc = {t: {e: str(g["value"]) for e, g in (r.get(ph) or {}).items() if g.get("value") is not None} for t, r in rows.items() if t[:2] != "IQ"}
        a, b = (_cross(conc, (o if ph == "before" else o.get("after") or {}).get("values") or {}, unread) for t in ("IQ", "IQ2") for o in [(rows.get(t) or {}).get("observation") or {}])
        out[ph] = {e: {**(a.get(e) or b[e]), "iq": (a.get(e) or {"iq": "not_compared"})["iq"], "iq2": (b.get(e) or {"iq": "not_compared"})["iq"]} for e in sorted({*a, *b})}
    return out


def iq_value(s):
    """우리 도구의 값 → ("range", lo, hi) | ("set", {주소 번호}) | ("top",) | None. 주소 번호는 실제 주소의 정수값이다(address({N}))."""
    s = str(s).strip()
    if m := re.fullmatch(r"\[(-?\d+),\s*(-?\d+)\]", s): return ("range", int(m[1]), int(m[2]))
    if m := re.fullmatch(r"address\(\{([\d,\s]+)\}\)", s): return ("set", {int(x) for x in m[1].split(",")})
    return ("top",) if "⊤" in s else None


def _cross(conc, iq, unread=frozenset()):
    """tools = same | different(정수로 견줌) | same_text | different_text(모두 정수가 아닌 글) | shape_differs(정수와 글이 섞여 정수 둘이 안 됨, 견줄 수 없는 꼴)
    | unread_cell | not_compared. iq = inside | outside | top | unread_cell | not_compared, iq_kind = range | set."""
    iq = {k: v for x in iq.values() for k, v in x.items()} if iq and all(isinstance(x, dict) for x in iq.values()) else iq      # {변수: {칸: 값}} → {칸: 값}
    out = {}
    for e in sorted({e for v in conc.values() for e in v} | set(iq)):
        raw = {t: v[e] for t, v in conc.items() if e in v}
        vs = {t: x for t, x in ((t, to_int(x)) for t, x in raw.items()) if x is not None}
        c = "same" if len(vs) >= 2 and len(set(vs.values())) == 1 else "different" if len(vs) >= 2 else \
            "shape_differs" if len(raw) >= 2 and vs else ("same_text" if len(set(raw.values())) == 1 else "different_text") if len(raw) >= 2 else "not_compared"
        q = iq_value(iq.get(e)) if e in iq else None
        i = "not_compared" if not q or not vs else "top" if q[0] == "top" else \
            ("inside" if all((q[1] <= x <= q[2]) if q[0] == "range" else (x in q[1]) for x in vs.values()) else "outside")
        if e in unread: c, i = "unread_cell", "unread_cell"
        out[e] = {"tools": c, "iq": i, "n_tools": len(vs), "n_text": len(raw) - len(vs), **({"iq_kind": q[0]} if q and q[0] != "top" else {})}
    return out


class Run:
    def __init__(self, out, points, load, measure, laps, meta, min_gb=2.0, until=None, probe=None, now=datetime.datetime.now, machine=None, last_lap=None):
        self.last_lap = last_lap
        self.until, self.probe, self.now, self.since = until, probe, now, None
        self.out, self.points, self.load, self.measure, self.laps, self.min_gb = pathlib.Path(out), points, load, measure, laps, min_gb
        self.out.mkdir(parents=True, exist_ok=True)
        mp = self.out / "meta.json"
        if mp.exists():
            old = json.loads(mp.read_text(encoding="utf-8"))
            if {k: old.get(k) for k in meta} != meta:
                raise SystemExit("지점 파일·도구 해시·바퀴 수가 처음과 다르다 — 새 폴더에서 시작할 것")
        else:
            mp.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        rp = self.out / "rows.jsonl"
        if rp.exists():                                    # 전원이 꺼져 반만 쓰인 마지막 줄은 버린다(그 줄은 다시 잰다)
            b = rp.read_bytes()
            if b and not b.endswith(b"\n"): rp.write_bytes(b[:b.rfind(b"\n") + 1])
        self.rows = {(r["lap"], r["case_id"], r["tool"]): r for r in map(json.loads, rp.read_text(encoding="utf-8").splitlines())} if rp.exists() else {}
        mc = self.out / "machine.jsonl"
        self.batch = len(mc.read_text(encoding="utf-8").splitlines()) + 1 if mc.exists() else 1
        self.put("machine.jsonl", {"batch": self.batch, "start": datetime.datetime.now().isoformat(timespec="seconds"), **(machine() if machine else {})})
        cp = self.out / "checks.jsonl"
        self.checked = {(c["lap"], c["case_id"]) for c in map(json.loads, cp.read_text(encoding="utf-8").splitlines())} if cp.exists() else set()

    def put(self, name, r):
        with open(self.out / name, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()

    def run_probe(self, lap, why):
        skip, ctx = self.load(self.probe)
        if skip: raise SystemExit("기준 함수에 지점이 없거나 미지원이다")
        for t in TOOLS:
            b = {"batch": self.batch, "lap": lap, "why": why, "case_id": self.probe, "tool": t, "start": datetime.datetime.now().isoformat(timespec="milliseconds"), "free_gb": free_gb(), **machine_state()}
            self.put("probes.jsonl", {**b, **self.measure(t, ctx, lap)})
        self.since = 0

    def go(self):
        for lap in range(1, self.laps + 1):
            if self.last_lap and lap > self.last_lap: print(f"{self.last_lap} 바퀴까지 끝 — 멈춤"); return 6
            for k, (cid, tools) in enumerate(order(self.points, lap)):
                todo = [t for t in tools if (lap, cid, t) not in self.rows]
                if todo:
                    if (self.out / "STOP").exists(): print("STOP 파일 — 멈춤"); return 3
                    if free_gb() < self.min_gb: print("여유 메모리 부족 — 멈춤"); return 4
                    if self.until and self.now() >= self.until: print("정한 시각이 지남 — 멈춤"); return 5
                    if self.probe and (self.since is None or self.since >= 100): self.run_probe(lap, "start" if self.since is None else "every_100")
                    skip, ctx = self.load(cid)
                    if not skip and self.since is not None: self.since += 1
                    for t in todo:
                        base = {"batch": self.batch, "lap": lap, "case_id": cid, "tool": t, "pos": k, "tool_pos": tools.index(t), "start": datetime.datetime.now().isoformat(timespec="milliseconds"), "free_gb": free_gb(), **({} if skip else machine_state())}
                        r = {**base, **(skip or self.measure(t, ctx, lap))}
                        self.put("rows.jsonl", r); self.rows[(lap, cid, t)] = r
                if (lap, cid) not in self.checked and self.points[cid]["point"]:
                    self.put("checks.jsonl", {"lap": lap, "case_id": cid, "vars": cross_check({t: self.rows[(lap, cid, t)] for t in TOOLS}, self.points[cid])}); self.checked.add((lap, cid))
        print("전체 끝"); return 0


def real(a):
    import runners as R
    V, C = R.V, R.C
    a.points = str(pathlib.Path(a.points).resolve())       # 엔진 실행기는 다른 폴더에서 돈다
    pts = {p["case_id"]: p for p in map(json.loads, open(a.points, encoding="utf-8"))}
    ids = set(pathlib.Path(a.ids).read_text(encoding="utf-8").split("\n")) - {""} if a.ids else set(pts)
    assert ids <= set(pts), "지점 파일에 없는 케이스"
    ex, man = {}, {}
    for run in a.runs.split(","):
        b = R.HARNESS / "results" / "exec" / run
        meta = json.loads(pathlib.Path(f"{b}.meta.json").read_text(encoding="utf-8")); cdir = pathlib.Path(V.DATASET, meta["cases_dir"]).resolve()
        m = json.loads((cdir / "manifest.json").read_text(encoding="utf-8"))["cases"]
        for r in map(json.loads, open(f"{b}.jsonl", encoding="utf-8")):
            if r["case_id"] in ids | {a.probe}: ex[r["case_id"]] = r; man[r["case_id"]] = cdir / m[r["case_id"]]
    assert set(ex) == ids | ({a.probe} - {None}) and (a.probe is None or a.probe in pts), "기준 실행이나 지점 파일에 없는 케이스"
    work = pathlib.Path(C.WORK).resolve() / "timing"
    os.environ["GIT_CEILING_DIRECTORIES"] = str(work)      # forge 가 부르는 git 이 IQDebug 저장소를 찾지 못하게(B-2026-12-15-284). 다섯 도구 모두 이 프로세스에서 물려받는다

    def load(cid):
        case, pt, row = json.loads(man[cid].read_text(encoding="utf-8")), pts[cid], ex[cid]
        if case["completeness"] == "unsupported": return {"status": "case_unsupported", "t_s": None, "reason": case.get("unsupported_reasons")}, None
        if not pt["point"]: return {"status": "no_point", "t_s": None, "reason": pt["reason"]}, None
        tid, key = row["build_key"]; bd = pathlib.Path(C.WORK, tid, "exec_v2", key)
        pb = (R.HARNESS / "results" / "exec" / row["inject_plan"]["file"]).read_bytes(); assert hashlib.sha256(pb).hexdigest() == row["inject_plan"]["sha256"]
        rel = case["file"].split("/", 2)[2]; rp = bd / "src" / "remappings.txt"
        ctx = {"plan": json.loads(pb), "pt": pt, "rel": pt["point"]["file"], "entry": "__harness__/H.sol" if row["harness"] else rel,
               "art_key": "src/__harness__/H.sol:__H" if row["harness"] else f"src/{rel}:{case['contract']}", "solc": V.manifest()[tid]["solc"],
               "remaps": [l.strip() for l in rp.read_text(encoding="utf-8").splitlines() if l.strip()] if rp.exists() else [], "ref_src": bd / "src",
               "ref_build": None, "snap": work / "snap" / hashlib.sha256(cid.encode()).hexdigest()[:16], "case": man[cid], "keep_logs": a.keep_logs, "git": a.git}
        key = hashlib.sha256(json.dumps([row["inject_plan"]["sha256"], pt, sha(HERE / "runners.py"), sha(HERE / "instrument.py"), a.git], sort_keys=True).encode()).hexdigest()
        ctx["gaslimit"] = any("GASLIMIT" in v for v in row["opcodes"].values())
        ctx["ref_build"] = _read_build(bd); ctx["prep"] = R.prepared(ctx, key)
        return None, ctx

    def measure(t, ctx, lap):
        if t[:2] == "IQ": return _iq(a.points, ctx["case"], lap, ctx["pt"]["ended"], 2 if t == "IQ2" else 0)
        if ctx["prep"].get(t): return {"status": "F_PREPARE", "t_s": None, "error": ctx["prep"][t]}
        return R.measure(t, ctx, work / "run")
    if a.mode == "prepare":                                # 재기 전에 모든 함수의 스냅샷을 만들어 둔다(끊기면 없는 것부터)
        n = collections.Counter()
        for cid in sorted(ids):
            if (work / "STOP").exists() or free_gb() < 2: print("멈춤", dict(n)); return 3
            skip, ctx = load(cid); n["건너뜀" if skip else "준비 실패 있음" if any(ctx["prep"].values()) else "준비됨"] += 1
        print(json.dumps(n, ensure_ascii=False)); return 0
    tv = {t: subprocess.run([e, "--version"], capture_output=True, text=True).stdout.splitlines()[0] for t, e in (("forge", C.FORGE), ("cast", C.CAST), ("anvil", C.ANVIL), ("node", "node"))}
    meta = {"points_sha256": sha(a.points), "ids_sha256": hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest(), "laps": a.laps, "probe": a.probe, "seed": SEED, "tools": tv, "git": a.git, "git_ceiling": os.environ["GIT_CEILING_DIRECTORIES"], "harness": R.HS.record(),
            "files": {p: sha(q / p)[:12] for q, ps in ((HERE, ("run_time.py", "runners.py", "instrument.py")), (R.HARNESS, ("common.py", "inject_v2.py", "case_v2.py")), (EVAL / "measure", ("run_iq.py", "common.py"))) for p in ps if (q / p).exists()}}
    return Run(a.out, {i: pts[i] for i in ids}, load, measure, a.laps, meta, until=deadline(a.until) if a.until else None, probe=a.probe, machine=lambda: _machine(tv), last_lap=a.stop_after_lap).go()


def _read_build(bd):
    """이미 끝난 기준 빌드 폴더에서 산출물만 읽는다(다시 컴파일하지 않는다)."""
    arts, asts = {}, {}
    for fp in (bd / "out").glob("*/*.json"):
        if fp.parent.name == "build-info": continue
        j = json.loads(fp.read_text(encoding="utf-8")); ast = j.get("ast") or {}
        if ast: asts[ast["absolutePath"]] = ast
        d = j.get("deployedBytecode") or {}
        if (d.get("object") or "0x") != "0x":
            arts[ast.get("absolutePath", "?") + ":" + fp.stem] = {"code": d["object"][2:].lower(), "immutable_refs": d.get("immutableReferences"), "deployed_link_refs": d.get("linkReferences") or {}}
    return {"ok": True, "arts": arts, "asts": asts}


def _engine_api_hash(root):
    """(baseline B-2026-12-15-528, LOG_impl 이어서 209) engine_api.py 해시 = evaluation/measure/api_hash.py 의 engine_api_hash(CRLF→LF 뒤 sha256 앞 12 자).
    common.py 를 불러오면 REPO·Dataset·temp 가 sys.path 앞에 들어가므로 api_hash.py 를 경로 없이 파일로 불러 부른다(temp/random_cmp/compare.py 와 같은 꼴)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("iq_api_hash", EVAL / "measure" / "api_hash.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.engine_api_hash(root)


def boot_state():
    """(B-2026-12-15-540, DECISIONS C-47 (바)) 켠 상태를 읽기만 한다. 읽지 못하면 멈춘다(시간 실험의 조건이므로 빈 값으로 넘기지 않는다)."""
    ps = "$o=Get-CimInstance Win32_OperatingSystem;$p=Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory;" \
         "$h=(Get-ItemProperty 'HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Power' -ErrorAction SilentlyContinue).HiberbootEnabled;" \
         "[pscustomobject]@{boot=$o.LastBootUpTime.ToString('s');uptime_h=[math]::Round(((Get-Date)-$o.LastBootUpTime).TotalHours,3);hiberboot=$h;" \
         "pool_paged_mb=[int]($p.PoolPagedBytes/1MB);pool_nonpaged_mb=[int]($p.PoolNonpagedBytes/1MB);free_phys_mb=[int]($o.FreePhysicalMemory/1KB);free_commit_mb=[int]($o.FreeVirtualMemory/1KB)}|ConvertTo-Json -Compress"
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, encoding="utf-8", errors="replace")
    try: s = json.loads(r.stdout.strip())
    except ValueError: raise SystemExit("켠 상태를 읽지 못했다: " + (r.stderr or r.stdout).strip()[:300])
    miss = [k for k in ("boot", "uptime_h", "pool_paged_mb", "pool_nonpaged_mb", "free_phys_mb", "free_commit_mb") if s.get(k) is None]
    if miss: raise SystemExit(f"켠 상태에 빈 값: {miss}")
    return s      # hiberboot 는 값이 없으면 null 그대로 적는다(레지스트리에 값이 없음 = Windows 기본)


def _machine(tv):
    """기계와 설정을 읽어서 적기만 한다(바꾸지 않는다)."""
    ps = "$c=Get-CimInstance Win32_Processor;$o=Get-CimInstance Win32_OperatingSystem;$m=try{Get-MpComputerStatus -ErrorAction Stop}catch{$null};" \
         "[pscustomobject]@{cpu=$c.Name;cores=$c.NumberOfCores;threads=$c.NumberOfLogicalProcessors;mem_kb=$o.TotalVisibleMemorySize;os=$o.Caption;build=$o.Version;boot=$o.LastBootUpTime.ToString('s');" \
         "battery=(Get-CimInstance Win32_Battery|Select-Object -First 1).BatteryStatus;antivirus_realtime=$m.RealTimeProtectionEnabled}|ConvertTo-Json -Compress"
    run = lambda *c: subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    try: hw = json.loads(run("powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + ps))
    except ValueError: hw = {"error": "읽지 못함"}
    sys.path.insert(0, str(EVAL.parent)); from Dependencies import registry
    return {**hw, **boot_state(), "git_ceiling": os.environ.get("GIT_CEILING_DIRECTORIES"), "power_plan": run("powercfg", "/getactivescheme").split("(")[0].split(":")[-1].strip(), "free_gb": free_gb(), "tools": tv, "hardhat": json.loads((HERE.parent / "harness/work/node_modules/hardhat/package.json").read_text(encoding="utf-8"))["version"],
            "python": sys.version.split()[0], "engine_fingerprint": registry.engine_fingerprint(),
            # (baseline B-2026-12-15-522, 검증 부탁 — LOG_impl 198) 엔진 지문(ENGINE_DIRS)에 engine_api.py 가 들지 않으므로 그 sha256 앞 12 자를 함께 적는다(run_iq.py 와 같은 이름) — (B-2026-12-15-528) 규칙은 evaluation/measure/api_hash.py 하나(CRLF→LF 뒤 sha256 앞 12 자, 엔진 지문과 같은 줄끝 규칙)
            "engine_api": _engine_api_hash(EVAL.parent), "commit": run("git", "-C", str(EVAL.parent), "rev-parse", "HEAD")}


def _iq(points, case, lap, end, width):
    t0 = time.perf_counter()
    p = subprocess.run([sys.executable, str(EVAL / "measure" / "run_iq.py"), "time-one", "--points", str(points), "--rep", str(lap), *(["--widths", str(width)] if width else []), str(case)],
                       capture_output=True, cwd=str(EVAL / "measure"), timeout=600)
    wall = time.perf_counter() - t0
    try: r = json.loads(p.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
    except (IndexError, ValueError): return {"status": "F_TOOL", "t_s": None, "error": p.stderr.decode("utf-8", "replace")[-1500:], "elapsed_s": round(wall, 6)}
    ob = r.get("observation") or {}; at = "before" if end else "after"      # 정본의 끝점: 문장을 실행한 뒤, 거기서 끝났으면 직전
    o = (ob if end else ob.get("after") or {}).get("status")
    st = r["status"] if r["status"] != "ok" else {"ok": "ok", "var_missing": "partial", "unreachable": "unread", "not_landable": "not_hit"}.get(o, str(o))
    # 본문 값 = 프로세스 시작을 넣은 합(설계 §2). 뺀 값은 iq.t_tgt_s 그대로 남는다
    g = r.get("t_tgt_s") if end else r.get("t_after_s")
    t = r["start_s"] + g if st in ("ok", "partial") and g is not None and r.get("start_s") is not None else None
    if t is not None and t > 60: st, t = "censored", None
    return {"status": st, "at": at, "t_s": t and round(t, 6), "elapsed_s": round(wall, 6), "laps": r.get("laps"), "observation": r.get("observation"), "iq": {k: v for k, v in r.items() if k not in ("laps", "observation")}}


def summary(out):
    c = collections.defaultdict(collections.Counter); t = collections.defaultdict(list)
    for r in map(json.loads, open(pathlib.Path(out) / "rows.jsonl", encoding="utf-8")):
        c[r["tool"]][r["status"]] += 1
        if r.get("t_s") is not None: t[r["tool"]].append(r["t_s"])
    print(json.dumps({k: {"상태": dict(v), "n": len(t[k]), "합 s": round(sum(t[k]), 1)} for k, v in c.items()}, ensure_ascii=False, indent=1))


def simtest():
    d = pathlib.Path(tempfile.mkdtemp(prefix="timesim_")); res, calls, boom = {}, [], {}
    pts = {f"c{i}": {"point": {"file": "a", "line": 1, "vars": ["x"]} if i else None, "reason": None if i else "no_variable"} for i in range(6)}
    load = lambda c: (None, {"c": c}) if pts[c]["point"] else ({"status": "no_point", "t_s": None, "reason": "no_variable"}, None)

    def ms(t, ctx, lap):
        calls.append((lap, ctx["c"], t))
        if boom.get("at") == len(calls): raise KeyboardInterrupt
        if t[:2] == "IQ": return {"status": "ok", "t_s": 1.0, "observation": {"values": {"x": "[0, 5]" if t == "IQ" else "[3, 9]"}}}
        return {"status": "ok", "t_s": 2.0, "reads": {"x": {"value": "9" if (t, ctx["c"]) == ("W3b", "c2") else "5", "at": "before"}}, "before": {"x": {"value": "9" if (t, ctx["c"]) == ("W3b", "c2") else "5", "t": 1.0}}}
    mk = lambda m={"k": 1}: Run(d / "o", pts, load, ms, 3, m, 0)
    boom["at"] = 8
    try: mk().go()
    except KeyboardInterrupt: pass
    n = len(calls); (d / "o" / "rows.jsonl").open("ab").write(b'{"lap": 1, "ca')
    rc = mk().go(); rows = [json.loads(l) for l in open(d / "o" / "rows.jsonl", encoding="utf-8")]; keys = [(r["lap"], r["case_id"], r["tool"]) for r in rows]
    res["1 끊긴 줄부터 이어 전부 한 번씩"] = rc == 0 and len(keys) == len(set(keys)) == 90 and len(calls) == 75 + 1
    res["2 반만 쓰인 줄은 버림"] = all("status" in r for r in rows)
    res["3 한 함수의 다섯 도구는 잇따름"] = all(len({k[:2] for k in keys[i:i + 5]}) == 1 for i in range(0, 90, 5))
    od = [[c for c, _ in order(pts, l)] for l in (1, 2, 3)]; res["4 바퀴마다 순서가 다르고 같은 시드면 같음"] = od[0] != od[1] and od[0] == [c for c, _ in order(pts, 1)]
    res["5 도구 순서가 돌아감"] = len({tuple(t) for _, t in order(pts, 1)}) == 5
    ck = {(c["lap"], c["case_id"]): c["vars"]["before"]["x"] for c in map(json.loads, open(d / "o" / "checks.jsonl", encoding="utf-8"))}
    res["6 값 대조"] = len(ck) == 15 and ck[(1, "c2")] == {"tools": "different", "iq": "outside", "n_tools": 3, "n_text": 0, "iq_kind": "range", "iq2": "inside"} and \
        ck[(1, "c1")] == {"tools": "same", "iq": "inside", "n_tools": 3, "n_text": 0, "iq_kind": "range", "iq2": "inside"}
    R3 = lambda v: {"W1": {"before": {"x": {"value": v[0]}}}, "W2": {"before": {"x": {"value": v[1]}}}, "W3b": {"before": {"x": {"value": v[2]}}},
                    "IQ": {"observation": {"values": {"x": {"x": v[3]}}}}, "IQ2": {"observation": {"values": {"x": {"x": v[3]}}}}}
    g = lambda v, pt=None: cross_check(R3(v), pt)["before"]["x"]
    res["6-1 주소 집합"] = g(["0x0000000000000000000000000000000000010001"] * 3 + ["address({65537, 2})"])["iq"] == "inside" and g(["0x10002"] * 3 + ["address({65537})"])["iq"] == "outside"
    res["6-2 꼴만 다름·글끼리"] = g(["{ m: 5 }", "{ m: 5 }", "5", "[5,5]"])["tools"] == "shape_differs" and g(["E.A", "E.A", None, "[0,0]"])["tools"] == "same_text" and \
        g(["E.A", "E.B", None, "[0,0]"])["tools"] == "different_text" and g(["E.A", "E.A", None, "[0,0]"])["iq"] == "not_compared"
    res["6-3 읽지 않은 칸"] = g(["0", "0", "0", "[10,10]"], {"reads": [{"expr": "x", "cell": {"slot": 2, "placed_by_plan": False}}]}) == \
        {"tools": "unread_cell", "iq": "unread_cell", "n_tools": 3, "n_text": 0, "iq_kind": "range", "iq2": "unread_cell"} and g(["0", "0", "0", "[10,10]"])["iq"] == "outside"
    res["6-4 ⊤"] = g(["7", "7", "7", "⊤"])["iq"] == "top"
    res["7 지점 없음은 사유만"] = all(r["status"] == "no_point" and r["t_s"] is None for r in rows if r["case_id"] == "c0")
    try: mk({"k": 2}); x = False
    except SystemExit: x = True
    res["8 해시가 달라지면 잇지 않음"] = x
    e = Run(d / "p", pts, load, ms, 1, {}, 0); (d / "p" / "STOP").write_text(""); res["9 STOP 파일"] = e.go() == 3
    e = Run(d / "q", pts, load, ms, 1, {}, 1e9); res["10 메모리 부족"] = e.go() == 4
    T = datetime.datetime; clock = iter([T(2026, 1, 2, 8, 59)] * 2 + [T(2026, 1, 2, 9, 0)] * 99)
    e = Run(d / "u", pts, load, ms, 1, {}, 0, until=T(2026, 1, 2, 9, 0), probe="c1", now=lambda: next(clock)); rc = e.go()
    res["11 정한 시각에 멈춤(함수 둘은 다섯 도구 다 있음)"] = rc == 5 and len(e.rows) == 10
    e2 = Run(d / "u", pts, load, ms, 1, {}, 0, probe="c1"); rc = e2.go(); pr = [json.loads(l) for l in open(d / "u" / "probes.jsonl", encoding="utf-8")]
    res["12 다음 밤에 이어 끝냄, 부를 때마다 기준 함수부터"] = rc == 0 and len(e2.rows) == 30 and [x["why"] for x in pr] == ["start"] * 10
    ms_ = machine_state(); res["12-1 재기 직전의 상태를 줄마다"] = 0 <= ms_["busy"] <= 1 and all("busy" in r and "saver" in r for r in rows if r["status"] != "no_point")
    bs = boot_state(); res["12-2 켠 상태를 읽음"] = bs["uptime_h"] > 0 and bs["hiberboot"] in (0, 1, None) and bs["free_phys_mb"] > 0 and bs["free_commit_mb"] > 0 and bs["pool_nonpaged_mb"] > 0
    res["13 부른 뒤 처음 오는 시각"] = deadline("09:00", T(2026, 1, 1, 22, 0)) == T(2026, 1, 2, 9, 0) and deadline("09:00", T(2026, 1, 2, 3, 0)) == T(2026, 1, 2, 9, 0)
    shutil.rmtree(d, ignore_errors=True); print(json.dumps(res, ensure_ascii=False, indent=1)); return 0 if all(res.values()) else 1


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("run", "prepare", "simtest", "summary"))
    for o in ("--out", "--points", "--runs", "--ids", "--until", "--probe"): ap.add_argument(o)
    ap.add_argument("--git", choices=("ceiling", "own"), help="ceiling = 실행 폴더가 git 저장소가 아님(위 저장소를 숨김), own = 실행 폴더마다 빈 자기 저장소. run·prepare 에 꼭 준다")
    ap.add_argument("--stop-after-lap", type=int); ap.add_argument("--laps", type=int, default=3); ap.add_argument("--keep-logs", action="store_true")
    a = ap.parse_args()
    if a.mode in ("run", "prepare") and not a.git: ap.error("--git ceiling|own 을 정해야 한다(B-2026-12-15-284)")
    sys.exit(simtest() if a.mode == "simtest" else summary(a.out) if a.mode == "summary" else real(a))
